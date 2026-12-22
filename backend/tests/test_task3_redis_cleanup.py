"""Sprint 4, Task 3 tests: Redis rate limiting & expired revoked-token cleanup."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from alembic import command
from alembic.config import Config
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select, text

from app.core.config import Settings, get_settings
from app.core.limiter import (
    configure_limiter,
    get_rate_limit_backend,
    verify_redis_connection,
)
from app.db.models import Base, RevokedToken
from app.db.session import configure_engine, get_session_factory
from app.services.token_cleanup import (
    CLEANUP_ADVISORY_LOCK_ID,
    cleanup_expired_revoked_tokens,
)


def test_dev_without_redis_uses_memory():
    cfg = Settings(app_env="development", redis_url="")
    assert cfg.validate_rate_limit_config() == "memory"

    lim = Limiter(key_func=get_remote_address, storage_uri="memory://")
    backend = configure_limiter(lim, cfg, verify_connection=True)
    assert backend == "memory"
    assert get_rate_limit_backend(lim) == "memory"


def test_production_missing_redis_fails_fast():
    cfg = Settings(app_env="production", redis_url="", redis_required_in_production=True)
    with pytest.raises(RuntimeError, match="REDIS_URL must be configured in production"):
        cfg.validate_rate_limit_config()

    lim = Limiter(key_func=get_remote_address, storage_uri="memory://")
    with pytest.raises(RuntimeError, match="REDIS_URL must be configured in production"):
        configure_limiter(lim, cfg, verify_connection=True)


def test_invalid_redis_scheme_rejected_without_leaking_url():
    secret_url = "http://secretuser:supersecretpass@example.com:6379/0"
    cfg = Settings(app_env="production", redis_url=secret_url)
    with pytest.raises(RuntimeError) as exc_info:
        cfg.validate_rate_limit_config()
    assert "supersecretpass" not in str(exc_info.value)
    assert "secretuser" not in str(exc_info.value)


def test_redis_storage_configuration_and_connection_failure_sanitized():
    fake_url = "rediss://default:verysecretpassword@redis.example.com:6380/0"
    cfg = Settings(app_env="production", redis_url=fake_url)
    assert cfg.validate_rate_limit_config() == "redis"

    # Mock Redis ping failure — must fail cleanly WITHOUT leaking credentials/URL
    failing_client = MagicMock()
    failing_client.ping.side_effect = ConnectionError(f"failed connecting to {fake_url}")
    with patch("app.core.limiter.redis.Redis.from_url", return_value=failing_client):
        with pytest.raises(RuntimeError) as exc_info:
            verify_redis_connection(fake_url)
        assert "verysecretpassword" not in str(exc_info.value)
        assert "redis.example.com" not in str(exc_info.value)

    # Mock successful Redis storage setup
    lim = Limiter(key_func=get_remote_address, storage_uri="memory://")
    ok_client = MagicMock()
    ok_client.ping.return_value = True
    fake_storage = MagicMock()
    with (
        patch("app.core.limiter.redis.Redis.from_url", return_value=ok_client),
        patch("app.core.limiter.storage_from_string", return_value=fake_storage) as mock_store,
        patch("app.core.limiter.MovingWindowRateLimiter"),
    ):
        backend = configure_limiter(lim, cfg, verify_connection=True)
        assert backend == "redis"
        assert get_rate_limit_backend(lim) == "redis"
        mock_store.assert_called_once()
        ok_client.ping.assert_called_once()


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


@pytest.fixture
def pg_engine():
    if not TEST_DB_URL:
        pytest.skip("TEST_DATABASE_URL not configured.")
    os.environ["DATABASE_URL"] = TEST_DB_URL
    get_settings.cache_clear()
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    engine = configure_engine(TEST_DB_URL)
    with engine.begin() as conn:
        conn.execute(text('TRUNCATE TABLE "revoked_tokens"'))
    yield engine
    with engine.begin() as conn:
        conn.execute(text('TRUNCATE TABLE "revoked_tokens"'))


@requires_postgres
def test_revoked_token_cleanup_preserves_unexpired_and_is_idempotent(pg_engine, caplog):
    _ = pg_engine
    factory = get_session_factory()
    assert factory is not None
    now = datetime.now(timezone.utc)
    expired_jti = "expired-secret-jti-001"
    active_jti = "active-secret-jti-002"

    with factory() as db:
        db.add_all([
            RevokedToken(jti=expired_jti, expires_at=now - timedelta(minutes=10)),
            RevokedToken(jti=active_jti, expires_at=now + timedelta(minutes=30)),
        ])
        db.commit()

    with caplog.at_level(logging.INFO, logger="app.services.token_cleanup"):
        with factory() as db:
            first = cleanup_expired_revoked_tokens(db, now=now)
        with factory() as db:
            second = cleanup_expired_revoked_tokens(db, now=now)

    assert first == {"ran": True, "skipped_locked": False, "deleted_count": 1}
    assert second == {"ran": True, "skipped_locked": False, "deleted_count": 0}

    # Logs must report counts WITHOUT exposing token identifiers
    assert expired_jti not in caplog.text
    assert active_jti not in caplog.text
    assert "deleted_count=1" in caplog.text

    with factory() as db:
        remaining = list(db.scalars(select(RevokedToken.jti)).all())
    assert remaining == [active_jti]


@requires_postgres
def test_multi_worker_advisory_lock_prevents_duplicate_cleanup(pg_engine):
    factory = get_session_factory()
    assert factory is not None
    now = datetime.now(timezone.utc)

    with factory() as db:
        db.add(RevokedToken(jti="locked-expired-jti", expires_at=now - timedelta(minutes=5)))
        db.commit()

    # Simulate another backend worker currently holding the PostgreSQL advisory lock
    with pg_engine.connect() as lock_conn:
        acquired = bool(
            lock_conn.execute(
                text("SELECT pg_try_advisory_lock(:lock_id)"),
                {"lock_id": CLEANUP_ADVISORY_LOCK_ID},
            ).scalar()
        )
        assert acquired is True
        try:
            with factory() as db:
                skipped = cleanup_expired_revoked_tokens(db, now=now)
            assert skipped == {"ran": False, "skipped_locked": True, "deleted_count": 0}

            # Row must still be untouched while lock is held
            with factory() as db:
                assert list(db.scalars(select(RevokedToken.jti)).all()) == ["locked-expired-jti"]
        finally:
            lock_conn.execute(
                text("SELECT pg_advisory_unlock(:lock_id)"),
                {"lock_id": CLEANUP_ADVISORY_LOCK_ID},
            )
            lock_conn.commit()

    # Once released, cleanup proceeds cleanly
    with factory() as db:
        ran = cleanup_expired_revoked_tokens(db, now=now)
    assert ran == {"ran": True, "skipped_locked": False, "deleted_count": 1}
