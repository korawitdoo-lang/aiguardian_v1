"""Read-only Audit Log & hash-chain integrity endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas.security import AuditChainVerifyResponse, AuditLogResponse
from app.services.audit_service import verify_audit_chain
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/admin/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogResponse])
def list_audit_logs(
    action: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if outcome:
        stmt = stmt.where(AuditLog.outcome == outcome)
    return list(db.execute(stmt).scalars().all())


@router.get("/verify-chain", response_model=AuditChainVerifyResponse)
def verify_chain(
    _: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> AuditChainVerifyResponse:
    result = verify_audit_chain(db)
    return AuditChainVerifyResponse(**result)
