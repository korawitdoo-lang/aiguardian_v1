"""Automated Phase 6 tests: Authorized Scan Scopes, SSRF/Injection/XXE blocks, HITL Scan Execution."""

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import BadRequestError, ForbiddenError
from app.workers.scanner_adapter import build_safe_nmap_argv, parse_nmap_xml_findings, validate_scan_target


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]


def test_ssrf_command_injection_and_xxe_guards() -> None:
    with pytest.raises(ForbiddenError):
        validate_scan_target("169.254.169.254")
    with pytest.raises(ForbiddenError):
        validate_scan_target("127.0.0.1")
    with pytest.raises(BadRequestError):
        validate_scan_target("10.10.20.1; rm -rf /")
    with pytest.raises(BadRequestError):
        build_safe_nmap_argv("10.10.20.1", ["--script=vuln"])
    assert build_safe_nmap_argv("10.10.20.10") == ["nmap", "-sV", "-T3", "--top-ports", "100", "10.10.20.10/32"]

    with pytest.raises(BadRequestError):
        parse_nmap_xml_findings('<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><nmaprun/>')


def test_authorized_scan_scope_and_approval_gated_execution(client: TestClient) -> None:
    # Non-Project Owner MUST NOT create/activate a scan scope
    admin_csrf = _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")
    deny_scope = client.post(
        "/api/v1/security/scopes",
        headers={"X-CSRF-Token": admin_csrf},
        json={"scope_name": "Unauthorized Scope", "scanner_type": "nmap", "target_cidr_or_domain": "10.10.20.0/24"},
    )
    assert deny_scope.status_code == 403

    # Project Owner creates authorized scope
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})
    po_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    scope_resp = client.post(
        "/api/v1/security/scopes",
        headers={"X-CSRF-Token": po_csrf},
        json={
            "scope_name": "Staging DMZ",
            "scanner_type": "nmap",
            "target_cidr_or_domain": "10.10.20.0/28",
            "exclusions": "10.10.20.1",
            "valid_days": 7,
        },
    )
    assert scope_resp.status_code == 201, scope_resp.text
    scope_id = scope_resp.json()["id"]

    # Out-of-scope target MUST be rejected
    oos = client.post(
        "/api/v1/security/scans/request",
        headers={"X-CSRF-Token": po_csrf},
        json={"scan_scope_id": scope_id, "target": "10.10.99.5", "scanner_type": "nmap"},
    )
    assert oos.status_code == 403

    # Excluded IP MUST be rejected
    excl = client.post(
        "/api/v1/security/scans/request",
        headers={"X-CSRF-Token": po_csrf},
        json={"scan_scope_id": scope_id, "target": "10.10.20.1", "scanner_type": "nmap"},
    )
    assert excl.status_code == 403

    # Valid target creates Pending approval
    req_resp = client.post(
        "/api/v1/security/scans/request",
        headers={"X-CSRF-Token": po_csrf},
        json={"scan_scope_id": scope_id, "target": "10.10.20.10", "scanner_type": "nmap"},
    )
    assert req_resp.status_code == 201, req_resp.text
    apr_id = req_resp.json()["approval_id"]
    sha = req_resp.json()["payload_sha256"]

    # Executing BEFORE approval MUST fail
    pre_exec = client.post(
        "/api/v1/security/scans/execute",
        headers={"X-CSRF-Token": po_csrf},
        json={"approval_id": apr_id, "execution_nonce": "fake-nonce-123456", "scan_scope_id": scope_id, "target": "10.10.20.10", "scanner_type": "nmap"},
    )
    assert pre_exec.status_code == 403

    # Approve via Human Approval Center
    appr = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"X-CSRF-Token": po_csrf},
        json={"expected_payload_sha256": sha},
    )
    assert appr.status_code == 200
    nonce = appr.json()["execution_nonce"]

    # Execute with exact approved target + single-use nonce succeeds
    exec_ok = client.post(
        "/api/v1/security/scans/execute",
        headers={"X-CSRF-Token": po_csrf},
        json={"approval_id": apr_id, "execution_nonce": nonce, "scan_scope_id": scope_id, "target": "10.10.20.10", "scanner_type": "nmap"},
    )
    assert exec_ok.status_code == 200, exec_ok.text
    assert exec_ok.json()["status"] == "Completed"
    assert exec_ok.json()["findings_count"] == 2

    # Replay MUST be blocked
    replay = client.post(
        "/api/v1/security/scans/execute",
        headers={"X-CSRF-Token": po_csrf},
        json={"approval_id": apr_id, "execution_nonce": nonce, "scan_scope_id": scope_id, "target": "10.10.20.10", "scanner_type": "nmap"},
    )
    assert replay.status_code == 403


def test_nmap_xml_import_scores_risk(client: TestClient) -> None:
    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    sample_xml = """
    <nmaprun>
      <host>
        <address addr="10.10.20.12" addrtype="ipv4"/>
        <ports>
          <port protocol="tcp" portid="3306">
            <state state="open"/>
            <service name="mysql"/>
          </port>
          <port protocol="tcp" portid="443">
            <state state="open"/>
            <service name="https"/>
          </port>
        </ports>
      </host>
    </nmaprun>
    """
    resp = client.post(
        "/api/v1/security/scans/import",
        headers={"X-CSRF-Token": csrf},
        json={"format": "nmap_xml", "content": sample_xml},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["imported_count"] == 2

    events = client.get("/api/v1/security/events").json()
    risks = {e["target"]: e["risk_level"] for e in events}
    assert risks["10.10.20.12:3306"] == "Critical"
    assert risks["10.10.20.12:443"] == "Low"


def test_scan_execute_blocked_in_import_only_mode(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    po_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    scope_resp = client.post(
        "/api/v1/security/scopes",
        headers={"X-CSRF-Token": po_csrf},
        json={"scope_name": "ImportOnly Scope", "scanner_type": "nmap", "target_cidr_or_domain": "10.10.30.0/28"},
    )
    scope_id = scope_resp.json()["id"]
    req_resp = client.post(
        "/api/v1/security/scans/request",
        headers={"X-CSRF-Token": po_csrf},
        json={"scan_scope_id": scope_id, "target": "10.10.30.5", "scanner_type": "nmap"},
    )
    apr_id = req_resp.json()["approval_id"]
    sha = req_resp.json()["payload_sha256"]
    appr = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"X-CSRF-Token": po_csrf},
        json={"expected_payload_sha256": sha},
    )
    nonce = appr.json()["execution_nonce"]

    monkeypatch.setenv("SCANNER_MODE", "import_only")
    get_settings.cache_clear()
    try:
        blocked = client.post(
            "/api/v1/security/scans/execute",
            headers={"X-CSRF-Token": po_csrf},
            json={"approval_id": apr_id, "execution_nonce": nonce, "scan_scope_id": scope_id, "target": "10.10.30.5", "scanner_type": "nmap"},
        )
        assert blocked.status_code == 403
        assert "import_only" in blocked.json()["detail"]
    finally:
        monkeypatch.setenv("SCANNER_MODE", "mock")
        get_settings.cache_clear()


def test_agent_scan_proposal_matches_execute_payload_when_scope_exists(client: TestClient) -> None:
    po_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    scope_resp = client.post(
        "/api/v1/security/scopes",
        headers={"X-CSRF-Token": po_csrf},
        json={"scope_name": "Agent DMZ", "scanner_type": "nmap", "target_cidr_or_domain": "10.10.40.0/28"},
    )
    assert scope_resp.status_code == 201
    scope_id = scope_resp.json()["id"]

    sess = client.post("/api/v1/chat/sessions", headers={"X-CSRF-Token": po_csrf}, json={"title": "Agent Scan"})
    sid = sess.json()["session_uuid"]
    turn = client.post(
        f"/api/v1/chat/sessions/{sid}/messages",
        headers={"X-CSRF-Token": po_csrf},
        json={"content": "ช่วยสแกน nmap เป้าหมาย 10.10.40.8"},
    )
    assert turn.status_code == 200
    apr_id = turn.json()["approval_id"]
    assert apr_id is not None

    apr = client.get(f"/api/v1/approvals/{apr_id}").json()
    appr = client.post(
        f"/api/v1/approvals/{apr_id}/approve",
        headers={"X-CSRF-Token": po_csrf},
        json={"expected_payload_sha256": apr["payload_sha256"]},
    )
    assert appr.status_code == 200
    nonce = appr.json()["execution_nonce"]

    exec_ok = client.post(
        "/api/v1/security/scans/execute",
        headers={"X-CSRF-Token": po_csrf},
        json={
            "approval_id": apr_id,
            "execution_nonce": nonce,
            "scan_scope_id": scope_id,
            "target": "10.10.40.8/32",
            "scanner_type": "nmap",
        },
    )
    assert exec_ok.status_code == 200, exec_ok.text
    assert exec_ok.json()["status"] == "Completed"
