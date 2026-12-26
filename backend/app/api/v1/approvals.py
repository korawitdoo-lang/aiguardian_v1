"""Human Approval Center API endpoints (Backend-only Project Owner verification)."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.approval import ApprovalRequest
from app.models.user import User
from app.schemas.security import (
    ApprovalApproveRequest,
    ApprovalCreateRequest,
    ApprovalDecisionResponse,
    ApprovalRejectRequest,
    ApprovalResponse,
    ApprovalResubmitRequest,
    ApprovalRevisionRequest,
)
from app.services.approval_service import (
    approve_request,
    create_approval_request,
    get_approval_by_uid,
    reject_request,
    request_revision,
    resubmit_revision,
)
from app.services.rbac_service import require_permission, require_roles

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(
    status: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_permission("approval:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalRequest]:
    stmt = (
        select(ApprovalRequest)
        .options(joinedload(ApprovalRequest.history))
        .order_by(ApprovalRequest.created_at.desc())
        .limit(limit)
    )
    if status:
        stmt = stmt.where(ApprovalRequest.approval_status == status)
    if risk_level:
        stmt = stmt.where(ApprovalRequest.risk_level == risk_level)
    return list(db.execute(stmt).unique().scalars().all())


@router.get("/{approval_id}", response_model=ApprovalResponse)
def get_approval(
    approval_id: str,
    _: User = Depends(require_permission("approval:read")),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return get_approval_by_uid(db, approval_id)


@router.post("", response_model=ApprovalResponse, status_code=201)
def create_approval(
    payload: ApprovalCreateRequest,
    request: Request,
    user: User = Depends(require_permission("approval:create")),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return create_approval_request(
        db,
        requested_by=user,
        requested_agent=payload.requested_agent,
        tool_name=payload.tool_name,
        action_description=payload.action_description,
        payload=payload.payload,
        rationale=payload.rationale,
        risk_level=payload.risk_level,
        impact_summary=payload.impact_summary,
        before_state=payload.before_state,
        after_state=payload.after_state,
        ttl_hours=payload.ttl_hours,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{approval_id}/approve", response_model=ApprovalDecisionResponse)
def approve(
    approval_id: str,
    payload: ApprovalApproveRequest,
    request: Request,
    user: User = Depends(require_roles("project_owner")),
    db: Session = Depends(get_db),
) -> ApprovalDecisionResponse:
    req, raw_nonce = approve_request(
        db,
        approval_id=approval_id,
        actor=user,
        expected_payload_sha256=payload.expected_payload_sha256,
        mfa_code=payload.mfa_code,
        note=payload.note,
        request_id=getattr(request.state, "request_id", None),
    )
    return ApprovalDecisionResponse(approval=req, execution_nonce=raw_nonce)


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
def reject(
    approval_id: str,
    payload: ApprovalRejectRequest,
    request: Request,
    user: User = Depends(require_roles("project_owner")),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return reject_request(
        db,
        approval_id=approval_id,
        actor=user,
        rejection_reason=payload.rejection_reason,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{approval_id}/revise", response_model=ApprovalResponse)
def revise(
    approval_id: str,
    payload: ApprovalRevisionRequest,
    request: Request,
    user: User = Depends(require_roles("project_owner")),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return request_revision(
        db,
        approval_id=approval_id,
        actor=user,
        note=payload.note,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{approval_id}/resubmit", response_model=ApprovalResponse)
def resubmit(
    approval_id: str,
    payload: ApprovalResubmitRequest,
    user: User = Depends(require_permission("approval:create")),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return resubmit_revision(
        db,
        approval_id=approval_id,
        actor=user,
        new_payload=payload.new_payload,
        action_description=payload.action_description,
        rationale=payload.rationale,
        impact_summary=payload.impact_summary,
    )
