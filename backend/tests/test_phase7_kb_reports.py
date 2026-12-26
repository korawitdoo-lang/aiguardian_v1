"""Automated Phase 7 tests: KB/RAG ACL isolation, IT Ops Agent KB integration, Reports & Formula-Injection safe export."""

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]


def test_kb_rag_acl_prevents_cross_role_leakage(client: TestClient) -> None:
    po_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")

    # Public employee KB doc
    pub = client.post(
        "/api/v1/kb/documents",
        headers={"X-CSRF-Token": po_csrf},
        json={
            "title": "VPN Guide",
            "category": "Network",
            "content": "How to reset corporate VPN tunnel step by step.",
            "min_role_code": "employee",
            "department_scope": "All",
        },
    )
    assert pub.status_code == 201, pub.text

    # Confidential security_admin doc
    sec = client.post(
        "/api/v1/kb/documents",
        headers={"X-CSRF-Token": po_csrf},
        json={
            "title": "Secret Incident Key Rotation",
            "category": "Cybersecurity",
            "content": "TOP-SECRET vpn firewall master token rotation procedure.",
            "min_role_code": "security_admin",
            "department_scope": "All",
        },
    )
    assert sec.status_code == 201

    # Employee MUST see ONLY VPN Guide, NEVER Secret Incident Key Rotation
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": po_csrf})
    emp_csrf = _login(client, "emp@stdproduction.co.th", "EmpStrong!2026")

    docs = client.get("/api/v1/kb/documents").json()
    titles = [d["title"] for d in docs]
    assert "VPN Guide" in titles
    assert "Secret Incident Key Rotation" not in titles

    search = client.post("/api/v1/kb/search", headers={"X-CSRF-Token": emp_csrf}, json={"query": "vpn"})
    assert search.status_code == 200
    assert all("TOP-SECRET" not in r["snippet"] for r in search.json())

    # Knowledge functionality via IT Operations Agent (Acceptance Criteria #6)
    sess = client.post("/api/v1/chat/sessions", headers={"X-CSRF-Token": emp_csrf}, json={"title": "KB Query"})
    turn = client.post(
        f"/api/v1/chat/sessions/{sess.json()['session_uuid']}/messages",
        headers={"X-CSRF-Token": emp_csrf},
        json={"content": "ขอคู่มือ reset vpn หน่อย"},
    )
    assert turn.status_code == 200
    assert turn.json()["selected_agent"] == "it_ops_agent"
    assert "kb.rag_search" in turn.json()["tools_used"]
    assert "VPN Guide" in turn.json()["reply_text"]
    assert "TOP-SECRET" not in turn.json()["reply_text"]


def test_reports_and_csv_formula_injection_neutralization(client: TestClient) -> None:
    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    # Create ticket containing Excel formula injection payload
    client.post(
        "/api/v1/tickets",
        headers={"X-CSRF-Token": csrf},
        json={
            "department": "Finance",
            "problem_category": "Spreadsheet",
            "description": "=cmd|'/C calc'!A0",
            "priority": "low",
        },
    )

    it_rep = client.get("/api/v1/reports/it")
    assert it_rep.status_code == 200
    assert it_rep.json()["tickets_total"] == 1

    sec_rep = client.get("/api/v1/reports/security")
    assert sec_rep.status_code == 200
    assert "by_risk_level" in sec_rep.json()

    export = client.get("/api/v1/reports/export?report_type=tickets")
    assert export.status_code == 200
    csv_text = export.content.decode("utf-8-sig")
    assert "'=cmd|'/C calc'!A0" in csv_text
