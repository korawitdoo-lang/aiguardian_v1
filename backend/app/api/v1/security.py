"""Security Center, Authorized Scan Scopes, and Approval-Gated Scan Execution API."""

import uuid
from datetime import datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models.security_ops import AuthorizedScanScope, SecurityEvent
from app.models.user import User
from app.schemas.security import StrictSchema
from app.services.approval_service import (
    claim_for_execution,
    create_approval_request,
    finalize_execution,
)
from app.services.audit_service import log_audit_event
from app.services.rbac_service import require_permission, require_roles
from app.workers.scanner_adapter import (
    assert_target_within_scope,
    build_safe_nmap_argv,
    parse_nmap_xml_findings,
    run_mock_scan,
    validate_scan_target,
)

router = APIRouter(prefix="/security", tags=["security"])


class ScanScopeCreateRequest(StrictSchema):
    scope_name: str = Field(min_length=3, max_length=120)
    scanner_type: Literal["nmap", "owasp_zap"]
    target_cidr_or_domain: str = Field(min_length=3, max_length=1000)
    exclusions: str | None = Field(default=None, max_length=500)
    valid_days: int = Field(default=30, ge=1, le=365)


class ScanScopeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    scope_name: str
    scanner_type: str
    target_cidr_or_domain: str
    exclusions: str | None
    approved_by_id: int | None
    is_active: bool
    valid_from: datetime
    valid_until: datetime


class SecurityEventCreateRequest(StrictSchema):
    event_type: str = Field(min_length=3, max_length=120)
    source: str = Field(min_length=2, max_length=150)
    target: str = Field(min_length=2, max_length=200)
    risk_level: Literal["Critical", "High", "Medium", "Low"]
    recommended_action: str = Field(default="", max_length=2000)
    scan_result_json: dict[str, Any] | None = None


class SecurityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_id: str
    event_type: str
    source: str
    target: str
    scan_scope_id: int | None
    risk_level: str
    detection_date: datetime
    scan_result_json: dict[str, Any] | None
    recommended_action: str
    security_status: str


class ScanProposalRequest(StrictSchema):
    scan_scope_id: int
    target: str = Field(min_length=3, max_length=200)
    scanner_type: Literal["nmap", "owasp_zap"] = "nmap"
    arguments: list[str] | None = None


class ScanExecuteRequest(StrictSchema):
    approval_id: str = Field(min_length=4, max_length=40)
    execution_nonce: str = Field(min_length=10, max_length=200)
    scan_scope_id: int
    target: str = Field(min_length=3, max_length=200)
    scanner_type: Literal["nmap", "owasp_zap"] = "nmap"


class ScanImportRequest(StrictSchema):
    format: Literal["nmap_xml"] = "nmap_xml"
    content: str = Field(min_length=10, max_length=500000)


# --- Authorized Scan Scopes ---
@router.get("/scopes", response_model=list[ScanScopeResponse])
def list_scopes(
    _: User = Depends(require_permission("security:read")),
    db: Session = Depends(get_db),
) -> list[AuthorizedScanScope]:
    return list(db.execute(select(AuthorizedScanScope).order_by(AuthorizedScanScope.id.desc())).scalars().all())


@router.post("/scopes", response_model=ScanScopeResponse, status_code=201)
def create_scope(
    payload: ScanScopeCreateRequest,
    request: Request,
    owner: User = Depends(require_roles("project_owner")),
    db: Session = Depends(get_db),
) -> AuthorizedScanScope:
    # Validate every comma-separated target entry against SSRF/injection guards
    entries = [e.strip() for e in payload.target_cidr_or_domain.split(",") if e.strip()]
    if not entries:
        raise BadRequestError("At least one target CIDR or domain is required")
    for entry in entries:
        validate_scan_target(entry)

    if db.execute(select(AuthorizedScanScope).where(AuthorizedScanScope.scope_name == payload.scope_name)).scalar_one_or_none():
        raise ConflictError("Scope name already exists")

    now = utcnow()
    scope = AuthorizedScanScope(
        scope_name=payload.scope_name.strip(),
        scanner_type=payload.scanner_type,
        target_cidr_or_domain=",".join(entries),
        exclusions=payload.exclusions,
        approved_by_id=owner.id,
        is_active=True,
        valid_from=now,
        valid_until=now + timedelta(days=payload.valid_days),
        created_at=now,
    )
    db.add(scope)
    db.commit()
    db.refresh(scope)

    log_audit_event(
        db,
        action="security.scope_created",
        resource_type="scan_scope",
        resource_id=str(scope.id),
        outcome="success",
        actor_id=owner.id,
        actor_role=owner.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"scope_name": scope.scope_name, "scanner_type": scope.scanner_type, "targets": scope.target_cidr_or_domain},
    )
    return scope


# --- Security Events ---
@router.get("/events", response_model=list[SecurityEventResponse])
def list_events(
    risk_level: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permission("security:read")),
    db: Session = Depends(get_db),
) -> list[SecurityEvent]:
    stmt = select(SecurityEvent).order_by(SecurityEvent.detection_date.desc()).limit(limit)
    if risk_level:
        stmt = stmt.where(SecurityEvent.risk_level == risk_level)
    return list(db.execute(stmt).scalars().all())


@router.post("/events", response_model=SecurityEventResponse, status_code=201)
def create_event(
    payload: SecurityEventCreateRequest,
    request: Request,
    actor: User = Depends(require_permission("security:write")),
    db: Session = Depends(get_db),
) -> SecurityEvent:
    event = SecurityEvent(
        event_id=f"SEC-{uuid.uuid4().hex[:8].upper()}",
        event_type=payload.event_type.strip(),
        source=payload.source.strip(),
        target=payload.target.strip(),
        risk_level=payload.risk_level,
        recommended_action=payload.recommended_action.strip(),
        scan_result_json=payload.scan_result_json,
        security_status="open",
        detection_date=utcnow(),
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    log_audit_event(
        db,
        action="security.event_created",
        resource_type="security_event",
        resource_id=event.event_id,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"risk_level": event.risk_level, "target": event.target},
    )
    return event


# --- Approval-Gated Scan Proposal & Execution ---
@router.post("/scans/request", status_code=201)
def request_scan(
    payload: ScanProposalRequest,
    request: Request,
    actor: User = Depends(require_permission("security:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    scope = db.execute(select(AuthorizedScanScope).where(AuthorizedScanScope.id == payload.scan_scope_id)).scalar_one_or_none()
    if scope is None:
        raise NotFoundError("Authorized scan scope not found")

    # Enforce scope + SSRF + injection checks BEFORE even creating an approval request
    assert_target_within_scope(payload.target, scope)
    if payload.scanner_type == "nmap":
        build_safe_nmap_argv(payload.target, payload.arguments)

    canonical = {
        "scan_scope_id": scope.id,
        "scanner_type": payload.scanner_type,
        "target": validate_scan_target(payload.target),
    }
    approval = create_approval_request(
        db,
        requested_by=actor,
        requested_agent="security_agent",
        tool_name=f"security.run_{'zap' if payload.scanner_type == 'owasp_zap' else 'nmap'}_scan",
        action_description=f"Scoped {payload.scanner_type} scan on {canonical['target']} (scope: {scope.scope_name})",
        payload=canonical,
        rationale="Authorized security assessment within approved scope.",
        risk_level="Critical",
        impact_summary="Executes scoped assessment only after Project Owner approval.",
        request_id=getattr(request.state, "request_id", None),
    )
    return {
        "approval_id": approval.approval_id,
        "payload_sha256": approval.payload_sha256,
        "status": approval.approval_status,
        "canonical_payload": canonical,
    }


@router.post("/scans/execute")
def execute_approved_scan(
    payload: ScanExecuteRequest,
    request: Request,
    actor: User = Depends(require_permission("security:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    if settings.scanner_mode == "import_only":
        raise ForbiddenError(
            "Active scan execution is disabled when SCANNER_MODE=import_only; import XML reports via /scans/import instead"
        )

    scope = db.execute(select(AuthorizedScanScope).where(AuthorizedScanScope.id == payload.scan_scope_id)).scalar_one_or_none()
    if scope is None:
        raise NotFoundError("Authorized scan scope not found")

    safe_target = validate_scan_target(payload.target)
    assert_target_within_scope(safe_target, scope)

    canonical = {
        "scan_scope_id": scope.id,
        "scanner_type": payload.scanner_type,
        "target": safe_target,
    }
    # Atomic verification: Approved status + TTL + exact SHA-256 payload + single-use nonce
    claim_for_execution(
        db,
        approval_id=payload.approval_id,
        execution_payload=canonical,
        execution_nonce=payload.execution_nonce,
    )

    try:
        findings = run_mock_scan(payload.scanner_type, safe_target)
        created_ids: list[str] = []
        for f in findings:
            ev = SecurityEvent(
                event_id=f"SEC-{uuid.uuid4().hex[:8].upper()}",
                event_type=f["event_type"],
                source=f"{payload.scanner_type}:{settings.scanner_mode}",
                target=f["target"],
                scan_scope_id=scope.id,
                risk_level=f["risk_level"],
                recommended_action=f["recommended_action"],
                scan_result_json=f["details"],
                security_status="open",
                detection_date=utcnow(),
            )
            db.add(ev)
            created_ids.append(ev.event_id)
        db.commit()
    except Exception as exc:
        db.rollback()
        finalize_execution(
            db,
            approval_id=payload.approval_id,
            succeeded=False,
            result={"error": str(exc)[:300], "mode": settings.scanner_mode},
        )
        raise

    finalize_execution(
        db,
        approval_id=payload.approval_id,
        succeeded=True,
        result={"findings_count": len(created_ids), "event_ids": created_ids, "mode": settings.scanner_mode},
    )
    log_audit_event(
        db,
        action="security.scan_executed",
        resource_type="scan_scope",
        resource_id=str(scope.id),
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"approval_id": payload.approval_id, "findings_count": len(created_ids), "mode": settings.scanner_mode},
    )
    return {"status": "Completed", "mode": settings.scanner_mode, "findings_count": len(created_ids), "event_ids": created_ids}


@router.post("/scans/import")
def import_scan_report(
    payload: ScanImportRequest,
    request: Request,
    actor: User = Depends(require_permission("security:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    findings = parse_nmap_xml_findings(payload.content)
    created_ids: list[str] = []
    for f in findings:
        ev = SecurityEvent(
            event_id=f"SEC-{uuid.uuid4().hex[:8].upper()}",
            event_type=f["event_type"],
            source="nmap_xml_import",
            target=f["target"],
            risk_level=f["risk_level"],
            recommended_action=f["recommended_action"],
            scan_result_json=f["details"],
            security_status="open",
            detection_date=utcnow(),
        )
        db.add(ev)
        created_ids.append(ev.event_id)
    db.commit()

    log_audit_event(
        db,
        action="security.report_imported",
        resource_type="security_event",
        resource_id=f"batch:{len(created_ids)}",
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"format": payload.format, "imported_count": len(created_ids)},
    )
    return {"imported_count": len(created_ids), "event_ids": created_ids}
