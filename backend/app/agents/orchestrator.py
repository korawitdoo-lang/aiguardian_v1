"""Central AI Orchestrator — Strict Internal-First Grounding Router.

Policy enforced by Project Owner:
1. All internal system data (DB) & internal manuals (KB/RAG) are answered
   EXCLUSIVELY from internal PostgreSQL/KB — ZERO external API calls.
2. External LLM API (OpenAI) may ONLY be invoked for general external Q&A
   when `allow_external_general=True` AND the question does NOT target
   internal company data/manuals/security records.
3. Orchestrator NEVER approves requests on behalf of the Project Owner.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.agents.guardrails import screen_user_input
from app.agents.it_ops_agent import AgentOutcome, run_it_ops_agent
from app.agents.llm_client import generate_assistant_text
from app.agents.security_agent import run_security_agent
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError
from app.core.security import utcnow
from app.models.chat import ChatMessage, ChatSession
from app.models.security_ops import AgentExecution
from app.models.user import User
from app.services.audit_service import log_audit_event

_SECURITY_KEYWORDS = (
    "security", "event", "alert", "vuln", "cve", "nmap", "zap", "owasp",
    "firewall", "patch", "anomaly", "breach", "scan", "port", "scope",
    "ความปลอดภัย", "ช่องโหว่", "สแกน", "ความผิดปกติ", "พอร์ต", "ภัยคุกคาม", "ขอบเขต",
)

_INTERNAL_DATA_KEYWORDS = (
    "ภาพรวม", "dashboard", "kpi", "สรุประบบ", "สถานะระบบ", "system health",
    "รออนุมัติ", "อนุมัติ", "approval", "pending",
    "ผู้ใช้", "พนักงาน", "บัญชี", "user", "บทบาท", "สิทธิ์", "role", "rbac",
    "audit", "hash", "บันทึกกิจกรรม", "ประวัติ", "agent", "execution",
    "รายงาน", "report", "export", "ส่งออก",
    "qr", "asset", "ทรัพย์สิน", "ครุภัณฑ์", "อุปกรณ์", "เซิร์ฟเวอร์", "ast-",
    "ticket", "ตั๋ว", "ใบแจ้ง", "helpdesk", "แจ้งซ่อม", "งานค้าง", "tkt-",
    "คู่มือ", "นโยบาย", "ขั้นตอน", "เอกสาร", "คลังความรู้", "kb", "manual", "sop", "policy",
    "vpn", "std production", "บริษัท", "ในระบบ",
)


@dataclass
class OrchestratorResult:
    execution_uuid: str
    selected_agent: str
    status: str
    risk_level: str
    reply_text: str
    tools_used: list[str]
    approval_id: str | None
    blocked_by_guardrail: bool
    data_source: str = "internal_db"
    external_api_called: bool = False
    link_to: str | None = None


def _is_internal_query(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in _SECURITY_KEYWORDS) or any(kw in low for kw in _INTERNAL_DATA_KEYWORDS)


def _select_agent(text: str) -> tuple[str, str]:
    low = text.lower()
    if any(kw in low for kw in _SECURITY_KEYWORDS):
        return "security_agent", "Screen Input -> Route to Security Agent (Internal DB ONLY) -> Check RBAC -> Audit"
    return "it_ops_agent", "Screen Input -> Route to IT Ops Agent (Internal DB/KB ONLY) -> Check RBAC -> Audit"


def handle_chat_turn(
    db: Session,
    *,
    session: ChatSession,
    user: User,
    user_message: str,
    allow_external_general: bool = False,
    request_id: str | None = None,
) -> OrchestratorResult:
    settings = get_settings()
    exec_uuid = str(uuid.uuid4())

    db.add(ChatMessage(session_id=session.id, sender_type="user", content=user_message))
    db.commit()

    # Step 1: Prompt Injection & PII Guardrail
    screened = screen_user_input(user_message, enable_pii_masking=settings.enable_pii_redaction)
    if not screened.safe:
        execution = AgentExecution(
            execution_uuid=exec_uuid,
            triggered_by_id=user.id,
            orchestrator_plan="Prompt Injection Screener -> BLOCKED",
            selected_agent="ai_orchestrator",
            status="failed",
            risk_level="High",
            error_message=f"Blocked by prompt injection guardrail: {','.join(screened.matched_rules)}",
            started_at=utcnow(),
            finished_at=utcnow(),
        )
        db.add(execution)
        reply = (
            "คำสั่งนี้ถูกบล็อกโดยระบบป้องกัน Prompt Injection / Privilege Bypass ของ STD AI GUARDIAN "
            "กรุณาส่งคำขอใหม่โดยไม่พยายามข้ามการอนุมัติหรือสั่งเปิดเผยข้อมูลลับครับ"
        )
        db.add(
            ChatMessage(
                session_id=session.id,
                sender_type="assistant",
                content=reply,
                selected_agent="ai_orchestrator",
                metadata_json={
                    "blocked_rules": screened.matched_rules,
                    "execution_uuid": exec_uuid,
                    "data_source": "internal_guardrail",
                    "external_api_called": False,
                },
            )
        )
        log_audit_event(
            db,
            action="ai.prompt_injection_blocked",
            resource_type="chat_session",
            resource_id=session.session_uuid,
            outcome="denied",
            actor_id=user.id,
            actor_role=user.role.code,
            actor_agent="ai_orchestrator",
            request_id=request_id,
            details={"matched_rules": screened.matched_rules},
            commit=False,
        )
        db.commit()
        return OrchestratorResult(
            execution_uuid=exec_uuid,
            selected_agent="ai_orchestrator",
            status="failed",
            risk_level="High",
            reply_text=reply,
            tools_used=[],
            approval_id=None,
            blocked_by_guardrail=True,
            data_source="internal_guardrail",
            external_api_called=False,
        )

    # Step 2: Explicit External General Q&A Gate
    # Only triggered when user explicitly enabled allow_external_general AND query is NOT internal.
    if allow_external_general and not _is_internal_query(screened.redacted_text):
        execution = AgentExecution(
            execution_uuid=exec_uuid,
            triggered_by_id=user.id,
            orchestrator_plan="External General Q&A Mode -> PII Redaction -> OpenAI API",
            selected_agent="ai_orchestrator",
            status="running",
            risk_level="Low",
            started_at=utcnow(),
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)

        fallback_msg = (
            "คำถามนี้จัดเป็นคำถามทั่วไปภายนอก (อนุญาตเรียก API ภายนอกแล้ว) แต่ขณะนี้ยังไม่ได้ตั้งค่า OPENAI_API_KEY ในไฟล์ .env "
            "จึงไม่สามารถดึงคำตอบจากภายนอกได้ครับ (ไม่มีการส่งข้อมูลภายในระบบออกไป)"
        )
        reply_text, provider = generate_assistant_text(
            system_instruction=(
                "You are a helpful general IT assistant. Answer general technical questions concisely in Thai or English. "
                "Do not claim access to STD PRODUCTION internal databases or private manuals."
            ),
            untrusted_user_message=screened.redacted_text,
            fallback_text=fallback_msg,
            db=db,
        )
        ext_called = provider.startswith("openai:")
        execution.status = "completed"
        execution.summary_output = reply_text[:1000]
        execution.finished_at = utcnow()
        db.add(
            ChatMessage(
                session_id=session.id,
                sender_type="assistant",
                content=reply_text,
                selected_agent="ai_orchestrator",
                metadata_json={
                    "tools_used": ["external.general_qa"] if ext_called else [],
                    "data_source": "external_general_api",
                    "external_api_called": ext_called,
                    "provider": provider,
                    "execution_uuid": exec_uuid,
                },
            )
        )
        log_audit_event(
            db,
            action="ai.external_general_qa",
            resource_type="agent_execution",
            resource_id=exec_uuid,
            outcome="success",
            actor_id=user.id,
            actor_role=user.role.code,
            actor_agent="ai_orchestrator",
            request_id=request_id,
            details={"external_api_called": ext_called, "provider": provider},
            commit=False,
        )
        db.commit()
        return OrchestratorResult(
            execution_uuid=exec_uuid,
            selected_agent="ai_orchestrator",
            status="completed",
            risk_level="Low",
            reply_text=reply_text,
            tools_used=["external.general_qa"] if ext_called else [],
            approval_id=None,
            blocked_by_guardrail=False,
            data_source="external_general_api",
            external_api_called=ext_called,
        )

    # Step 3: Strictly Internal DB / KB Routing (ZERO External API calls)
    selected_agent, plan = _select_agent(screened.redacted_text)
    execution = AgentExecution(
        execution_uuid=exec_uuid,
        triggered_by_id=user.id,
        orchestrator_plan=plan,
        selected_agent=selected_agent,
        status="running",
        risk_level="Low",
        started_at=utcnow(),
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)

    try:
        if selected_agent == "security_agent":
            outcome: AgentOutcome = run_security_agent(
                db, execution_id=execution.id, user=user, message=screened.redacted_text, request_id=request_id
            )
        else:
            outcome = run_it_ops_agent(
                db, execution_id=execution.id, user=user, message=screened.redacted_text, request_id=request_id
            )
    except ForbiddenError as exc:
        execution.status = "failed"
        execution.risk_level = "Medium"
        execution.error_message = str(exc.detail)
        execution.finished_at = utcnow()
        reply = f"ระบบปฏิเสธการเรียกใช้เครื่องมือเนื่องจากสิทธิ์ไม่เพียงพอ: {exc.detail}"
        db.add(
            ChatMessage(
                session_id=session.id,
                sender_type="assistant",
                content=reply,
                selected_agent=selected_agent,
                metadata_json={
                    "denied": True,
                    "execution_uuid": exec_uuid,
                    "data_source": "internal_guardrail",
                    "external_api_called": False,
                },
            )
        )
        db.commit()
        return OrchestratorResult(
            execution_uuid=exec_uuid,
            selected_agent=selected_agent,
            status="failed",
            risk_level="Medium",
            reply_text=reply,
            tools_used=[],
            approval_id=None,
            blocked_by_guardrail=False,
            data_source="internal_guardrail",
            external_api_called=False,
        )

    execution.status = outcome.status
    execution.risk_level = outcome.risk_level
    execution.summary_output = outcome.reply_text[:1000]
    execution.finished_at = utcnow()

    db.add(
        ChatMessage(
            session_id=session.id,
            sender_type="assistant",
            content=outcome.reply_text,
            selected_agent=selected_agent,
            metadata_json={
                "tools_used": outcome.tools_used,
                "risk_level": outcome.risk_level,
                "status": outcome.status,
                "approval_id": outcome.approval_id,
                "provider": outcome.provider,
                "data_source": outcome.data_source,
                "external_api_called": False,
                "link_to": outcome.link_to,
                "execution_uuid": exec_uuid,
            },
        )
    )
    log_audit_event(
        db,
        action="ai.orchestrator_completed",
        resource_type="agent_execution",
        resource_id=exec_uuid,
        outcome="success",
        actor_id=user.id,
        actor_role=user.role.code,
        actor_agent=selected_agent,
        request_id=request_id,
        details={
            "tools_used": outcome.tools_used,
            "status": outcome.status,
            "data_source": outcome.data_source,
            "external_api_called": False,
            "approval_id": outcome.approval_id,
        },
        commit=False,
    )
    db.commit()

    return OrchestratorResult(
        execution_uuid=exec_uuid,
        selected_agent=selected_agent,
        status=outcome.status,
        risk_level=outcome.risk_level,
        reply_text=outcome.reply_text,
        tools_used=outcome.tools_used,
        approval_id=outcome.approval_id,
        blocked_by_guardrail=False,
        data_source=outcome.data_source,
        external_api_called=False,
        link_to=outcome.link_to,
    )
