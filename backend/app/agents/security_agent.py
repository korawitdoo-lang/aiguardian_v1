"""Security Agent — Strictly grounded in internal DB events & approved scopes ONLY.

NEVER calls external LLM APIs for internal security events, scopes, or scan requests.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.it_ops_agent import AgentOutcome
from app.agents.tool_registry import authorize_and_log_tool, record_tool_outcome
from app.core.exceptions import BadRequestError, ForbiddenError
from app.models.security_ops import AuthorizedScanScope, SecurityEvent
from app.models.user import User
from app.services.approval_service import create_approval_request
from app.workers.scanner_adapter import assert_target_within_scope, validate_scan_target

AGENT_NAME = "security_agent"
_TARGET_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?\b")


def run_security_agent(
    db: Session,
    *,
    execution_id: int,
    user: User,
    message: str,
    request_id: str | None = None,
) -> AgentOutcome:
    low = message.lower()

    # 1) Authorized Scan Scopes query (read-only)
    if any(k in low for k in ("scope", "ขอบเขต", "allowlist")) and not any(k in low for k in ("สแกน nmap", "run nmap", "run zap", "ช่วยสแกน")):
        tool_name = "security.list_scopes"
        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"scope": "list"}, request_id=request_id,
        )
        scopes = db.execute(select(AuthorizedScanScope).order_by(AuthorizedScanScope.id.desc()).limit(10)).scalars().all()
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"count": len(scopes)}, approval_required=False, status="completed",
        )
        if not scopes:
            return AgentOutcome(
                reply_text="ยังไม่มี Authorized Scan Scope ที่ลงทะเบียนไว้ในฐานข้อมูลระบบครับ (Project Owner ต้องกำหนด Scope ก่อนเริ่มสแกนจริง)",
                tools_used=[tool_name],
                data_source="internal_db",
                link_to="/security",
            )
        lines = [
            f"- #{s.id} {s.scope_name} [{s.scanner_type}] targets={s.target_cidr_or_domain} active={s.is_active}"
            for s in scopes
        ]
        return AgentOutcome(
            reply_text=f"รายการ Authorized Scan Scopes จากฐานข้อมูล ({len(scopes)} รายการ):\n" + "\n".join(lines),
            tools_used=[tool_name],
            data_source="internal_db",
            link_to="/security",
        )

    # 2) Active Scan Proposal (Nmap / OWASP ZAP) — NEVER auto-executes; ALWAYS routes to HITL
    if any(k in low for k in ("nmap", "owasp", "zap", "สแกน", "scan port", "vulnerability scan")):
        is_zap = "zap" in low or "owasp" in low
        scanner_type = "owasp_zap" if is_zap else "nmap"
        tool_name = "security.run_zap_scan" if is_zap else "security.run_nmap_scan"
        target_match = _TARGET_RE.search(message)
        raw_target = target_match.group(0) if target_match else "unspecified-scope-required"

        authorize_and_log_tool(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            user=user, args={"target": raw_target, "scanner": scanner_type}, request_id=request_id,
        )

        # Match an active AuthorizedScanScope so the approval payload aligns 1:1 with /security/scans/execute
        matched_scope: AuthorizedScanScope | None = None
        safe_target = raw_target
        if target_match:
            try:
                safe_target = validate_scan_target(raw_target)
                scopes = db.execute(
                    select(AuthorizedScanScope)
                    .where(
                        AuthorizedScanScope.scanner_type == scanner_type,
                        AuthorizedScanScope.is_active.is_(True),
                    )
                    .order_by(AuthorizedScanScope.id.desc())
                ).scalars().all()
                for sc in scopes:
                    try:
                        assert_target_within_scope(safe_target, sc)
                        matched_scope = sc
                        break
                    except (BadRequestError, ForbiddenError):
                        continue
            except (BadRequestError, ForbiddenError):
                safe_target = raw_target

        # Canonical payload matches POST /api/v1/security/scans/execute when a valid scope is found
        canonical_payload = (
            {
                "scan_scope_id": matched_scope.id,
                "scanner_type": scanner_type,
                "target": safe_target,
            }
            if matched_scope is not None
            else {
                "scan_scope_id": None,
                "scanner_type": scanner_type,
                "target": safe_target,
                "mode": "requires_scope_verification",
            }
        )

        approval = create_approval_request(
            db,
            requested_by=user,
            requested_agent=AGENT_NAME,
            tool_name=tool_name,
            action_description=f"ขออนุมัติสแกนความปลอดภัย ({'OWASP ZAP' if is_zap else 'Nmap'}) เป้าหมาย: {safe_target}",
            payload=canonical_payload,
            rationale="Security Agent ไม่สามารถเริ่มสแกนระบบจริงโดยไม่มีการกำหนด Scope และการอนุมัติจาก Project Owner",
            risk_level="Critical",
            impact_summary="อาจสร้างทราฟฟิกตรวจสอบไปยังเป้าหมาย ต้องตรวจสอบ Authorized Scan Scope ก่อน Execute",
            request_id=request_id,
        )
        record_tool_outcome(
            db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
            args={"target": safe_target, "scan_scope_id": matched_scope.id if matched_scope else None, "approval_id": approval.approval_id},
            approval_required=True, status="waiting_approval", approval_request_id=approval.id,
        )
        scope_line = (
            f"- Scope ที่ตรงกัน: #{matched_scope.id} {matched_scope.scope_name}\n"
            if matched_scope
            else "- Scope: ยังไม่พบ Authorized Scan Scope ที่ครอบคลุมเป้าหมายนี้ (กรุณาสร้าง Scope ก่อน Execute)\n"
        )
        return AgentOutcome(
            reply_text=(
                f"Security Agent จัดระดับคำขอนี้เป็น Critical และยังไม่เริ่มสแกนระบบจริง\n"
                f"- สร้างคำขออนุมัติแล้ว: {approval.approval_id} (สถานะ: Pending)\n"
                f"- เครื่องมือที่ขอใช้: {tool_name}\n"
                f"- เป้าหมาย: {safe_target}\n"
                f"{scope_line}"
                f"กรุณาให้ Project Owner ตรวจสอบ Scope และอนุมัติที่หน้า Human Approval Center ก่อนดำเนินการครับ"
            ),
            tools_used=[tool_name],
            risk_level="Critical",
            status="waiting_approval",
            approval_id=approval.approval_id,
            data_source="internal_db",
            link_to="/approvals",
        )

    # 3) Security Event Analysis & Risk Summary (Strictly DB-grounded)
    tool_name = "security.analyze_event"
    authorize_and_log_tool(
        db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
        user=user, args={"action": "analyze_events"}, request_id=request_id,
    )
    events = db.execute(select(SecurityEvent).order_by(SecurityEvent.detection_date.desc()).limit(10)).scalars().all()
    record_tool_outcome(
        db, execution_id=execution_id, agent_name=AGENT_NAME, tool_name=tool_name,
        args={"events_checked": len(events)}, approval_required=False, status="completed",
    )

    if events:
        lines = [
            f"- {e.event_id} [{e.risk_level}] {e.event_type} → {e.target} (status: {e.security_status})"
            for e in events
        ]
        highest = "Critical" if any(e.risk_level == "Critical" for e in events) else "High"
        return AgentOutcome(
            reply_text=(
                f"Security Agent สรุปเหตุการณ์ความปลอดภัยจากฐานข้อมูล ({len(events)} รายการ):\n"
                + "\n".join(lines)
                + "\nคำแนะนำ: ตรวจสอบรายการระดับ Critical/High และเสนอขออนุมัติที่ Human Approval Center หากต้องการสแกนยืนยัน"
            ),
            tools_used=[tool_name],
            risk_level=highest,
            data_source="internal_db",
            link_to="/security",
        )

    return AgentOutcome(
        reply_text="ไม่พบ Security Events ในฐานข้อมูลระบบขณะนี้ครับ",
        tools_used=[tool_name],
        risk_level="Low",
        data_source="not_found_internal",
        link_to="/security",
    )
