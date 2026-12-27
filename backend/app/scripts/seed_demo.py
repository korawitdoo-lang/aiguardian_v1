"""Demo-ONLY database seed script.

CRITICAL SAFETY GUARD: Refuses to run when APP_ENV == 'production'.
Never mixes demo data with production databases.
"""

import os
import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password, sha256_hex, utcnow
from app.models import AgentExecution, ITAsset, ITTicket, KBChunk, KBDocument, Role, SecurityEvent, User
from app.services.approval_service import create_approval_request
from app.services.rbac_service import seed_default_rbac


def run_demo_seed(db: Session, *, allow_env: tuple[str, ...] = ("demo", "test")) -> dict[str, int]:
    settings = get_settings()
    if settings.app_env not in allow_env:
        raise RuntimeError(
            f"Refusing to run demo seed in APP_ENV={settings.app_env!r}. Demo data is strictly forbidden in production."
        )

    seed_default_rbac(db)
    roles = {r.code: r for r in db.execute(select(Role)).scalars().all()}

    demo_admin_email = os.getenv("DEMO_ADMIN_EMAIL", "owner@stdproduction.co.th").strip().lower()
    default_password = os.getenv("DEMO_SEED_PASSWORD", "")
    if len(default_password) < 8:
        raise RuntimeError(
            "DEMO_SEED_PASSWORD environment variable must be set (minimum 8 characters) before running seed_demo."
        )
    demo_users = [
        ("DEMO-001", "Project Owner (Demo)", "IT Executive", "IT Director", demo_admin_email, "project_owner"),
        ("DEMO-002", "Somchai K. (Demo)", "IT Security", "Security Lead", "security@stdproduction.co.th", "security_admin"),
        ("DEMO-003", "Nattapong P. (Demo)", "IT Operations", "IT Admin", "itadmin@stdproduction.co.th", "it_admin"),
        ("DEMO-004", "Anong R. (Demo)", "Accounting", "Staff", "employee@stdproduction.co.th", "employee"),
        ("DEMO-005", "Vichai D. (Demo)", "Compliance", "Auditor", "auditor@stdproduction.co.th", "auditor"),
    ]
    created_users = 0
    for emp_id, name, dept, pos, email, role_code in demo_users:
        if db.execute(select(User).where(User.email == email)).scalar_one_or_none() is None:
            db.add(
                User(
                    employee_id=emp_id,
                    employee_name=name,
                    department=dept,
                    position=pos,
                    email=email,
                    password_hash=hash_password(default_password),
                    role_id=roles[role_code].id,
                    account_status="active",
                )
            )
            created_users += 1
    db.commit()

    it_admin = db.execute(select(User).where(User.email == "itadmin@stdproduction.co.th")).scalar_one()
    employee = db.execute(select(User).where(User.email == "employee@stdproduction.co.th")).scalar_one()

    created_assets = 0
    demo_assets = [
        ("AST-DEMO-001", "Core Firewall GW-01", "Network", "Fortinet", "FortiGate 100F", "FG-DEMO-001", "10.10.0.1", "IT Infrastructure", "QR-DEMO-001"),
        ("AST-DEMO-002", "Staging App Server", "Server", "Dell", "PowerEdge R650", "DL-DEMO-002", "10.10.20.10", "IT Infrastructure", "QR-DEMO-002"),
        ("AST-DEMO-003", "Finance Laptop 01", "Laptop", "Apple", "MacBook Pro 14", "AP-DEMO-003", "10.10.30.45", "Finance", "QR-DEMO-003"),
    ]
    for a_id, name, a_type, brand, model, serial, ip, dept, qr in demo_assets:
        if db.execute(select(ITAsset).where(ITAsset.asset_id == a_id)).scalar_one_or_none() is None:
            db.add(
                ITAsset(
                    asset_id=a_id,
                    asset_name=name,
                    asset_type=a_type,
                    brand=brand,
                    model=model,
                    serial_number=serial,
                    ip_address=ip,
                    department=dept,
                    responsible_employee_id=it_admin.id,
                    asset_status="active",
                    qr_code=qr,
                )
            )
            created_assets += 1
    db.commit()

    created_tickets = 0
    if db.execute(select(ITTicket).where(ITTicket.ticket_id == "TKT-DEMO-001")).scalar_one_or_none() is None:
        db.add(
            ITTicket(
                ticket_id="TKT-DEMO-001",
                requester_id=employee.id,
                department="Accounting",
                problem_category="Network / VPN",
                description="Cannot connect to corporate VPN from branch office.",
                priority="high",
                status="open",
                created_date=utcnow(),
            )
        )
        created_tickets += 1
    if db.execute(select(ITTicket).where(ITTicket.ticket_id == "TKT-DEMO-002")).scalar_one_or_none() is None:
        db.add(
            ITTicket(
                ticket_id="TKT-DEMO-002",
                requester_id=employee.id,
                department="Accounting",
                problem_category="Account",
                description="Password unlock request completed.",
                priority="low",
                assigned_technician_id=it_admin.id,
                status="resolved",
                resolution="Unlocked account after identity verification.",
                created_date=utcnow(),
                closed_date=utcnow(),
            )
        )
        created_tickets += 1
    db.commit()

    if db.execute(select(SecurityEvent).where(SecurityEvent.event_id == "SEC-DEMO-001")).scalar_one_or_none() is None:
        db.add(
            SecurityEvent(
                event_id="SEC-DEMO-001",
                event_type="Unexpected Open Port",
                source="Internal Monitor",
                target="10.10.20.10:8080",
                risk_level="Critical",
                recommended_action="Request Project Owner approval before running scoped Nmap scan.",
                security_status="remediation_pending",
                detection_date=utcnow(),
            )
        )
        db.commit()

    if db.execute(select(AgentExecution)).first() is None:
        db.add(
            AgentExecution(
                execution_uuid=str(uuid.uuid4()),
                triggered_by_id=employee.id,
                orchestrator_plan="Classify VPN ticket -> create ticket",
                selected_agent="it_ops_agent",
                status="completed",
                risk_level="Low",
                summary_output="Created TKT-DEMO-001",
                started_at=utcnow(),
                finished_at=utcnow(),
            )
        )
        db.commit()
        create_approval_request(
            db,
            requested_by=it_admin,
            requested_agent="security_agent",
            tool_name="security.run_nmap_scan",
            action_description="Demo scoped Nmap scan request on staging host 10.10.20.10",
            payload={"target": "10.10.20.10", "args": ["-sV", "--top-ports", "100"], "mode": "mock"},
            rationale="Port 8080 detected on staging host.",
            risk_level="Critical",
            impact_summary="Mock scan only in demo environment.",
        )

    # Seed internal Knowledge Base manuals (idempotent, strictly internal ACL)
    created_kb = 0
    demo_kb = [
        (
            "คู่มือการเชื่อมต่อ VPN และแก้ไขปัญหาเบื้องต้น",
            "Network",
            "vpn_guide.md",
            "employee",
            "All",
            "ขั้นตอนการเชื่อมต่อ VPN บริษัท STD PRODUCTION: 1) ตรวจสอบอินเทอร์เน็ต 2) เปิดโปรแกรม FortiClient VPN 3) ใส่บัญชีองค์กรและยืนยัน MFA หากเชื่อมต่อไม่ได้ให้รีสตาร์ทแอปหรือแจ้งเปิด Ticket หมวด Network / VPN",
        ),
        (
            "นโยบายการจัดการทรัพย์สิน IT และ QR Tagging",
            "Asset Mgmt",
            "asset_qr_policy.md",
            "employee",
            "All",
            "ทรัพย์สิน IT ทุกชิ้นของบริษัทต้องติด QR Tag เช่น QR-DEMO-001 และลงทะเบียน Asset ID, Serial Number, ผู้รับผิดชอบ และแผนก การโอนย้ายหรือปลดระวางทรัพย์สินต้องได้รับการอนุมัติจาก Project Owner ผ่าน Human Approval Center",
        ),
        (
            "ขั้นตอนรับมือเหตุการณ์ความปลอดภัยไซเบอร์ (Incident Playbook)",
            "Cybersecurity",
            "incident_playbook.md",
            "security_admin",
            "All",
            "เมื่อตรวจพบ Security Event ระดับ Critical เช่น unexpected open port หรือ brute force: 1) ตรวจสอบ Authorized Scan Scope 2) ส่งคำขออนุมัติสแกน Nmap/ZAP ที่ Human Approval Center 3) ห้ามสแกนหรือแก้ไขระบบจริงก่อนได้รับอนุมัติ",
        ),
    ]
    for title, category, fname, min_role, dept, content in demo_kb:
        if db.execute(select(KBDocument).where(KBDocument.title == title)).scalar_one_or_none() is None:
            doc = KBDocument(
                doc_uuid=str(uuid.uuid4()),
                title=title,
                category=category,
                file_name=fname,
                file_sha256=sha256_hex(content),
                min_role_code=min_role,
                department_scope=dept,
                index_status="indexed",
                uploaded_by_id=it_admin.id,
            )
            db.add(doc)
            db.flush()
            db.add(
                KBChunk(
                    document_id=doc.id,
                    chroma_chunk_id=f"{doc.doc_uuid}:0",
                    chunk_index=0,
                    content_text=content,
                    min_role_code=min_role,
                    department_scope=dept,
                )
            )
            created_kb += 1
    db.commit()

    return {"users": created_users, "assets": created_assets, "tickets": created_tickets, "kb_docs": created_kb}


def main() -> None:
    from pathlib import Path
    from dotenv import load_dotenv
    from sqlalchemy.orm import sessionmaker
    from app.core.database import build_engine

    env_path_raw = os.getenv("ENV_FILE")
    if env_path_raw:
        env_path = Path(env_path_raw)
    else:
        root_dir = Path(__file__).resolve().parents[3]
        env_demo = root_dir / ".env.demo"
        env_path = env_demo if env_demo.is_file() else root_dir / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)
        get_settings.cache_clear()

    settings = get_settings()
    if settings.app_env not in ("demo", "test"):
        raise RuntimeError(
            f"Refusing to run demo seed in APP_ENV={settings.app_env!r}. Demo data is strictly forbidden in production."
        )

    engine = build_engine(settings.database_url)
    LocalSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    with LocalSession() as db:
        summary = run_demo_seed(db)
        print(f"Demo seed complete: {summary}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
