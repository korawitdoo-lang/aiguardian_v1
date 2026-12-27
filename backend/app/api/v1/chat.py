"""AI Chatbot, Orchestrator runs, and Agent Execution History API endpoints."""

from collections import defaultdict
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.orchestrator import handle_chat_turn
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.chat import ChatMessage, ChatSession, ToolInvocation
from app.models.security_ops import AgentExecution
from app.models.user import User
from app.schemas.security import StrictSchema
from app.services.rbac_service import require_permission

router = APIRouter(tags=["ai"])


class ChatSessionCreateRequest(StrictSchema):
    title: str = Field(default="New Conversation", min_length=1, max_length=160)
    language: str = Field(default="th", pattern=r"^(th|en)$")


class ChatMessageCreateRequest(StrictSchema):
    content: str = Field(min_length=1, max_length=4000)
    allow_external_general: bool = False


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    session_uuid: str
    title: str
    language: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sender_type: str
    content: str
    selected_agent: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime


class ChatTurnResponse(BaseModel):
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


class AgentExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    execution_uuid: str
    triggered_by_id: int | None
    orchestrator_plan: str
    selected_agent: str
    status: str
    risk_level: str
    summary_output: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None
    tools: list[str] = []


@router.post("/chat/sessions", response_model=ChatSessionResponse, status_code=201)
def create_chat_session(
    payload: ChatSessionCreateRequest,
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = ChatSession(
        session_uuid=str(uuid.uuid4()),
        user_id=user.id,
        title=payload.title.strip(),
        language=payload.language,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/chat/sessions", response_model=list[ChatSessionResponse])
def list_chat_sessions(
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    stmt = (
        select(ChatSession)
        .where(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
        .limit(50)
    )
    return list(db.execute(stmt).scalars().all())


@router.get("/chat/sessions/{session_uuid}/messages", response_model=list[ChatMessageResponse])
def list_messages(
    session_uuid: str,
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
) -> list[ChatMessage]:
    session = db.execute(
        select(ChatSession).where(ChatSession.session_uuid == session_uuid)
    ).scalar_one_or_none()
    if session is None:
        raise NotFoundError("Chat session not found")
    if session.user_id != user.id:
        raise ForbiddenError("You do not have access to this chat session")
    return list(
        db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.asc())
        ).scalars().all()
    )


@router.post("/chat/sessions/{session_uuid}/messages", response_model=ChatTurnResponse)
def send_message(
    session_uuid: str,
    payload: ChatMessageCreateRequest,
    request: Request,
    user: User = Depends(require_permission("chat:use")),
    db: Session = Depends(get_db),
) -> ChatTurnResponse:
    session = db.execute(
        select(ChatSession).where(ChatSession.session_uuid == session_uuid)
    ).scalar_one_or_none()
    if session is None:
        raise NotFoundError("Chat session not found")
    if session.user_id != user.id:
        raise ForbiddenError("You do not have access to this chat session")

    result = handle_chat_turn(
        db,
        session=session,
        user=user,
        user_message=payload.content,
        allow_external_general=payload.allow_external_general,
        request_id=getattr(request.state, "request_id", None),
    )
    return ChatTurnResponse(
        execution_uuid=result.execution_uuid,
        selected_agent=result.selected_agent,
        status=result.status,
        risk_level=result.risk_level,
        reply_text=result.reply_text,
        tools_used=result.tools_used,
        approval_id=result.approval_id,
        blocked_by_guardrail=result.blocked_by_guardrail,
        data_source=result.data_source,
        external_api_called=result.external_api_called,
        link_to=result.link_to,
    )


@router.get("/agents/history", response_model=list[AgentExecutionResponse])
def list_agent_history(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_permission("orchestrator:read")),
    db: Session = Depends(get_db),
) -> list[AgentExecutionResponse]:
    execs = db.execute(
        select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(limit)
    ).scalars().all()
    if not execs:
        return []

    # Batch-load all tool invocations in 1 query instead of N+1
    exec_ids = [ex.id for ex in execs]
    tools_by_exec: dict[int, list[str]] = defaultdict(list)
    for exec_id, tool_name in db.execute(
        select(ToolInvocation.execution_id, ToolInvocation.tool_name).where(
            ToolInvocation.execution_id.in_(exec_ids)
        )
    ).all():
        tools_by_exec[exec_id].append(tool_name)

    return [
        AgentExecutionResponse(
            id=ex.id,
            execution_uuid=ex.execution_uuid,
            triggered_by_id=ex.triggered_by_id,
            orchestrator_plan=ex.orchestrator_plan,
            selected_agent=ex.selected_agent,
            status=ex.status,
            risk_level=ex.risk_level,
            summary_output=ex.summary_output,
            error_message=ex.error_message,
            started_at=ex.started_at,
            finished_at=ex.finished_at,
            tools=tools_by_exec.get(ex.id, []),
        )
        for ex in execs
    ]
