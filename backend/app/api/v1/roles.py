"""Roles & Permissions read endpoints (batched queries — zero N+1)."""

from collections import defaultdict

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
    if not roles:
        return []

    perms_by_role: dict[int, list[str]] = defaultdict(list)
    for role_id, perm_code in db.execute(
        select(RolePermission.role_id, Permission.code)
        .join(Permission, RolePermission.permission_id == Permission.id)
        .order_by(Permission.code.asc())
    ).all():
        perms_by_role[role_id].append(perm_code)

    counts_by_role = dict(
        db.execute(select(User.role_id, func.count(User.id)).group_by(User.role_id)).all()
    )

    return [
        RoleSummaryResponse(
            code=role.code,
            name=role.name,
            description=role.description,
            is_system=role.is_system,
            permissions=perms_by_role.get(role.id, []),
            user_count=int(counts_by_role.get(role.id, 0)),
        )
        for role in roles
    ]
