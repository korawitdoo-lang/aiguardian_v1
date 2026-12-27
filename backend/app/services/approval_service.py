"""Human-in-the-Loop Approval State Machine with SHA-256 payload binding & single-use nonce."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import (
    compute_payload_sha256,
    constant_time_equals,
    generate_secure_token,
    sha256_hex,
    utcnow,
)
from app.models.approval import RISK_LEVELS, ApprovalHistory, ApprovalRequest
from app.models.user import User
from app.services.audit_service import log_audit_event
from app.services.auth_service import verify_user_mfa_code


def _record_history(
    db: Session,
    req: ApprovalRequest,
    *,
    from_status: str | None,
    to_status: str,
    actor_id: int | None = None,
    actor_agent: str | None = None,
    note: str | None = None,
) -> None:
    db.add(
        ApprovalHistory(
            approval_request_id=req.id,
            actor_id=actor_id,
            actor_agent=actor_agent,
            from_status=from_status,
            to_status=to_status,
            note=note,
            payload_sha256_snapshot=req.payload_sha256,
            created_at=utcnow(),
        )
    )


def _assert_project_owner(actor: User | None, *, actor_agent: str | None, db: Session, req: ApprovalRequest, action: str) -> None:
    """Strictly enforces that ONLY a human project_owner — never an AI agent — can decide."""
    if actor_agent is not None or actor is None or actor.role is None or actor.role.code != "project_owner":
        log_audit_event(
            db,
            action=f"approval.{action}_forbidden",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="denied",
            actor_id=actor.id if actor else None,
            actor_role=actor.role.code if actor and actor.role else None,
            actor_agent=actor_agent,
            details={"reason": "only_human_project_owner_may_decide"},
        )
        raise ForbiddenError("Only the human Project Owner may approve, reject, or request revision")


def _expire_if_past_ttl(db: Session, req: ApprovalRequest) -> bool:
    if req.approval_status == "Pending" and utcnow() >= req.expires_at:
        old = req.approval_status
        req.approval_status = "Expired"
        _record_history(db, req, from_status=old, to_status="Expired", note="TTL expired automatically")
        log_audit_event(
            db,
            action="approval.expired",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="success",
            commit=False,
        )
        db.commit()
        return True
    return False


def create_approval_request(
    db: Session,
    *,
    requested_by: User,
    requested_agent: str,
    tool_name: str,
    action_description: str,
    payload: dict[str, Any],
    rationale: str,
    risk_level: str,
    impact_summary: str,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    ttl_hours: int | None = None,
    request_id: str | None = None,
) -> ApprovalRequest:
    if risk_level not in RISK_LEVELS:
        raise BadRequestError(f"Invalid risk_level: {risk_level}")

    settings = get_settings()
    canonical_json, digest = compute_payload_sha256(payload)
    now = utcnow()
    approval_uid = f"APR-{uuid.uuid4().hex[:12].upper()}"
    req_uid = request_id or f"REQ-{uuid.uuid4().hex[:16].upper()}"

    req = ApprovalRequest(
        approval_id=approval_uid,
        request_id=req_uid,
        requested_by_id=requested_by.id,
        requested_agent=requested_agent,
        tool_name=tool_name,
        action_description=action_description,
        canonical_payload_json=canonical_json,
        payload_sha256=digest,
        rationale=rationale,
        risk_level=risk_level,
        impact_summary=impact_summary,
        before_state_json=before_state,
        after_state_json=after_state,
        approval_status="Pending",
        expires_at=now + timedelta(hours=ttl_hours or settings.approval_default_ttl_hours),
        created_at=now,
        updated_at=now,
    )
    db.add(req)
    db.flush()
    _record_history(
        db,
        req,
        from_status=None,
        to_status="Pending",
        actor_id=requested_by.id,
        actor_agent=requested_agent,
        note="Approval request created",
    )
    log_audit_event(
        db,
        action="approval.created",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success",
        actor_id=requested_by.id,
        actor_role=requested_by.role.code,
        actor_agent=requested_agent,
        request_id=req_uid,
        details={"tool_name": tool_name, "risk_level": risk_level, "payload_sha256": digest},
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req


def get_approval_by_uid(db: Session, approval_id: str, *, for_update: bool = False) -> ApprovalRequest:
    stmt = select(ApprovalRequest).where(ApprovalRequest.approval_id == approval_id)
    if for_update:
        stmt = stmt.with_for_update()
    req = db.execute(stmt).scalar_one_or_none()
    if req is None:
        raise NotFoundError("Approval request not found")
    return req


def approve_request(
    db: Session,
    *,
    approval_id: str,
    actor: User | None,
    actor_agent: str | None = None,
    expected_payload_sha256: str,
    mfa_code: str | None = None,
    note: str | None = None,
    request_id: str | None = None,
) -> tuple[ApprovalRequest, str]:
    """Transitions Pending -> Approved and issues a single-use execution nonce."""
    req = get_approval_by_uid(db, approval_id, for_update=True)
    _assert_project_owner(actor, actor_agent=actor_agent, db=db, req=req, action="approve")

    if _expire_if_past_ttl(db, req):
        raise ConflictError("Approval request has expired and cannot be approved")
    if req.approval_status != "Pending":
        raise ConflictError(f"Cannot approve request in status '{req.approval_status}'")

    if not constant_time_equals(expected_payload_sha256, req.payload_sha256):
        log_audit_event(
            db,
            action="approval.hash_mismatch_on_approve",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="denied",
            actor_id=actor.id,  # type: ignore[union-attr]
            actor_role=actor.role.code,  # type: ignore[union-attr]
            request_id=request_id,
        )
        raise ConflictError("Payload hash mismatch; reload details before approving")

    settings = get_settings()
    if (
        settings.approval_require_mfa_for_high_risk
        and req.risk_level in ("High", "Critical")
        and actor.mfa_enabled  # type: ignore[union-attr]
    ):
        if not verify_user_mfa_code(actor, mfa_code):  # type: ignore[arg-type]
            log_audit_event(
                db,
                action="approval.mfa_failed",
                resource_type="approval_request",
                resource_id=req.approval_id,
                outcome="denied",
                actor_id=actor.id,  # type: ignore[union-attr]
                actor_role=actor.role.code,  # type: ignore[union-attr]
                request_id=request_id,
            )
            raise ForbiddenError("Valid MFA code is required to approve High/Critical actions")

    raw_nonce = generate_secure_token(32)
    req.approval_status = "Approved"
    req.approved_by_id = actor.id  # type: ignore[union-attr]
    req.approval_date = utcnow()
    req.approval_nonce_hash = sha256_hex(raw_nonce)
    req.nonce_consumed = False

    _record_history(
        db, req, from_status="Pending", to_status="Approved", actor_id=actor.id, note=note  # type: ignore[union-attr]
    )
    log_audit_event(
        db,
        action="approval.approved",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success",
        actor_id=actor.id,  # type: ignore[union-attr]
        actor_role=actor.role.code,  # type: ignore[union-attr]
        request_id=request_id,
        details={"payload_sha256": req.payload_sha256, "risk_level": req.risk_level},
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req, raw_nonce


def reject_request(
    db: Session,
    *,
    approval_id: str,
    actor: User | None,
    rejection_reason: str,
    actor_agent: str | None = None,
    request_id: str | None = None,
) -> ApprovalRequest:
    req = get_approval_by_uid(db, approval_id, for_update=True)
    _assert_project_owner(actor, actor_agent=actor_agent, db=db, req=req, action="reject")

    if not rejection_reason or not rejection_reason.strip():
        raise BadRequestError("rejection_reason is required")
    if _expire_if_past_ttl(db, req):
        raise ConflictError("Approval request has already expired")
    if req.approval_status != "Pending":
        raise ConflictError(f"Cannot reject request in status '{req.approval_status}'")

    req.approval_status = "Rejected"
    req.approved_by_id = actor.id  # type: ignore[union-attr]
    req.approval_date = utcnow()
    req.rejection_reason = rejection_reason.strip()
    _record_history(
        db, req, from_status="Pending", to_status="Rejected", actor_id=actor.id, note=req.rejection_reason  # type: ignore[union-attr]
    )
    log_audit_event(
        db,
        action="approval.rejected",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success",
        actor_id=actor.id,  # type: ignore[union-attr]
        actor_role=actor.role.code,  # type: ignore[union-attr]
        request_id=request_id,
        details={"reason": req.rejection_reason},
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req


def request_revision(
    db: Session,
    *,
    approval_id: str,
    actor: User | None,
    note: str,
    actor_agent: str | None = None,
    request_id: str | None = None,
) -> ApprovalRequest:
    req = get_approval_by_uid(db, approval_id, for_update=True)
    _assert_project_owner(actor, actor_agent=actor_agent, db=db, req=req, action="revise")

    if not note or not note.strip():
        raise BadRequestError("Revision note is required")
    if _expire_if_past_ttl(db, req):
        raise ConflictError("Approval request has already expired")
    if req.approval_status != "Pending":
        raise ConflictError(f"Cannot request revision in status '{req.approval_status}'")

    req.approval_status = "Revision Required"
    _record_history(
        db, req, from_status="Pending", to_status="Revision Required", actor_id=actor.id, note=note.strip()  # type: ignore[union-attr]
    )
    log_audit_event(
        db,
        action="approval.revision_required",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success",
        actor_id=actor.id,  # type: ignore[union-attr]
        actor_role=actor.role.code,  # type: ignore[union-attr]
        request_id=request_id,
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req


def resubmit_revision(
    db: Session,
    *,
    approval_id: str,
    actor: User,
    new_payload: dict[str, Any],
    action_description: str | None = None,
    rationale: str | None = None,
    impact_summary: str | None = None,
) -> ApprovalRequest:
    """Moves Revision Required -> Pending with a freshly hashed payload and new TTL."""
    req = get_approval_by_uid(db, approval_id, for_update=True)
    if req.requested_by_id != actor.id and (actor.role is None or actor.role.code != "project_owner"):
        raise ForbiddenError("Only the original requester or Project Owner may resubmit a revision")
    if req.approval_status != "Revision Required":
        raise ConflictError(f"Cannot resubmit request in status '{req.approval_status}'")

    settings = get_settings()
    canonical_json, new_digest = compute_payload_sha256(new_payload)
    req.canonical_payload_json = canonical_json
    req.payload_sha256 = new_digest
    req.approval_nonce_hash = None
    req.nonce_consumed = False
    if action_description:
        req.action_description = action_description
    if rationale:
        req.rationale = rationale
    if impact_summary:
        req.impact_summary = impact_summary
    req.approval_status = "Pending"
    req.expires_at = utcnow() + timedelta(hours=settings.approval_default_ttl_hours)

    _record_history(
        db, req, from_status="Revision Required", to_status="Pending", actor_id=actor.id, note="Resubmitted with updated payload"
    )
    log_audit_event(
        db,
        action="approval.resubmitted",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        details={"new_payload_sha256": new_digest},
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req


def claim_for_execution(
    db: Session,
    *,
    approval_id: str,
    execution_payload: dict[str, Any],
    execution_nonce: str,
) -> ApprovalRequest:
    """Atomically verifies Approved status, TTL, exact SHA-256 payload binding, and single-use nonce."""
    req = get_approval_by_uid(db, approval_id, for_update=True)

    if req.approval_status != "Approved":
        log_audit_event(
            db,
            action="approval.execute_blocked",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="denied",
            details={"reason": f"invalid_status:{req.approval_status}"},
        )
        raise ForbiddenError(f"Execution denied: approval status is '{req.approval_status}'")

    if utcnow() >= req.expires_at:
        req.approval_status = "Expired"
        _record_history(db, req, from_status="Approved", to_status="Expired", note="Expired before execution")
        db.commit()
        raise ForbiddenError("Execution denied: approval has expired")

    _, candidate_digest = compute_payload_sha256(execution_payload)
    if not constant_time_equals(candidate_digest, req.payload_sha256):
        log_audit_event(
            db,
            action="approval.payload_tampered",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="denied",
            details={"expected_sha256": req.payload_sha256, "candidate_sha256": candidate_digest},
        )
        raise ForbiddenError("Execution denied: payload changed after approval; re-approval required")

    if req.nonce_consumed or not req.approval_nonce_hash:
        raise ForbiddenError("Execution denied: approval nonce already consumed")

    if not constant_time_equals(sha256_hex(execution_nonce), req.approval_nonce_hash):
        log_audit_event(
            db,
            action="approval.nonce_invalid",
            resource_type="approval_request",
            resource_id=req.approval_id,
            outcome="denied",
        )
        raise ForbiddenError("Execution denied: invalid approval nonce")

    req.nonce_consumed = True
    req.approval_status = "Executing"
    _record_history(db, req, from_status="Approved", to_status="Executing", note="Verified hash & consumed single-use nonce")
    db.commit()
    db.refresh(req)
    return req


def finalize_execution(
    db: Session,
    *,
    approval_id: str,
    succeeded: bool,
    result: dict[str, Any],
) -> ApprovalRequest:
    req = get_approval_by_uid(db, approval_id, for_update=True)
    if req.approval_status != "Executing":
        raise ConflictError(f"Cannot finalize request in status '{req.approval_status}'")

    target_status = "Completed" if succeeded else "Failed"
    req.approval_status = target_status
    req.execution_result_json = result
    _record_history(db, req, from_status="Executing", to_status=target_status, note="Execution finalized")
    log_audit_event(
        db,
        action=f"approval.{target_status.lower()}",
        resource_type="approval_request",
        resource_id=req.approval_id,
        outcome="success" if succeeded else "failed",
        details={"result": result},
        commit=False,
    )
    db.commit()
    db.refresh(req)
    return req
