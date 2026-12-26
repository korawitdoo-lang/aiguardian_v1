"""IT Asset Management CRUD & QR Code lookup endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.models.it_ops import ITAsset
from app.models.user import User
from app.schemas.core_ops import AssetCreateRequest, AssetResponse, AssetUpdateRequest, QrLookupRequest
from app.services.audit_service import log_audit_event
from app.services.rbac_service import require_permission

router = APIRouter(tags=["assets"])


@router.get("/assets", response_model=list[AssetResponse])
def list_assets(
    status: str | None = Query(default=None),
    department: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> list[ITAsset]:
    stmt = select(ITAsset).order_by(ITAsset.id.desc()).limit(limit)
    if status:
        stmt = stmt.where(ITAsset.asset_status == status)
    if department:
        stmt = stmt.where(ITAsset.department == department)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                ITAsset.asset_id.ilike(pattern),
                ITAsset.asset_name.ilike(pattern),
                ITAsset.serial_number.ilike(pattern),
                ITAsset.qr_code.ilike(pattern),
            )
        )
    return list(db.execute(stmt).scalars().all())


@router.get("/assets/{asset_id}", response_model=AssetResponse)
def get_asset(
    asset_id: str,
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> ITAsset:
    asset = db.execute(select(ITAsset).where(ITAsset.asset_id == asset_id)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("IT asset not found")
    return asset


@router.post("/assets", response_model=AssetResponse, status_code=201)
def create_asset(
    payload: AssetCreateRequest,
    request: Request,
    actor: User = Depends(require_permission("asset:write")),
    db: Session = Depends(get_db),
) -> ITAsset:
    asset_code = payload.asset_id or f"AST-{uuid.uuid4().hex[:8].upper()}"
    qr_code = payload.qr_code or f"QR-{uuid.uuid4().hex[:10].upper()}"

    if db.execute(select(ITAsset).where(ITAsset.asset_id == asset_code)).scalar_one_or_none():
        raise ConflictError("Asset ID already exists")
    if db.execute(select(ITAsset).where(ITAsset.serial_number == payload.serial_number)).scalar_one_or_none():
        raise ConflictError("Serial number already exists")
    if db.execute(select(ITAsset).where(ITAsset.qr_code == qr_code)).scalar_one_or_none():
        raise ConflictError("QR code already exists")

    asset = ITAsset(
        asset_id=asset_code,
        asset_name=payload.asset_name.strip(),
        asset_type=payload.asset_type.strip(),
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        serial_number=payload.serial_number.strip(),
        ip_address=payload.ip_address,
        mac_address=payload.mac_address,
        department=payload.department.strip(),
        responsible_employee_id=payload.responsible_employee_id,
        asset_status=payload.asset_status,
        qr_code=qr_code,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    log_audit_event(
        db,
        action="asset.created",
        resource_type="it_asset",
        resource_id=asset.asset_id,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"asset_type": asset.asset_type, "department": asset.department},
    )
    return asset


@router.patch("/assets/{asset_id}", response_model=AssetResponse)
def update_asset(
    asset_id: str,
    payload: AssetUpdateRequest,
    request: Request,
    actor: User = Depends(require_permission("asset:write")),
    db: Session = Depends(get_db),
) -> ITAsset:
    asset = db.execute(select(ITAsset).where(ITAsset.asset_id == asset_id)).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("IT asset not found")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)

    log_audit_event(
        db,
        action="asset.updated",
        resource_type="it_asset",
        resource_id=asset.asset_id,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"updated_fields": sorted(changes.keys())},
    )
    return asset


@router.post("/qr/lookup", response_model=AssetResponse)
def qr_lookup(
    payload: QrLookupRequest,
    request: Request,
    actor: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> ITAsset:
    code = payload.code.strip()
    asset = db.execute(
        select(ITAsset).where(or_(ITAsset.qr_code == code, ITAsset.asset_id == code))
    ).scalar_one_or_none()
    if asset is None:
        raise NotFoundError("No IT asset matched this QR code")

    log_audit_event(
        db,
        action="qr.lookup",
        resource_type="it_asset",
        resource_id=asset.asset_id,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
    )
    return asset
