"""Unit and API tests for Sprint 1 & Sprint 2 functionality (ML, scoring, validation, CORS).

Protected routes requiring PostgreSQL + JWT are covered in test_sprint3.py using TEST_DATABASE_URL.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.sample_data import SAMPLE_MESSAGES
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.main import app
from app.services.ml_service import MODELS_ROOT, ModelUnavailableError, _validate_artifact_path, ml_service
from app.services.risk_scoring import score_from_probability
from app.services.scanner import analyze_url


def test_health_and_public_routes():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["model_loaded"] is True
        assert data["ai_model_connected"] is True
        assert data["model_version"] == "cyvora-logreg-v1.0.0"
        assert data["dataset_type"] == "synthetic"
        assert "database_connected" in data

        assert client.get("/api/model/info").status_code == 200
        samples = client.get("/api/samples").json()
        assert len(samples) == 10
        assert sum(1 for s in samples if s["expected_label"] == "genuine") == 5
        assert sum(1 for s in samples if s["expected_label"] == "fraudulent") == 5


def test_ml_service_classifies_all_ten_samples_with_verbatim_highlights():
    ml_service.load()
    assert ml_service.is_loaded is True

    for sample in SAMPLE_MESSAGES:
        result = ml_service.scan_message(sample["content"], channel=sample["channel"])  # type: ignore[arg-type]
        assert result.is_demo is False
        assert result.model_info is not None
        assert result.model_info.label == "AI MODEL – SYNTHETIC DATA TRAINED"
        assert "experimental detection assistant" in result.disclaimer
        assert 0 <= result.risk_score <= 100
        assert result.model_probability is not None and 0.0 <= result.model_probability <= 1.0

        for hp in result.highlighted_phrases:
            assert result.message[hp.start : hp.end] == hp.phrase

        if sample["expected_label"] == "genuine":
            assert result.classification == "genuine"
        else:
            assert result.classification == "fraudulent"
            assert result.risk_score >= 70
            assert len(result.highlighted_phrases) > 0
            assert len(result.model_evidence) > 0


def test_ml_service_unseen_unicode_tamil_and_long_messages():
    ml_service.load()

    tamil_safe = "வணக்கம் நண்பா, நாளை காலை 10 மணிக்கு கல்லூரியில் சந்திப்போம்."
    res_safe = ml_service.scan_message(tamil_safe, channel="WhatsApp")
    assert res_safe.is_uncertain is True
    assert res_safe.classification == "inconclusive"
    assert "uncertain" in res_safe.explanation.lower()
    assert "non-english" in res_safe.explanation.lower()

    for unanalyzable in ("!!!!", "...", "😀😀😀"):
        try:
            ml_service.scan_message(unanalyzable, channel="SMS")
            raise AssertionError(f"Expected ValueError for {unanalyzable!r}")
        except ValueError:
            pass

    tamil_scam = (
        "வாழ்த்துக்கள்! நீங்கள் ₹5,00,000 வென்றுள்ளீர்கள்! "
        "OTP மற்றும் http://claim-tamil-prize.xyz/win இணைப்பை உடனே சரிபார்க்கவும்."
    )
    res_scam = ml_service.scan_message(tamil_scam, channel="SMS")
    assert res_scam.risk_score >= 35
    assert len(res_scam.highlighted_phrases) > 0

    long_msg = ("Hi team, please bring your notebook to tomorrow's study session in Room 104. " * 60).strip()
    assert len(long_msg) > 4000
    res_long = ml_service.scan_message(long_msg, channel="Email")
    assert 0 <= res_long.risk_score <= 100


def test_risk_score_boundaries():
    assert score_from_probability(-0.2).risk_score == 0
    assert score_from_probability(0.0).classification == "genuine"
    assert score_from_probability(0.34).verdict == "genuine"
    assert score_from_probability(0.50).classification == "inconclusive"
    assert score_from_probability(0.50).is_uncertain is True
    assert score_from_probability(0.66).verdict == "suspicious"
    assert score_from_probability(0.70).verdict == "high_risk"
    assert score_from_probability(0.70).classification == "fraudulent"
    assert score_from_probability(1.5).risk_score == 100


def test_bcrypt_and_jwt_helpers():
    hashed = hash_password("MySecurePass123!")
    assert hashed != "MySecurePass123!"
    assert verify_password("MySecurePass123!", hashed) is True
    assert verify_password("WrongPass!", hashed) is False

    token, jti, expires_in, _exp = create_access_token("user-123", "u@example.com", "user")
    assert expires_in > 0
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["jti"] == jti


def test_model_unavailable_raises_and_no_path_traversal():
    original_pred = ml_service._predictor
    original_err = ml_service._load_error
    original_ver = ml_service._expected_version
    try:
        ml_service._predictor = None
        ml_service._load_error = "Simulated missing model artifact."
        try:
            ml_service.scan_message("Hello world", channel="SMS")
            raise AssertionError("Expected ModelUnavailableError")
        except ModelUnavailableError as exc:
            assert "Simulated missing model artifact" in str(exc)

        # Version mismatch MUST refuse to load and MUST NOT silently fall back
        ml_service._expected_version = "cyvora-wrong-version-9.9.9"
        ml_service.load()
        assert ml_service.is_loaded is False
        assert "version mismatch" in (ml_service.load_error or "").lower()

        # Verify HTTP 503 on /api/model/info when model fails to load
        with TestClient(app) as client:
            # prevent lifespan from overwriting our forced mismatch
            ml_service._predictor = None
            ml_service._load_error = "Model metadata version mismatch (expected cyvora-wrong-version-9.9.9)."
            assert client.get("/api/model/info").status_code == 503
    finally:
        ml_service._expected_version = original_ver
        ml_service._predictor = original_pred
        ml_service._load_error = original_err

    try:
        _validate_artifact_path(MODELS_ROOT / ".." / ".." / "README.md")
        raise AssertionError("Expected ModelUnavailableError for path outside ml/models/")
    except ModelUnavailableError:
        pass
    assert _validate_artifact_path(MODELS_ROOT / "cyvora_logreg_v1.joblib") == (
        Path(MODELS_ROOT) / "cyvora_logreg_v1.joblib"
    ).resolve()


def test_url_scanner_cors_and_auth_enforcement():
    with TestClient(app) as client:
        # Private routes MUST require authentication
        for path in ("/api/auth/me", "/api/dashboard", "/api/analytics", "/api/scan/history", "/api/settings"):
            res = client.get(path)
            assert res.status_code in (401, 503)

        url_res = client.post("/api/scan/url", json={"url": "http://claim-prize-reward.xyz/win"})
        assert url_res.status_code == 200
        assert url_res.json()["verdict"] == "high_risk"

        invalid = client.post("/api/scan/url", json={"url": "not a valid url"})
        assert invalid.status_code == 200
        assert invalid.json()["is_valid_format"] is False

        cors = client.options(
            "/api/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert cors.status_code == 200
        assert cors.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert cors.headers.get("x-content-type-options") == "nosniff"
        assert cors.headers.get("x-frame-options") == "DENY"


def test_config_security_guards():
    cfg = Settings(cors_origins="http://localhost:5173, * ,http://127.0.0.1:5173")
    assert "*" not in cfg.cors_origin_list

    prod_short = Settings(app_env="production", jwt_secret_key="too-short-secret")
    try:
        _ = prod_short.effective_jwt_secret
        raise AssertionError("Expected RuntimeError for weak production JWT secret")
    except RuntimeError:
        pass


def test_url_analyzer_comprehensive_edge_cases():
    # HTTP vs HTTPS legitimate domain
    safe_https = analyze_url("https://bluedart.com/track")
    assert safe_https.is_valid_format is True
    assert safe_https.verdict == "genuine"
    assert "do not guarantee" in safe_https.demo_notice.lower()

    plain_http = analyze_url("http://bluedart.com/track")
    assert plain_http.risk_score > safe_https.risk_score

    # IPv4 and IPv6 literals
    ipv4 = analyze_url("http://198.51.100.42/login")
    assert ipv4.is_valid_format is True and ipv4.verdict == "high_risk"
    ipv6 = analyze_url("http://[::1]/admin")
    assert ipv6.is_valid_format is True and ipv6.tld == "ip-literal"

    # Shortener with subdomain
    short = analyze_url("https://www.bit.ly/abc")
    assert any(i.name == "URL Shortener" for i in short.indicators)
    assert short.risk_score >= 34

    # Punycode and Unicode homograph domains
    puny = analyze_url("https://xn--pple-43d.com/login")
    assert any("Homograph" in i.name for i in puny.indicators)
    assert puny.verdict in {"suspicious", "high_risk"}

    uni = analyze_url("https://pаypal.com/verify")  # Cyrillic 'а'
    assert uni.is_valid_format is True
    assert any("Homograph" in i.name for i in uni.indicators)
    assert uni.verdict in {"suspicious", "high_risk"}

    # Userinfo '@' and backslash authority confusion
    at_trick = analyze_url("https://bank.com@evil.xyz/login")
    assert any(i.name == "Authority Obfuscation" for i in at_trick.indicators)
    assert at_trick.verdict == "high_risk"

    bs_trick = analyze_url("https://trusted.com\\@evil.xyz")
    assert any(i.name == "Authority Obfuscation" for i in bs_trick.indicators)
    assert bs_trick.verdict in {"suspicious", "high_risk"}

    # Dangerous non-HTTP(S) schemes
    js = analyze_url("javascript:alert(1)")
    assert js.is_valid_format is False and js.verdict == "high_risk"
    data_url = analyze_url("data:text/html,<script>alert(1)</script>")
    assert data_url.is_valid_format is False and data_url.verdict == "high_risk"

    # Reserved / special-use domains must NOT be described as ordinary public domains
    for reserved_url in ("https://portal.example/login", "https://app.test", "http://localhost:8000", "https://example.com"):
        r = analyze_url(reserved_url)
        assert r.is_valid_format is True
        assert any(i.name == "Reserved / Non-Public Domain" for i in r.indicators), reserved_url
        assert "ordinary public" in r.indicators[[i.name for i in r.indicators].index("Reserved / Non-Public Domain")].detail

    # Query-string keyword detection & excess subdomains
    qs = analyze_url("https://a.b.c.d.example.org/kyc?r=verify")
    assert any(i.name == "Deceptive Keywords" for i in qs.indicators)
    assert any(i.name == "Domain Structure" for i in qs.indicators)
    assert any(i.name == "Reserved / Non-Public Domain" for i in qs.indicators)

    # Malformed hostnames
    for bad_url in ("not a valid url", "https://foo..bar.com", "https://-bad.com", "https://.com"):
        assert analyze_url(bad_url).is_valid_format is False, bad_url
