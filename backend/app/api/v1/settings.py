"""System Settings API with Fernet encryption at rest and mandatory secret masking."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.encryption import decrypt_field, encrypt_field, mask_secret
from app.models.security_ops import SystemSetting
from app.models.user import User
from app.schemas.core_ops import SettingResponse, SettingUpdateRequest
from app.services.audit_service import log_audit_event
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/admin/settings", tags=["settings"])


def _to_response(s: SystemSetting) -> SettingResponse:
    if s.is_secret:
        try:
            raw = decrypt_field(s.setting_value_enc) if s.setting_value_enc else ""
        except ValueError:
            raw = "****"
        return SettingResponse(
            setting_key=s.setting_key,
            value=mask_secret(raw) if raw else "",
            is_secret=True,
            is_configured=bool(s.setting_value_enc),
            description=s.description,
            updated_at=s.updated_at,
        )
    return SettingResponse(
        setting_key=s.setting_key,
        value=s.setting_value_enc,
        is_secret=False,
        is_configured=bool(s.setting_value_enc),
        description=s.description,
        updated_at=s.updated_at,
    )


@router.get("", response_model=list[SettingResponse])
def list_settings(
    _: User = Depends(require_permission("settings:manage")),
    db: Session = Depends(get_db),
) -> list[SettingResponse]:
    rows = db.execute(select(SystemSetting).order_by(SystemSetting.setting_key.asc())).scalars().all()
    return [_to_response(r) for r in rows]


@router.put("/{setting_key}", response_model=SettingResponse)
def upsert_setting(
    setting_key: str,
    payload: SettingUpdateRequest,
    request: Request,
    actor: User = Depends(require_permission("settings:manage")),
    db: Session = Depends(get_db),
) -> SettingResponse:
    stored = encrypt_field(payload.value) if payload.is_secret else payload.value
    row = db.execute(
        select(SystemSetting).where(SystemSetting.setting_key == setting_key)
    ).scalar_one_or_none()
    if row is None:
        row = SystemSetting(
            setting_key=setting_key,
            setting_value_enc=stored,
            is_secret=payload.is_secret,
            description=payload.description,
            updated_by_id=actor.id,
        )
        db.add(row)
    else:
        row.setting_value_enc = stored
        row.is_secret = payload.is_secret
        if payload.description is not None:
            row.description = payload.description
        row.updated_by_id = actor.id

    db.commit()
    db.refresh(row)

    log_audit_event(
        db,
        action="settings.updated",
        resource_type="system_setting",
        resource_id=setting_key,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"is_secret": payload.is_secret},
    )
    return _to_response(row)
