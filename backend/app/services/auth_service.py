"""Authentication service: Argon2id login, lockout, server-side sessions, TOTP MFA."""

from datetime import timedelta

import pyotp
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.encryption import decrypt_field, encrypt_field
from app.core.exceptions import AuthError, BadRequestError
from app.core.security import generate_secure_token, sha256_hex, utcnow, verify_password
from app.models.user import User, UserSession
from app.services.audit_service import log_audit_event


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> tuple[User, str, str]:
    """Authenticate credentials and create a hashed server-side session."""
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = db.execute(
        select(User).options(joinedload(User.role)).where(User.email == normalized_email)
    ).scalar_one_or_none()

    now = utcnow()
    if user is None:
        log_audit_event(
            db,
            action="auth.login_failed",
            resource_type="user",
            resource_id=normalized_email,
            outcome="failed",
            request_id=request_id,
            ip_address=ip_address,
            details={"reason": "unknown_email"},
        )
        raise AuthError("Invalid email or password")

    if user.account_status != "active":
        log_audit_event(
            db,
            action="auth.login_denied",
            resource_type="user",
            resource_id=str(user.id),
            actor_id=user.id,
            actor_role=user.role.code,
            outcome="denied",
            request_id=request_id,
            ip_address=ip_address,
            details={"reason": f"account_status:{user.account_status}"},
        )
        raise AuthError("Account is inactive or locked")

    if user.locked_until and user.locked_until > now:
        log_audit_event(
            db,
            action="auth.login_locked",
            resource_type="user",
            resource_id=str(user.id),
            actor_id=user.id,
            actor_role=user.role.code,
            outcome="denied",
            request_id=request_id,
            ip_address=ip_address,
            details={"locked_until": user.locked_until.isoformat()},
        )
        raise AuthError("Account is temporarily locked due to failed login attempts")

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
        db.commit()
        log_audit_event(
            db,
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id),
            actor_id=user.id,
            actor_role=user.role.code,
            outcome="failed",
            request_id=request_id,
            ip_address=ip_address,
            details={"attempts": user.failed_login_attempts},
        )
        raise AuthError("Invalid email or password")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    raw_session_token = generate_secure_token(32)
    raw_csrf_token = generate_secure_token(24)

    session = UserSession(
        user_id=user.id,
        session_token_hash=sha256_hex(raw_session_token),
        csrf_token_hash=sha256_hex(raw_csrf_token),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255],
        is_revoked=False,
        last_seen_at=now,
        expires_at=now + timedelta(minutes=settings.session_ttl_minutes),
        created_at=now,
    )
    db.add(session)
    db.commit()

    log_audit_event(
        db,
        action="auth.login_success",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        actor_role=user.role.code,
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
    )
    return user, raw_session_token, raw_csrf_token


def revoke_session(
    db: Session,
    session: UserSession,
    *,
    ip_address: str | None = None,
    request_id: str | None = None,
) -> None:
    session.is_revoked = True
    db.commit()
    log_audit_event(
        db,
        action="auth.logout",
        resource_type="session",
        resource_id=str(session.id),
        actor_id=session.user_id,
        actor_role=session.user.role.code if session.user and session.user.role else None,
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
    )


def setup_mfa_secret(db: Session, user: User) -> tuple[str, str]:
    settings = get_settings()
    secret = pyotp.random_base32()
    user.mfa_secret_enc = encrypt_field(secret)
    user.mfa_enabled = False
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=settings.mfa_issuer_name)
    return secret, uri


def verify_user_mfa_code(user: User, code: str | None) -> bool:
    if not user.mfa_enabled or not user.mfa_secret_enc:
        return False
    if not code or not code.isdigit():
        return False
    secret = decrypt_field(user.mfa_secret_enc)
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def enable_mfa(db: Session, user: User, code: str, *, request_id: str | None = None) -> None:
    if not user.mfa_secret_enc:
        raise BadRequestError("MFA has not been initialized")
    secret = decrypt_field(user.mfa_secret_enc)
    if not pyotp.TOTP(secret).verify(code, valid_window=1):
        raise BadRequestError("Invalid MFA verification code")
    user.mfa_enabled = True
    db.commit()
    log_audit_event(
        db,
        action="auth.mfa_enabled",
        resource_type="user",
        resource_id=str(user.id),
        actor_id=user.id,
        actor_role=user.role.code,
        outcome="success",
        request_id=request_id,
    )
