"""Roles & Permissions read endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.rbac import Permission, Role, RolePermission
from app.models.user import User
from app.schemas.core_ops import RoleSummaryResponse
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/admin/roles", tags=["roles"])


@router.get("", response_model=list[RoleSummaryResponse])
def list_roles(
    _: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> list[RoleSummaryResponse]:
    roles = db.execute(select(Role).order_by(Role.id.asc())).scalars().all()
    results: list[RoleSummaryResponse] = []
    for role in roles:
        perms = db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
            .order_by(Permission.code.asc())
        ).scalars().all()
        user_count = db.execute(
            select(func.count(User.id)).where(User.role_id == role.id)
        ).scalar_one()
        results.append(
            RoleSummaryResponse(
                code=role.code,
                name=role.name,
                description=role.description,
                is_system=role.is_system,
                permissions=list(perms),
                user_count=int(user_count),
            )
        )
    return results
