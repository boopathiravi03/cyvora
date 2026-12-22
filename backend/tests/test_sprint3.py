"""Sprint 3 PostgreSQL + Authentication integration tests.

Requires a SEPARATE PostgreSQL test database configured via TEST_DATABASE_URL
in environment or backend/.env (never touches the development DATABASE_URL).
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import text

from app.core.config import get_settings
from app.core.limiter import limiter
from app.db.models import Base
from app.db.session import configure_engine
from app.main import app


def _get_test_db_url() -> str:
    settings = get_settings()
    raw = os.environ.get("TEST_DATABASE_URL") or settings.test_database_url
    if not raw or "YOUR_PASSWORD" in raw:
        return ""
    if settings.database_url and raw.strip() == settings.database_url.strip():
        pytest.fail("TEST_DATABASE_URL must be a separate database from DATABASE_URL.")
    return raw


TEST_DB_URL = _get_test_db_url()
requires_postgres = pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL PostgreSQL database is not configured in backend/.env.",
)


@pytest.fixture(scope="module")
def pg_client():
    if not TEST_DB_URL:
        pytest.skip("TEST_DATABASE_URL not configured.")

    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-for-sprint3-pytest-suite-12345")
    get_settings.cache_clear()

    # Verify Alembic migration runs cleanly on the isolated test database
    alembic_cfg = Config("alembic.ini")
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")

    engine = configure_engine(TEST_DB_URL)
    limiter.enabled = False

    with TestClient(app) as client:
        yield client

    # Clean up test tables after module finishes
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))
    limiter.enabled = True


def _register(client: TestClient, name: str, email: str, password: str = "StrongPass123!"):
    return client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )


@requires_postgres
def test_health_shows_postgres_and_ml_connected(pg_client: TestClient):
    res = pg_client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["database_connected"] is True
    assert body["model_loaded"] is True
    assert body["mode"] == "sprint3-production-ready"


@requires_postgres
def test_register_login_duplicate_and_wrong_password(pg_client: TestClient):
    reg = _register(pg_client, "Alice Tester", "alice@example.com")
    assert reg.status_code == 201
    data = reg.json()
    assert "access_token" in data
    assert "password_hash" not in data["user"]
    assert data["user"]["email"] == "alice@example.com"

    # Duplicate email rejected
    dup = _register(pg_client, "Alice Two", "alice@example.com")
    assert dup.status_code == 409

    # Wrong password rejected
    bad = pg_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword999"},
    )
    assert bad.status_code == 401

    # Valid login succeeds
    ok = pg_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    )
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    me = pg_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    assert "password_hash" not in me.json()


@requires_postgres
def test_protected_endpoints_reject_missing_invalid_and_expired_jwt(pg_client: TestClient):
    for path in ("/api/auth/me", "/api/dashboard", "/api/analytics", "/api/scan/history", "/api/settings"):
        assert pg_client.get(path).status_code == 401

    assert (
        pg_client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    )

    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000001",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        settings.effective_jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert (
        pg_client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401
    )


@requires_postgres
def test_logout_revokes_token(pg_client: TestClient):
    reg = _register(pg_client, "Charlie Logout", "charlie@example.com")
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert pg_client.get("/api/auth/me", headers=headers).status_code == 200
    assert pg_client.post("/api/auth/logout", headers=headers).status_code == 200
    assert pg_client.get("/api/auth/me", headers=headers).status_code == 401


@requires_postgres
def test_scan_persistence_isolation_dashboard_analytics_pagination(pg_client: TestClient):
    alice_tok = pg_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
    ).json()["access_token"]
    alice_h = {"Authorization": f"Bearer {alice_tok}"}

    bob_reg = _register(pg_client, "Bob Isolated", "bob@example.com")
    assert bob_reg.status_code == 201
    bob_h = {"Authorization": f"Bearer {bob_reg.json()['access_token']}"}

    # Alice scans 1 fraudulent + 1 genuine message
    scam_msg = (
        "CONGRATULATIONS! You have WON Rs. 5,00,000 in the Grand Lucky Draw! "
        "Pay Rs. 999 processing fee at http://claim-prize-reward.xyz/win and share your OTP."
    )
    safe_msg = "Hi team, our Sprintathon review meeting is at 4:00 PM today in Lab 204."

    s1 = pg_client.post("/api/scan/message", json={"message": scam_msg, "channel": "SMS"}, headers=alice_h)
    s2 = pg_client.post("/api/scan/message", json={"message": safe_msg, "channel": "WhatsApp"}, headers=alice_h)
    assert s1.status_code == 200 and s1.json()["is_demo"] is False
    assert s2.status_code == 200 and s2.json()["is_demo"] is False
    scan_id = s1.json()["id"]

    # Bob MUST NOT see Alice's scans, detail, dashboard totals, or analytics
    assert pg_client.get("/api/scan/history", headers=bob_h).json()["total"] == 0
    assert pg_client.get(f"/api/scan/history/{scan_id}", headers=bob_h).status_code == 404
    assert pg_client.get("/api/dashboard", headers=bob_h).json()["summary"]["total_scanned"] == 0
    assert pg_client.get("/api/analytics", headers=bob_h).json()["overview"]["total_scanned"] == 0

    # Alice sees exact DB-derived dashboard & analytics
    dash = pg_client.get("/api/dashboard", headers=alice_h).json()
    assert dash["is_demo"] is False
    assert dash["summary"]["total_scanned"] == 2
    assert dash["summary"]["high_risk_count"] == 1
    assert dash["summary"]["genuine_count"] == 1

    analytics = pg_client.get("/api/analytics", headers=alice_h).json()
    assert analytics["is_demo"] is False
    assert analytics["overview"]["total_scanned"] == 2
    assert len(analytics["scanning_trends"]) == 7

    # Pagination, filtering, and search
    page1 = pg_client.get("/api/scan/history?page=1&page_size=1", headers=alice_h).json()
    assert page1["total"] == 2
    assert page1["total_pages"] == 2
    assert len(page1["items"]) == 1

    filtered = pg_client.get("/api/scan/history?verdict=high_risk&channel=SMS&search=prize", headers=alice_h).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == scan_id

    detail = pg_client.get(f"/api/scan/history/{scan_id}", headers=alice_h)
    assert detail.status_code == 200
    assert detail.json()["model_version"] == "cyvora-logreg-v1.0.0"

    # Settings persistence & invalid theme rejection
    upd = pg_client.put(
        "/api/settings",
        json={"full_name": "Alice Updated", "highlight_enabled": False, "show_explanations": True},
        headers=alice_h,
    )
    assert upd.status_code == 200
    assert upd.json()["user"]["full_name"] == "Alice Updated"
    assert upd.json()["preferences"]["highlight_enabled"] is False

    bad_theme = pg_client.put("/api/settings", json={"theme": "injected-theme"}, headers=alice_h)
    assert bad_theme.status_code == 400

    # Bob's settings remain isolated and unchanged
    bob_settings = pg_client.get("/api/settings", headers=bob_h).json()
    assert bob_settings["user"]["full_name"] == "Bob Isolated"
    assert bob_settings["preferences"]["highlight_enabled"] is True

    # LIKE wildcard escaping: '%' must NOT match every message
    wildcard_res = pg_client.get("/api/scan/history?search=%25", headers=alice_h).json()
    assert wildcard_res["total"] == 0

    # Empty, whitespace, and punctuation-only messages return 422 / 400
    assert pg_client.post("/api/scan/message", json={"message": "", "channel": "SMS"}, headers=alice_h).status_code == 422
    assert pg_client.post("/api/scan/message", json={"message": "   \n ", "channel": "SMS"}, headers=alice_h).status_code == 400
    assert pg_client.post("/api/scan/message", json={"message": "!!!!", "channel": "SMS"}, headers=alice_h).status_code == 400

    # Invalid scan ID format returns 404 (not 500)
    assert pg_client.get("/api/scan/history/not-a-uuid", headers=alice_h).status_code == 404

    # Analytics trend sum matches total stored scans
    trend_sum = sum(t["genuine"] + t["suspicious"] + t["high_risk"] for t in analytics["scanning_trends"])
    assert trend_sum == analytics["overview"]["total_scanned"]
    assert analytics["overview"]["detection_rate_percent"] == 50.0


@requires_postgres
def test_auth_rate_limiting_enforced(pg_client: TestClient):
    orig_enabled = limiter.enabled
    limiter.reset()
    limiter.enabled = True
    try:
        statuses = []
        for _ in range(12):
            r = pg_client.post(
                "/api/auth/login",
                json={"email": "nobody@example.com", "password": "WrongPassword123"},
            )
            statuses.append(r.status_code)
        assert 429 in statuses, f"Expected HTTP 429 rate limit response, got {statuses}"
    finally:
        limiter.reset()
        limiter.enabled = orig_enabled
