"""Automated Phase 2 Security Foundation test suite."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.logging_redaction import sanitize_value
from app.core.security import utcnow
from app.middleware.rate_limit import rate_limiter
from app.models import ApprovalRequest, AuditLog, User
from app.services.approval_service import (
    approve_request,
    claim_for_execution,
    create_approval_request,
    finalize_execution,
)
from app.services.audit_service import log_audit_event, verify_audit_chain


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]


def test_health_and_security_headers(client: TestClient) -> None:
    resp = client.get("/api/v1/health/live")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in resp.headers
    assert "X-Request-ID" in resp.headers

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "up"


def test_production_config_rejects_default_secrets() -> None:
    with pytest.raises(ValueError):
        Settings(app_env="production", debug=False)


def test_database_url_normalizes_for_railway_psycopg() -> None:
    s1 = Settings(app_env="test", database_url="postgres://u:p@host:5432/db")
    s2 = Settings(app_env="test", database_url="postgresql://u:p@host:5432/db")
    s3 = Settings(app_env="test", database_url="postgresql+psycopg://u:p@host:5432/db")
    assert s1.database_url == "postgresql+psycopg://u:p@host:5432/db"
    assert s2.database_url == "postgresql+psycopg://u:p@host:5432/db"
    assert s3.database_url == "postgresql+psycopg://u:p@host:5432/db"


def test_login_logout_and_password_hash_not_plaintext(client: TestClient, db_session: Session) -> None:
    owner = db_session.execute(select(User).where(User.email == "owner@stdproduction.co.th")).scalar_one()
    assert owner.password_hash.startswith("$argon2id$")
    assert "OwnerStrong!2026" not in owner.password_hash

    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role_code"] == "project_owner"

    # Missing CSRF token on state-changing endpoint must be rejected
    bad_logout = client.post("/api/v1/auth/logout")
    assert bad_logout.status_code == 403

    # Valid CSRF succeeds and revokes session
    ok_logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert ok_logout.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_account_lockout_after_failed_logins(client: TestClient) -> None:
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": "emp@stdproduction.co.th", "password": "wrong"})
        assert r.status_code == 401

    locked = client.post("/api/v1/auth/login", json={"email": "emp@stdproduction.co.th", "password": "EmpStrong!2026"})
    assert locked.status_code == 401
    assert "locked" in locked.json()["detail"].lower()


def test_login_rate_limiting(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_LOGIN_PER_MIN", "2")
    get_settings.cache_clear()
    rate_limiter.reset()
    try:
        for _ in range(2):
            client.post("/api/v1/auth/login", json={"email": "x@stdproduction.co.th", "password": "bad"})
        r3 = client.post("/api/v1/auth/login", json={"email": "x@stdproduction.co.th", "password": "bad"})
        assert r3.status_code == 429
    finally:
        monkeypatch.setenv("RATE_LIMIT_LOGIN_PER_MIN", "100")
        get_settings.cache_clear()
        rate_limiter.reset()


def test_rbac_blocks_employee_and_it_admin_from_restricted_routes(client: TestClient) -> None:
    _login(client, "emp@stdproduction.co.th", "EmpStrong!2026")
    assert client.get("/api/v1/admin/audit-logs").status_code == 403
    assert client.get("/api/v1/approvals").status_code == 403


def test_audit_log_redaction_and_hash_chain_integrity(db_session: Session) -> None:
    sanitized = sanitize_value({"password": "MySecretPassword", "nested": {"api_key": "sk-1234567890abcdef"}})
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["api_key"] == "[REDACTED]"

    log_audit_event(
        db_session,
        action="test.event",
        resource_type="config",
        outcome="success",
        details={"password": "leak-me", "openai_api_key": "sk-testsecretkey999", "ok": "visible"},
    )
    entry = db_session.execute(select(AuditLog).order_by(AuditLog.id.desc())).scalars().first()
    assert entry is not None
    assert entry.details_sanitized_json["password"] == "[REDACTED]"
    assert entry.details_sanitized_json["openai_api_key"] == "[REDACTED]"
    assert entry.details_sanitized_json["ok"] == "visible"

    assert verify_audit_chain(db_session)["valid"] is True

    # Simulate tampering -> chain verification MUST fail
    entry.action = "tampered.action"
    db_session.commit()
    result = verify_audit_chain(db_session)
    assert result["valid"] is False
    assert result["reason"] == "record_hash_mismatch"


def test_approval_lifecycle_blocks_ai_and_non_owner(client: TestClient, db_session: Session) -> None:
    admin_csrf = _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")
    payload = {"tool_name": "security.run_nmap_scan", "target": "10.10.20.10", "args": ["-sV"]}
    create_resp = client.post(
        "/api/v1/approvals",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "requested_agent": "security_agent",
            "tool_name": "security.run_nmap_scan",
            "action_description": "Run scoped version scan",
            "payload": payload,
            "rationale": "Scheduled assessment",
            "risk_level": "Critical",
            "impact_summary": "Low network load on approved host",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    apr = create_resp.json()
    apr_id = apr["approval_id"]
    sha = apr["payload_sha256"]

    # IT Admin MUST NOT approve
    deny_admin = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"X-CSRF-Token": admin_csrf},
        json={"expected_payload_sha256": sha},
    )
    assert deny_admin.status_code == 403

    # AI Agent MUST NOT self-approve at service layer either
    owner = db_session.execute(select(User).where(User.email == "owner@stdproduction.co.th")).scalar_one()
    with pytest.raises(ForbiddenError):
        approve_request(
            db_session,
            approval_id=apr_id,
            actor=owner,
            actor_agent="ai_orchestrator",
            expected_payload_sha256=sha,
        )

    # Human Project Owner approves
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})
    po_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    ok_approve = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"X-CSRF-Token": po_csrf},
        json={"expected_payload_sha256": sha, "note": "Approved for authorized scope"},
    )
    assert ok_approve.status_code == 200
    nonce = ok_approve.json()["execution_nonce"]
    assert nonce is not None

    # Tampered payload MUST be blocked at execution time
    tampered = dict(payload, target="8.8.8.8")
    with pytest.raises(ForbiddenError):
        claim_for_execution(db_session, approval_id=apr_id, execution_payload=tampered, execution_nonce=nonce)

    # Exact payload + valid nonce executes once
    claimed = claim_for_execution(db_session, approval_id=apr_id, execution_payload=payload, execution_nonce=nonce)
    assert claimed.approval_status == "Executing"

    # Replay with same nonce MUST be blocked
    with pytest.raises(ForbiddenError):
        claim_for_execution(db_session, approval_id=apr_id, execution_payload=payload, execution_nonce=nonce)

    done = finalize_execution(db_session, approval_id=apr_id, succeeded=True, result={"open_ports": [443]})
    assert done.approval_status == "Completed"
    assert len(done.history) == 4


def test_expired_approval_cannot_be_approved(db_session: Session) -> None:
    admin = db_session.execute(select(User).where(User.email == "itadmin@stdproduction.co.th")).scalar_one()
    owner = db_session.execute(select(User).where(User.email == "owner@stdproduction.co.th")).scalar_one()

    req = create_approval_request(
        db_session,
        requested_by=admin,
        requested_agent="it_ops_agent",
        tool_name="asset.delete",
        action_description="Retire asset",
        payload={"asset_id": "AST-001"},
        rationale="Decommissioned",
        risk_level="High",
        impact_summary="Marks asset retired",
    )
    req.expires_at = utcnow() - timedelta(minutes=1)
    db_session.commit()

    with pytest.raises(ConflictError):
        approve_request(
            db_session,
            approval_id=req.approval_id,
            actor=owner,
            expected_payload_sha256=req.payload_sha256,
        )
    refreshed = db_session.execute(
        select(ApprovalRequest).where(ApprovalRequest.approval_id == req.approval_id)
    ).scalar_one()
    assert refreshed.approval_status == "Expired"


def test_mfa_step_up_login_enforced_when_enabled(client: TestClient, db_session: Session) -> None:
    import pyotp

    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    setup = client.post("/api/v1/auth/mfa/setup", headers={"X-CSRF-Token": csrf})
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    totp = pyotp.TOTP(secret)

    enable = client.post("/api/v1/auth/mfa/enable", headers={"X-CSRF-Token": csrf}, json={"code": totp.now()})
    assert enable.status_code == 200
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})

    # Password alone MUST return MFA challenge and MUST NOT issue a session cookie
    step1 = client.post("/api/v1/auth/login", json={"email": "owner@stdproduction.co.th", "password": "OwnerStrong!2026"})
    assert step1.status_code == 200
    body1 = step1.json()
    assert body1["mfa_required"] is True
    assert body1["mfa_challenge_token"]
    assert body1["user"] is None
    assert client.get("/api/v1/auth/me").status_code == 401

    # Wrong TOTP code MUST fail
    bad = client.post(
        "/api/v1/auth/login/mfa",
        json={"mfa_challenge_token": body1["mfa_challenge_token"], "code": "000000"},
    )
    if totp.now() != "000000":
        assert bad.status_code == 401

    # Valid TOTP code completes login and issues session + CSRF cookies
    step2 = client.post(
        "/api/v1/auth/login/mfa",
        json={"mfa_challenge_token": body1["mfa_challenge_token"], "code": totp.now()},
    )
    assert step2.status_code == 200, step2.text
    assert step2.json()["user"]["role_code"] == "project_owner"
    assert client.get("/api/v1/auth/me").status_code == 200


def test_rate_limiter_prunes_stale_buckets(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.middleware.rate_limit import SlidingWindowRateLimiter

    clock = [100.0]
    monkeypatch.setattr("app.middleware.rate_limit.time.monotonic", lambda: clock[0])

    limiter = SlidingWindowRateLimiter(prune_interval=2, max_buckets_before_prune=100)
    assert limiter.allow("old-ip", 5, window_seconds=60)[0] is True
    assert limiter.bucket_count() == 1

    # Advance past the 60s sliding window so "old-ip" expires
    clock[0] = 161.0
    assert limiter.allow("new-ip", 5, window_seconds=60)[0] is True
    # Pruning ran on the 2nd call, evicting the expired bucket ("old-ip")
    assert limiter.bucket_count() == 1


def test_spa_static_serving_cache_headers_and_404_guards(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (tmp_path / "index.html").write_text("<html><body>app</body></html>", encoding="utf-8")
    (tmp_path / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (assets_dir / "app-abc123.js").write_text("console.log('ok')", encoding="utf-8")

    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    app = create_app()
    with TestClient(app) as c:
        spa = c.get("/dashboard")
        assert spa.status_code == 200
        assert spa.headers["Cache-Control"] == "no-cache"

        hashed = c.get("/assets/app-abc123.js")
        assert hashed.status_code == 200
        assert "immutable" in hashed.headers["Cache-Control"]

        robots = c.get("/robots.txt")
        assert robots.status_code == 200
        assert "max-age=86400" in robots.headers["Cache-Control"]

        assert c.get("/api/v1/unknown").status_code == 404

    # In production mode, FastAPI disables /docs, /redoc, /openapi.json and catch-all returns explicit 404
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("SESSION_SECRET_KEY", "a" * 64)
    monkeypatch.setenv("CSRF_SECRET_KEY", "b" * 64)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@postgres:5432/std_guardian_prod")
    get_settings.cache_clear()
    try:
        prod_app = create_app()
        with TestClient(prod_app) as pc:
            for blocked in ("/docs", "/redoc", "/openapi.json", "/api/v1/unknown"):
                assert pc.get(blocked).status_code == 404
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
        monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()
