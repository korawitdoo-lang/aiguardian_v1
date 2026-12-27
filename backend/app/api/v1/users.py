"""User Management CRUD API with privilege-escalation guard."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.models.rbac import Role
from app.models.user import User
from app.schemas.core_ops import UserAdminResponse, UserCreateRequest, UserUpdateRequest
from app.services.audit_service import log_audit_event
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/admin/users", tags=["users"])


def _to_response(u: User) -> UserAdminResponse:
    return UserAdminResponse(
        id=u.id,
        employee_id=u.employee_id,
        employee_name=u.employee_name,
        department=u.department,
        position=u.position,
        email=u.email,
        role_code=u.role.code,
        account_status=u.account_status,
        mfa_enabled=u.mfa_enabled,
        last_login_at=u.last_login_at,
        created_at=u.created_at,
    )


@router.get("", response_model=list[UserAdminResponse])
def list_users(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permission("users:read")),
    db: Session = Depends(get_db),
) -> list[UserAdminResponse]:
    rows = db.execute(
        select(User).options(joinedload(User.role)).order_by(User.id.asc()).limit(limit)
    ).scalars().all()
    return [_to_response(u) for u in rows]


@router.post("", response_model=UserAdminResponse, status_code=201)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    actor: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserAdminResponse:
    # Prevent non-Project Owner from minting a project_owner account
    if payload.role_code == "project_owner" and actor.role.code != "project_owner":
        log_audit_event(
            db,
            action="users.privilege_escalation_blocked",
            resource_type="user",
            resource_id=payload.email,
            outcome="denied",
            actor_id=actor.id,
            actor_role=actor.role.code,
            request_id=getattr(request.state, "request_id", None),
        )
        raise ForbiddenError("Only Project Owner may create a project_owner account")

    role = db.execute(select(Role).where(Role.code == payload.role_code)).scalar_one_or_none()
    if role is None:
        raise NotFoundError(f"Role '{payload.role_code}' not found")

    email_norm = payload.email.strip().lower()
    if db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none():
        raise ConflictError("Email is already registered")
    if db.execute(select(User).where(User.employee_id == payload.employee_id)).scalar_one_or_none():
        raise ConflictError("Employee ID already exists")

    user = User(
        employee_id=payload.employee_id.strip(),
        employee_name=payload.employee_name.strip(),
        department=payload.department.strip(),
        position=payload.position.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        account_status="active",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user = db.execute(
        select(User).options(joinedload(User.role)).where(User.id == user.id)
    ).scalar_one()

    log_audit_event(
        db,
        action="users.created",
        resource_type="user",
        resource_id=str(user.id),
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"employee_id": user.employee_id, "role_code": role.code},
    )
    return _to_response(user)


@router.patch("/{user_id}", response_model=UserAdminResponse)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    request: Request,
    actor: User = Depends(require_permission("users:write")),
    db: Session = Depends(get_db),
) -> UserAdminResponse:
    user = db.execute(
        select(User).options(joinedload(User.role)).where(User.id == user_id)
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError("User not found")

    if (user.role.code == "project_owner" or payload.role_code == "project_owner") and actor.role.code != "project_owner":
        log_audit_event(
            db,
            action="users.privilege_escalation_blocked",
            resource_type="user",
            resource_id=str(user.id),
            outcome="denied",
            actor_id=actor.id,
            actor_role=actor.role.code,
            request_id=getattr(request.state, "request_id", None),
        )
        raise ForbiddenError("Only Project Owner may modify or assign project_owner role")

    if payload.employee_name is not None:
        user.employee_name = payload.employee_name.strip()
    if payload.department is not None:
        user.department = payload.department.strip()
    if payload.position is not None:
        user.position = payload.position.strip()
    if payload.account_status is not None:
        user.account_status = payload.account_status
        if payload.account_status == "active":
            user.failed_login_attempts = 0
            user.locked_until = None
    if payload.role_code is not None:
        role = db.execute(select(Role).where(Role.code == payload.role_code)).scalar_one_or_none()
        if role is None:
            raise NotFoundError(f"Role '{payload.role_code}' not found")
        user.role_id = role.id

    db.commit()
    db.refresh(user)
    user = db.execute(
        select(User).options(joinedload(User.role)).where(User.id == user.id)
    ).scalar_one()

    log_audit_event(
        db,
        action="users.updated",
        resource_type="user",
        resource_id=str(user.id),
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"role_code": user.role.code, "account_status": user.account_status},
    )
    return _to_response(user)
