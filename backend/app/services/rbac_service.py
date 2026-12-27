"""RBAC definitions, seeding, and backend-only authorization dependencies."""

from collections.abc import Callable

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AuthError, ForbiddenError
from app.core.security import sha256_hex, utcnow
from app.models.rbac import Permission, Role, RolePermission
from app.models.user import User, UserSession
from app.services.audit_service import log_audit_event

DEFAULT_ROLES: list[tuple[str, str, str]] = [
    ("project_owner", "Project Owner", "Supreme approval authority for risk actions, policy, and scans"),
    ("security_admin", "Security Administrator", "Manages security monitoring, events, and scan proposals"),
    ("it_admin", "IT Administrator", "Manages IT operations, users, assets, tickets, and knowledge base"),
    ("it_technician", "IT Support Technician", "Handles assigned tickets, asset lookup, and QR scanning"),
    ("employee", "Employee", "Submits IT requests, tracks own tickets, and reads public KB"),
    ("auditor", "Auditor", "Read-only access to audit logs, approval history, and reports"),
]

DEFAULT_PERMISSIONS: list[tuple[str, str, str]] = [
    ("dashboard:read", "dashboard", "View main dashboard KPIs"),
    ("chat:use", "ai", "Use AI chatbot"),
    ("orchestrator:read", "ai", "View orchestrator & execution history"),
    ("ticket:read_own", "it_ops", "Read own IT tickets"),
    ("ticket:read_all", "it_ops", "Read all IT tickets"),
    ("ticket:create", "it_ops", "Create IT tickets"),
    ("ticket:update", "it_ops", "Update IT tickets"),
    ("asset:read", "it_ops", "Read IT assets and QR lookup"),
    ("asset:write", "it_ops", "Create/update IT assets"),
    ("security:read", "security", "Read security events and vulnerabilities"),
    ("security:write", "security", "Manage security events and propose scans"),
    ("kb:read", "kb", "Search and read knowledge base"),
    ("kb:write", "kb", "Manage knowledge base documents"),
    ("approval:read", "governance", "View approval requests and history"),
    ("approval:create", "governance", "Submit approval requests"),
    ("approval:decide", "governance", "Approve, reject, or request revision (Project Owner only)"),
    ("reports:read", "reports", "View and export reports"),
    ("users:read", "admin", "View user accounts"),
    ("users:write", "admin", "Manage user accounts"),
    ("roles:manage", "admin", "Manage roles and permissions"),
    ("audit:read", "admin", "Read audit logs and verify integrity chain"),
    ("settings:manage", "admin", "Manage system settings"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    "project_owner": [code for code, _, _ in DEFAULT_PERMISSIONS],
    "security_admin": [
        "dashboard:read", "chat:use", "orchestrator:read", "ticket:read_all",
        "asset:read", "security:read", "security:write", "kb:read", "kb:write",
        "approval:read", "approval:create", "reports:read", "audit:read",
    ],
    "it_admin": [
        "dashboard:read", "chat:use", "orchestrator:read", "ticket:read_all",
        "ticket:create", "ticket:update", "asset:read", "asset:write",
        "security:read", "kb:read", "kb:write", "approval:read",
        "approval:create", "reports:read", "users:read", "users:write", "audit:read",
    ],
    "it_technician": [
        "dashboard:read", "chat:use", "orchestrator:read", "ticket:read_all",
        "ticket:create", "ticket:update", "asset:read", "kb:read",
        "approval:read", "reports:read",
    ],
    "employee": [
        "dashboard:read", "chat:use", "ticket:read_own", "ticket:create",
        "asset:read", "kb:read",
    ],
    "auditor": [
        "dashboard:read", "orchestrator:read", "ticket:read_all", "asset:read",
        "security:read", "kb:read", "approval:read", "reports:read",
        "users:read", "audit:read",
    ],
}


def seed_default_rbac(db: Session) -> None:
    role_by_code: dict[str, Role] = {}
    for code, name, desc in DEFAULT_ROLES:
        role = db.execute(select(Role).where(Role.code == code)).scalar_one_or_none()
        if role is None:
            role = Role(code=code, name=name, description=desc, is_system=True)
            db.add(role)
            db.flush()
        role_by_code[code] = role

    perm_by_code: dict[str, Permission] = {}
    for code, category, desc in DEFAULT_PERMISSIONS:
        perm = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if perm is None:
            perm = Permission(code=code, category=category, description=desc)
            db.add(perm)
            db.flush()
        perm_by_code[code] = perm

    for role_code, perm_codes in ROLE_PERMISSION_MAP.items():
        role = role_by_code[role_code]
        existing = {
            rp.permission_id
            for rp in db.execute(
                select(RolePermission).where(RolePermission.role_id == role.id)
            ).scalars().all()
        }
        for pcode in perm_codes:
            perm = perm_by_code[pcode]
            if perm.id not in existing:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.commit()


_LAST_SEEN_WRITE_INTERVAL_SECONDS = 60


def get_user_permission_codes(db: Session, role_id: int) -> set[str]:
    # Per-request SQLAlchemy Session cache avoids repeated JOINs within the same request
    cache: dict[int, set[str]] = db.info.setdefault("_role_perm_cache", {})
    cached = cache.get(role_id)
    if cached is not None:
        return cached
    rows = db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    ).scalars().all()
    perms = set(rows)
    cache[role_id] = perms
    return perms


def has_permission(db: Session, user: User, permission_code: str) -> bool:
    if user.account_status != "active":
        return False
    return permission_code in get_user_permission_codes(db, user.role_id)


def get_current_session(request: Request, db: Session = Depends(get_db)) -> UserSession:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AuthError("Missing session cookie")

    token_hash = sha256_hex(raw_token)
    session = db.execute(
        select(UserSession)
        .options(joinedload(UserSession.user).joinedload(User.role))
        .where(UserSession.session_token_hash == token_hash)
    ).scalar_one_or_none()

    if session is None or session.is_revoked:
        raise AuthError("Invalid or revoked session")

    now = utcnow()
    if session.expires_at <= now:
        session.is_revoked = True
        db.commit()
        raise AuthError("Session expired")

    idle_elapsed = (now - session.last_seen_at).total_seconds()
    if idle_elapsed > settings.session_idle_minutes * 60:
        session.is_revoked = True
        db.commit()
        raise AuthError("Session timed out due to inactivity")

    if session.user.account_status != "active":
        raise AuthError("Account is not active")

    # Throttle last_seen_at writes so concurrent GET requests avoid DB write-lock contention
    if idle_elapsed >= _LAST_SEEN_WRITE_INTERVAL_SECONDS:
        session.last_seen_at = now
        db.commit()
    request.state.session = session
    request.state.user = session.user
    return session


def get_current_user(session: UserSession = Depends(get_current_session)) -> User:
    return session.user


def require_permission(permission_code: str) -> Callable:
    def _dependency(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if not has_permission(db, user, permission_code):
            log_audit_event(
                db,
                action="authz.denied",
                resource_type="permission",
                resource_id=permission_code,
                outcome="denied",
                actor_id=user.id,
                actor_role=user.role.code,
                request_id=getattr(request.state, "request_id", None),
                ip_address=request.client.host if request.client else None,
                details={"required_permission": permission_code, "path": request.url.path},
            )
            raise ForbiddenError(f"Missing required permission: {permission_code}")
        return user

    return _dependency


def require_roles(*allowed_roles: str) -> Callable:
    def _dependency(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if user.role.code not in allowed_roles:
            log_audit_event(
                db,
                action="authz.role_denied",
                resource_type="role",
                resource_id=",".join(allowed_roles),
                outcome="denied",
                actor_id=user.id,
                actor_role=user.role.code,
                request_id=getattr(request.state, "request_id", None),
                ip_address=request.client.host if request.client else None,
                details={"user_role": user.role.code, "path": request.url.path},
            )
            raise ForbiddenError("Your role does not have permission for this action")
        return user

    return _dependency
