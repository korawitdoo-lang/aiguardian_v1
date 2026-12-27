"""Automated Phase 4 tests: CRUD APIs, ACLs, privilege escalation, real Dashboard KPIs, secret masking, demo guard."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AgentExecution, SecurityEvent, User
from app.scripts.seed_demo import run_demo_seed


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]


def test_user_management_blocks_it_admin_privilege_escalation(client: TestClient, db_session: Session) -> None:
    csrf = _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")

    # IT Admin can list users and create a standard employee
    assert client.get("/api/v1/admin/users").status_code == 200
    create_emp = client.post(
        "/api/v1/admin/users",
        headers={"X-CSRF-Token": csrf},
        json={
            "employee_id": "EMP-099",
            "employee_name": "New Hire",
            "department": "Sales",
            "position": "Staff",
            "email": "newhire@stdproduction.co.th",
            "password": "StrongPassword!99",
            "role_code": "employee",
        },
    )
    assert create_emp.status_code == 201, create_emp.text

    # IT Admin MUST NOT create a project_owner
    esc = client.post(
        "/api/v1/admin/users",
        headers={"X-CSRF-Token": csrf},
        json={
            "employee_id": "EMP-100",
            "employee_name": "Fake PO",
            "department": "IT",
            "position": "Director",
            "email": "fakepo@stdproduction.co.th",
            "password": "StrongPassword!100",
            "role_code": "project_owner",
        },
    )
    assert esc.status_code == 403

    # IT Admin MUST NOT promote existing user to project_owner
    new_id = create_emp.json()["id"]
    promote = client.patch(
        f"/api/v1/admin/users/{new_id}",
        headers={"X-CSRF-Token": csrf},
        json={"role_code": "project_owner"},
    )
    assert promote.status_code == 403

    roles_resp = client.get("/api/v1/admin/roles")
    assert roles_resp.status_code == 200
    assert any(r["code"] == "project_owner" for r in roles_resp.json())


def test_assets_crud_and_qr_lookup(client: TestClient) -> None:
    csrf = _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")
    create_resp = client.post(
        "/api/v1/assets",
        headers={"X-CSRF-Token": csrf},
        json={
            "asset_id": "AST-T-001",
            "asset_name": "Core Switch SW-01",
            "asset_type": "Network",
            "brand": "Cisco",
            "model": "C9300",
            "serial_number": "CSW9300-001",
            "ip_address": "10.10.1.1",
            "department": "IT",
            "qr_code": "QR-TEST-001",
        },
    )
    assert create_resp.status_code == 201, create_resp.text

    lookup = client.post("/api/v1/qr/lookup", headers={"X-CSRF-Token": csrf}, json={"code": "QR-TEST-001"})
    assert lookup.status_code == 200
    assert lookup.json()["asset_id"] == "AST-T-001"

    patch = client.patch(
        "/api/v1/assets/AST-T-001",
        headers={"X-CSRF-Token": csrf},
        json={"asset_status": "in_maintenance"},
    )
    assert patch.status_code == 200
    assert patch.json()["asset_status"] == "in_maintenance"


def test_ticket_object_level_acl(client: TestClient) -> None:
    # Employee creates own ticket
    emp_csrf = _login(client, "emp@stdproduction.co.th", "EmpStrong!2026")
    t1 = client.post(
        "/api/v1/tickets",
        headers={"X-CSRF-Token": emp_csrf},
        json={
            "department": "Operations",
            "problem_category": "VPN",
            "description": "Cannot connect to VPN from remote site.",
            "priority": "high",
        },
    )
    assert t1.status_code == 201, t1.text
    emp_ticket_id = t1.json()["ticket_id"]

    # IT Admin creates another ticket
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": emp_csrf})
    admin_csrf = _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")
    t2 = client.post(
        "/api/v1/tickets",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "department": "IT",
            "problem_category": "Server",
            "description": "Internal server disk space warning.",
            "priority": "critical",
        },
    )
    assert t2.status_code == 201
    admin_ticket_id = t2.json()["ticket_id"]

    # Employee logs back in: MUST see only own ticket, MUST get 403 on admin's ticket
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})
    emp_csrf = _login(client, "emp@stdproduction.co.th", "EmpStrong!2026")
    listed = client.get("/api/v1/tickets")
    assert listed.status_code == 200
    ids = [t["ticket_id"] for t in listed.json()]
    assert emp_ticket_id in ids
    assert admin_ticket_id not in ids

    assert client.get(f"/api/v1/tickets/{admin_ticket_id}").status_code == 403


def test_dashboard_kpis_reflect_real_db_counts(client: TestClient, db_session: Session) -> None:
    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    client.post(
        "/api/v1/assets",
        headers={"X-CSRF-Token": csrf},
        json={
            "asset_name": "Test Server",
            "asset_type": "Server",
            "serial_number": "SRV-KPI-1",
            "department": "IT",
        },
    )
    client.post(
        "/api/v1/tickets",
        headers={"X-CSRF-Token": csrf},
        json={
            "department": "IT",
            "problem_category": "Hardware",
            "description": "Check power supply unit.",
            "priority": "medium",
        },
    )
    db_session.add(
        SecurityEvent(
            event_id="SEC-KPI-1",
            event_type="Port Scan",
            source="IDS",
            target="10.10.20.10",
            risk_level="Critical",
            security_status="open",
        )
    )
    owner = db_session.execute(select(User).where(User.email == "owner@stdproduction.co.th")).scalar_one()
    db_session.add(
        AgentExecution(
            execution_uuid="exec-kpi-1",
            triggered_by_id=owner.id,
            orchestrator_plan="test",
            selected_agent="it_ops_agent",
            status="completed",
            risk_level="Low",
        )
    )
    db_session.commit()

    summary = client.get("/api/v1/dashboard/summary")
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_it_assets"] == 1
    assert data["open_tickets"] == 1
    assert data["security_alerts"] == 1
    assert data["critical_vulnerabilities"] == 1
    assert data["completed_agent_tasks"] == 1
    assert data["database_status"] == "up"

    charts = client.get("/api/v1/dashboard/charts")
    assert charts.status_code == 200
    assert len(charts.json()["security_risk_distribution"]) == 4


def test_secret_settings_are_encrypted_and_masked(client: TestClient) -> None:
    csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    raw_secret = "sk-super-secret-value-12345"
    put_resp = client.put(
        "/api/v1/admin/settings/openai_api_key",
        headers={"X-CSRF-Token": csrf},
        json={"value": raw_secret, "is_secret": True, "description": "OpenAI Backend Key"},
    )
    assert put_resp.status_code == 200
    body = put_resp.json()
    assert raw_secret not in body["value"]
    assert body["value"].endswith("****")
    assert body["is_configured"] is True

    # Non-Project Owner MUST NOT read/write settings
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    _login(client, "itadmin@stdproduction.co.th", "AdminStrong!2026")
    assert client.get("/api/v1/admin/settings").status_code == 403


def test_demo_seed_refuses_production_env(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.setenv("SESSION_SECRET_KEY", "a" * 64)
    monkeypatch.setenv("CSRF_SECRET_KEY", "b" * 64)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@postgres:5432/std_guardian_prod")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="strictly forbidden in production"):
            run_demo_seed(db_session)
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
        monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()


def test_admin_unlock_resets_lockout_state(client: TestClient) -> None:
    # Trigger lockout on employee account
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": "emp@stdproduction.co.th", "password": "wrong"})
    locked = client.post("/api/v1/auth/login", json={"email": "emp@stdproduction.co.th", "password": "EmpStrong!2026"})
    assert locked.status_code == 401
    assert "locked" in locked.json()["detail"].lower()

    # Admin sets account_status='active' -> must clear failed_login_attempts and locked_until
    owner_csrf = _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    users = client.get("/api/v1/admin/users").json()
    emp_id = next(u["id"] for u in users if u["email"] == "emp@stdproduction.co.th")
    unlock = client.patch(
        f"/api/v1/admin/users/{emp_id}",
        headers={"X-CSRF-Token": owner_csrf},
        json={"account_status": "active"},
    )
    assert unlock.status_code == 200
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": owner_csrf})

    ok_login = client.post("/api/v1/auth/login", json={"email": "emp@stdproduction.co.th", "password": "EmpStrong!2026"})
    assert ok_login.status_code == 200


def test_llm_client_reads_encrypted_system_setting(db_session: Session) -> None:
    from app.agents.llm_client import _resolve_openai_api_key
    from app.core.encryption import encrypt_field
    from app.models import SystemSetting

    db_session.add(
        SystemSetting(
            setting_key="openai_api_key",
            setting_value_enc=encrypt_field("sk-from-db-settings-9999"),
            is_secret=True,
        )
    )
    db_session.commit()
    assert _resolve_openai_api_key(db_session) == "sk-from-db-settings-9999"


def test_batched_roles_and_session_permission_cache(client: TestClient, db_session: Session) -> None:
    from app.models import Role
    from app.services.rbac_service import get_user_permission_codes

    _login(client, "owner@stdproduction.co.th", "OwnerStrong!2026")
    roles = client.get("/api/v1/admin/roles").json()
    by_code = {r["code"]: r for r in roles}
    assert by_code["project_owner"]["user_count"] == 1
    assert len(by_code["project_owner"]["permissions"]) >= 20
    assert by_code["employee"]["user_count"] == 1

    # Verify per-session permission cache populates and reuses without re-querying
    po = db_session.execute(select(Role).where(Role.code == "project_owner")).scalar_one()
    p1 = get_user_permission_codes(db_session, po.id)
    p2 = get_user_permission_codes(db_session, po.id)
    assert p1 is p2
    assert "approval:decide" in p1
