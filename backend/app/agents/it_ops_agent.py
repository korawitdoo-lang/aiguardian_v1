"""IT Operations Agent — Strictly grounded in PostgreSQL & internal KB/RAG ONLY.

NEVER calls external LLM APIs for internal database records or internal manuals.
"""

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.agents.tool_registry import authorize_and_log_tool, record_tool_outcome
from app.core.security import utcnow
from app.models.approval import ApprovalRequest
from app.models.audit import AuditLog
from app.models.it_ops import ITAsset, ITTicket
from app.models.kb import KBDocument, allowed_role_codes_for
from app.models.rbac import Role, RolePermission
from app.models.security_ops import AgentExecution, SecurityEvent
from app.models.user import User
from app.services.audit_service import verify_audit_chain
from app.services.rbac_service import has_permission

AGENT_NAME = "it_ops_agent"
_QR_RE = re.compile(r"\b(?:QR|AST)-[A-Z0-9-]+\b", re.IGNORECASE)
_TKT_RE = re.compile(r"\bTKT-[A-Z0-9-]+\b", re.IGNORECASE)


@dataclass
class AgentOutcome:
    reply_text: str
    tools_used: list[str] = field(default_factory=list)
    risk_level: str = "Low"
    status: str = "completed"
    approval_id: str | None = None
    provider: str = "internal_only"
    data_source: str = "internal_db"  # internal_db | internal_kb | not_found_internal | external_general_api
    external_api_called: bool = False
    link_to: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def _classify_ticket(text: str) -> tuple[str, str]:
    low = text.lower()
    if any(k in low for k in ("vpn", "wifi", "wi-fi", "network", "internet", "lan", "เน็ต", "เครือข่าย")):
        return "Network / VPN", "high"
    if any(k in low for k in ("password", "unlock", "login", "account", "email", "รหัสผ่าน", "ล็อก", "อีเมล")):
        return "Account / Access", "medium"
    if any(k in low for k in ("laptop", "printer", "battery", "hardware", "monitor", "โน้ตบุ๊ก", "เครื่องปริ้น", "แบต")):
        return "Hardware", "medium"
    return "General IT Support", "low"


def _is_create_ticket_intent(low: str) -> bool:
    return any(
        k in low
        for k in ("create ticket", "open ticket", "สร้าง ticket", "เปิด ticket", "แจ้งซ่อม", "เปิดใบแจ้ง", "แจ้งปัญหา")
    )


def run_it_ops_agent(
    db: Session,
    *,
    execution_id: int,
    user: User,
    message: str,
    request_id: str | None = None,
) -> AgentOutcome:
    low = message.lower()

    # 1) Create Ticket (explicit action intent)
    if _is_create_ticket_intent(low):
        category, priority = _classify_ticket(message)
        tool_name = "ticket.create"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"category": category, "priority": priority}, request_id=request_id,
        )
        ticket = ITTicket(
            ticket_id=f"TKT-{uuid.uuid4().hex[:8].upper()}",
            requester_id=user.id,
            department=user.department,
            problem_category=category,
            description=message.strip(),
            priority=priority,
            status="open",
            created_date=utcnow(),
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"ticket_id": ticket.ticket_id, "category": category, "priority": priority},
            approval_required=False, status="completed",
        )
        return AgentOutcome(
            reply_text=(
                f"สร้าง Ticket ลงฐานข้อมูลระบบเรียบร้อยแล้วครับ\n"
                f"- เลขที่: {ticket.ticket_id}\n"
                f"- หมวดหมู่: {category}\n"
                f"- ความเร่งด่วน: {priority}\n"
                f"- สถานะ: open"
            ),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/helpdesk",
            extra={"ticket_id": ticket.ticket_id},
        )

    # 2) Dashboard KPI Summary
    if any(k in low for k in ("ภาพรวม", "dashboard", "kpi", "สรุประบบ", "สถานะระบบ", "system health", "summary")):
        tool_name = "dashboard.summary"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"scope": "summary"}, request_id=request_id,
        )
        total_assets = int(db.execute(select(func.count(ITAsset.id))).scalar_one())
        open_tickets = int(
            db.execute(select(func.count(ITTicket.id)).where(ITTicket.status.in_(["open", "in_progress", "pending_user"]))).scalar_one()
        )
        resolved_tickets = int(
            db.execute(select(func.count(ITTicket.id)).where(ITTicket.status.in_(["resolved", "closed"]))).scalar_one()
        )
        sec_alerts = int(
            db.execute(select(func.count(SecurityEvent.id)).where(SecurityEvent.security_status.in_(["open", "investigating", "remediation_pending"]))).scalar_one()
        )
        crit_vulns = int(
            db.execute(select(func.count(SecurityEvent.id)).where(SecurityEvent.risk_level == "Critical", SecurityEvent.security_status != "closed")).scalar_one()
        )
        pending_approvals = int(
            db.execute(select(func.count(ApprovalRequest.id)).where(ApprovalRequest.approval_status == "Pending")).scalar_one()
        )
        completed_tasks = int(
            db.execute(select(func.count(AgentExecution.id)).where(AgentExecution.status == "completed")).scalar_one()
        )
        failed_tasks = int(
            db.execute(select(func.count(AgentExecution.id)).where(AgentExecution.status == "failed")).scalar_one()
        )
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"scope": "summary"}, approval_required=False, status="completed",
        )
        return AgentOutcome(
            reply_text=(
                "สรุปข้อมูลจริงจากฐานข้อมูลระบบ (Dashboard KPIs):\n"
                f"- ทรัพย์สิน IT ทั้งหมด: {total_assets} รายการ\n"
                f"- Ticket ที่เปิดอยู่: {open_tickets} | แก้ไขแล้ว: {resolved_tickets}\n"
                f"- Security Alerts: {sec_alerts} | Critical: {crit_vulns}\n"
                f"- คำขอรออนุมัติ (Pending Approvals): {pending_approvals} รายการ\n"
                f"- งาน AI Agent สำเร็จ: {completed_tasks} | ล้มเหลว: {failed_tasks}\n"
                f"- Active Agents: 3 (Orchestrator, IT Ops, Security)"
            ),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/dashboard",
        )

    # 3) Pending Approvals (Read-Only)
    if any(k in low for k in ("รออนุมัติ", "อนุมัติ", "approval", "pending")):
        tool_name = "approval.list_pending"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"status": "all_recent"}, request_id=request_id,
        )
        rows = db.execute(
            select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc()).limit(10)
        ).scalars().all()
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"count": len(rows)}, approval_required=False, status="completed",
        )
        pending = [r for r in rows if r.approval_status == "Pending"]
        if not rows:
            reply = "ไม่พบรายการคำขออนุมัติในฐานข้อมูลระบบครับ"
        else:
            lines = [
                f"- {r.approval_id} [{r.risk_level} | {r.approval_status}] {r.action_description}"
                for r in rows[:6]
            ]
            reply = (
                f"พบรายการคำขออนุมัติทั้งหมด {len(rows)} รายการ (รออนุมัติ Pending: {len(pending)} รายการ):\n"
                + "\n".join(lines)
                + "\n(หมายเหตุ: AI ไม่สามารถอนุมัติคำขอแทน Project Owner ได้ กรุณาดำเนินการที่หน้า Human Approval Center)"
            )
        return AgentOutcome(
            reply_text=reply,
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/approvals",
        )

    # 4) Users & Roles Summary
    if any(k in low for k in ("ผู้ใช้", "พนักงาน", "บัญชี", "user", "บทบาท", "สิทธิ์", "role", "rbac")):
        wants_roles = any(k in low for k in ("บทบาท", "สิทธิ์", "role", "rbac"))
        tool_name = "roles.summary" if wants_roles else "users.summary"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"query": tool_name}, request_id=request_id,
        )
        if wants_roles:
            roles = db.execute(select(Role).order_by(Role.id.asc())).scalars().all()
            lines = []
            for r in roles:
                pcount = int(db.execute(select(func.count(RolePermission.permission_id)).where(RolePermission.role_id == r.id)).scalar_one())
                ucount = int(db.execute(select(func.count(User.id)).where(User.role_id == r.id)).scalar_one())
                lines.append(f"- {r.code} ({r.name}): {pcount} สิทธิ์ | {ucount} ผู้ใช้")
            record_tool_outcome(
                db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
                args={"roles": len(roles)}, approval_required=False, status="completed",
            )
            return AgentOutcome(
                reply_text=f"ข้อมูลบทบาทและสิทธิ์ (RBAC) จากฐานข้อมูล ({len(roles)} Roles):\n" + "\n".join(lines),
                tools_used=[tool_name],
                data_source="internal_db",
                link_to="/admin/roles",
            )

        users = db.execute(select(User).options(joinedload(User.role)).order_by(User.id.asc()).limit(20)).scalars().all()
        lines = [f"- {u.employee_id} | {u.employee_name} ({u.email}) — role: {u.role.code}, status: {u.account_status}" for u in users]
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"users": len(users)}, approval_required=False, status="completed",
        )
        return AgentOutcome(
            reply_text=f"รายชื่อผู้ใช้งานจากฐานข้อมูล ({len(users)} บัญชี):\n" + "\n".join(lines),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/admin/users",
        )

    # 5) Audit Log & Hash Chain Verification
    if any(k in low for k in ("audit", "hash chain", "hash", "บันทึกกิจกรรม", "ประวัติการแก้ไข")):
        tool_name = "audit.summary"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"verify_chain": True}, request_id=request_id,
        )
        chain = verify_audit_chain(db)
        recent = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(5)).scalars().all()
        lines = [
            f"- #{a.id} [{a.outcome}] {a.action} ({a.resource_type}:{a.resource_id or '-'})"
            for a in recent
        ]
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"valid": chain["valid"], "checked": chain["checked"]}, approval_required=False, status="completed",
        )
        chain_txt = (
            f"ถูกต้องสมบูรณ์ (ตรวจสอบ {chain['checked']} รายการ ไม่พบการแก้ไขย้อนหลัง)"
            if chain["valid"]
            else f"พบความผิดปกติที่ ID {chain['broken_at_id']} ({chain['reason']})"
        )
        return AgentOutcome(
            reply_text=f"ผลตรวจ Audit Log & SHA-256 Hash Chain: {chain_txt}\nรายการล่าสุด:\n" + ("\n".join(lines) or "- ไม่มีรายการ"),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/admin/audit-logs",
        )

    # 6) Agent Execution History
    if any(k in low for k in ("ประวัติ agent", "agent history", "การทำงานของ agent", "execution")):
        tool_name = "agent.history_summary"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"limit": 5}, request_id=request_id,
        )
        runs = db.execute(select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(6)).scalars().all()
        lines = [f"- {r.execution_uuid[:8]} [{r.selected_agent} | {r.status}] risk={r.risk_level}" for r in runs]
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"count": len(runs)}, approval_required=False, status="completed",
        )
        return AgentOutcome(
            reply_text=f"ประวัติการทำงาน Agent ล่าสุด ({len(runs)} รายการ):\n" + ("\n".join(lines) or "- ยังไม่มีประวัติ"),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/agents/history",
        )

    # 7) Reports Summary
    if any(k in low for k in ("รายงาน", "report", "export", "ส่งออก")):
        tool_name = "reports.summary"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"type": "all"}, request_id=request_id,
        )
        assets_total = int(db.execute(select(func.count(ITAsset.id))).scalar_one())
        tickets_total = int(db.execute(select(func.count(ITTicket.id))).scalar_one())
        sec_total = int(db.execute(select(func.count(SecurityEvent.id))).scalar_one())
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"type": "all"}, approval_required=False, status="completed",
        )
        return AgentOutcome(
            reply_text=(
                "สรุปรายงานจากฐานข้อมูลระบบ:\n"
                f"- รายงานทรัพย์สิน IT: {assets_total} รายการ (/api/v1/reports/export?report_type=assets)\n"
                f"- รายงาน IT Tickets: {tickets_total} รายการ (/api/v1/reports/export?report_type=tickets)\n"
                f"- รายงาน Security Events: {sec_total} รายการ (/api/v1/reports/export?report_type=security)\n"
                "รองรับส่งออก CSV (UTF-8) ที่ป้องกัน Formula Injection แล้วครับ"
            ),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/reports",
        )

    # 8) QR / IT Asset Lookup & Summary
    qr_match = _QR_RE.search(message)
    if qr_match or any(k in low for k in ("qr", "asset", "ทรัพย์สิน", "ครุภัณฑ์", "อุปกรณ์", "เครื่อง", "เซิร์ฟเวอร์")):
        code = qr_match.group(0).upper() if qr_match else ""
        tool_name = "asset.lookup_by_qr" if code.startswith("QR-") else "asset.lookup"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"code": code}, request_id=request_id,
        )
        if code:
            asset = db.execute(
                select(ITAsset).where(or_(ITAsset.qr_code == code, ITAsset.asset_id == code))
            ).scalar_one_or_none()
            record_tool_outcome(
                db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
                args={"code": code, "found": asset is not None}, approval_required=False, status="completed",
            )
            if asset:
                return AgentOutcome(
                    reply_text=(
                        f"ข้อมูลทรัพย์สินจากฐานข้อมูล:\n"
                        f"- Asset ID: {asset.asset_id} ({asset.asset_name})\n"
                        f"- ประเภท: {asset.asset_type} | ยี่ห้อ/รุ่น: {asset.brand} {asset.model}\n"
                        f"- Serial: {asset.serial_number} | IP: {asset.ip_address or '-'}\n"
                        f"- แผนก: {asset.department} | สถานะ: {asset.asset_status} | QR: {asset.qr_code}"
                    ),
                    tools_used=[tool_name],
                    data_source="internal_db",
                    link_to="/assets",
                    extra={"asset_id": asset.asset_id},
                )
            return AgentOutcome(
                reply_text=f"ไม่พบข้อมูลทรัพย์สินรหัส {code} ในฐานข้อมูลระบบครับ",
                tools_used=[tool_name],
                data_source="not_found_internal",
                link_to="/assets",
            )

        assets = db.execute(select(ITAsset).order_by(ITAsset.id.asc()).limit(10)).scalars().all()
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"count": len(assets)}, approval_required=False, status="completed",
        )
        if not assets:
            return AgentOutcome(reply_text="ยังไม่มีรายการทรัพย์สิน IT ในฐานข้อมูลระบบครับ", tools_used=[tool_name], data_source="not_found_internal", link_to="/assets")
        lines = [f"- {a.asset_id} | {a.asset_name} ({a.asset_type}, {a.department}) [{a.asset_status}] QR: {a.qr_code}" for a in assets]
        return AgentOutcome(
            reply_text=f"รายการทรัพย์สิน IT จากฐานข้อมูล ({len(assets)} รายการ):\n" + "\n".join(lines),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/assets",
        )

    # 9) Ticket Search / Status (object-level ACL enforced!)
    tkt_match = _TKT_RE.search(message)
    if tkt_match or any(k in low for k in ("ticket", "ตั๋ว", "ใบแจ้ง", "helpdesk", "แจ้งซ่อม", "งานค้าง")):
        tool_name = "ticket.search"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"ticket_id": tkt_match.group(0).upper() if tkt_match else None}, request_id=request_id,
        )
        can_all = has_permission(db, user, "ticket:read_all")
        stmt = select(ITTicket).order_by(ITTicket.created_date.desc()).limit(10)
        if not can_all:
            stmt = stmt.where(ITTicket.requester_id == user.id)
        if tkt_match:
            stmt = stmt.where(ITTicket.ticket_id == tkt_match.group(0).upper())
        tickets = db.execute(stmt).scalars().all()
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"count": len(tickets)}, approval_required=False, status="completed",
        )
        if not tickets:
            return AgentOutcome(reply_text="ไม่พบรายการ IT Ticket ที่สิทธิ์ของคุณเข้าถึงได้ในฐานข้อมูลครับ", tools_used=[tool_name], data_source="not_found_internal", link_to="/helpdesk")
        lines = [f"- {t.ticket_id} [{t.priority} | {t.status}] {t.problem_category}: {t.description[:80]}" for t in tickets]
        return AgentOutcome(
            reply_text=f"รายการ IT Tickets จากฐานข้อมูล ({len(tickets)} รายการ):\n" + "\n".join(lines),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/helpdesk",
        )

    # 10) Internal Knowledge Base / Manuals (ACL-Enforced RAG ONLY — NO external API)
    from app.api.v1.kb import search_kb_chunks_for_user

    tool_name = "kb.rag_search"
    authorize_and_log_tool(
        db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
        user=user, args={"query_len": len(message)}, request_id=request_id,
    )

    wants_list_kb = any(k in low for k in ("คู่มือทั้งหมด", "รายการคู่มือ", "เอกสารทั้งหมด", "list kb", "คลังความรู้"))
    if wants_list_kb:
        allowed_roles = allowed_role_codes_for(user.role.code)
        docs = db.execute(select(KBDocument).where(KBDocument.min_role_code.in_(allowed_roles)).order_by(KBDocument.id.asc()).limit(20)).scalars().all()
        visible = [d for d in docs if d.department_scope == "All" or d.department_scope.lower() == user.department.lower() or user.role.code == "project_owner"]
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"action": "list_docs", "count": len(visible)}, approval_required=False, status="completed",
        )
        if not visible:
            return AgentOutcome(reply_text="ไม่พบคู่มือในคลังความรู้ที่สิทธิ์ของคุณเข้าถึงได้ครับ", tools_used=[tool_name], data_source="not_found_internal", link_to="/knowledge-base")
        lines = [f"- {d.title} (หมวด: {d.category}, ACL: {d.min_role_code}+)" for d in visible]
        return AgentOutcome(
            reply_text=f"คู่มือและเอกสารในคลังความรู้ภายในระบบ ({len(visible)} รายการ):\n" + "\n".join(lines),
            tools_used=[tool_name],
            data_source="internal_kb",
            link_to="/knowledge-base",
        )

    kb_hits = search_kb_chunks_for_user(db, user=user, query=message, top_k=3)
    record_tool_outcome(
        db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
        args={"query_len": len(message), "hits": len(kb_hits)}, approval_required=False, status="completed",
    )
    if kb_hits:
        refs = "\n".join(f"- [{h.title} | {h.category}] {h.snippet}" for h in kb_hits)
        return AgentOutcome(
            reply_text=f"ข้อมูลจากคลังคู่มือภายในระบบเท่านั้น (พบ {len(kb_hits)} ส่วน):\n{refs}",
            tools_used=[tool_name],
            data_source="internal_kb",
            link_to="/knowledge-base",
        )

    return AgentOutcome(
        reply_text=(
            "ไม่พบข้อมูลที่ตรงกันในฐานข้อมูลหรือคลังคู่มือภายในระบบครับ "
            "(ระบบตั้งค่าให้ตอบจากข้อมูลภายในเท่านั้น และไม่ส่งคำถามข้อมูลองค์กรออกไปยัง API ภายนอก)\n"
            "• ลองถาม เช่น: 'สรุปภาพรวมระบบ', 'คำขอรออนุมัติ', 'รายการ Ticket', 'รายการทรัพย์สิน IT', 'เหตุการณ์ความปลอดภัย', 'รายการคู่มือทั้งหมด'\n"
            "• หรือหากต้องการถามความรู้ทั่วไปภายนอก ให้เปิดสวิตช์ 'อนุญาต API ภายนอก (คำถามทั่วไป)' ด้านบนครับ"
        ),
        tools_used=[tool_name],
        data_source="not_found_internal",
        link_to="/knowledge-base",
    )
