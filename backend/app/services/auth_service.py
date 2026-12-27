"""Authentication service: Argon2id login, lockout, server-side sessions, TOTP MFA."""

import hashlib
import hmac
import time
from datetime import timedelta

import pyotp
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.encryption import decrypt_field, encrypt_field
from app.core.exceptions import AuthError, BadRequestError
from app.core.security import (
    constant_time_equals,
    generate_secure_token,
    hash_password,
    sha256_hex,
    utcnow,
    verify_password,
)
from app.models.user import User, UserSession
from app.services.audit_service import log_audit_event

# Precomputed once at import time to equalize password verification timing for unknown emails.
_DUMMY_PASSWORD_HASH = hash_password("dummy-timing-shield-not-a-real-password-0000")
_MFA_CHALLENGE_TTL_SECONDS = 300


def create_mfa_challenge_token(user_id: int) -> str:
    """Create a short-lived HMAC-SHA256 signed MFA step-up token (no DB row needed)."""
    settings = get_settings()
    exp = int(time.time()) + _MFA_CHALLENGE_TTL_SECONDS
    nonce = generate_secure_token(12)
    body = f"mfa1.{user_id}.{exp}.{nonce}"
    sig = hmac.new(settings.session_secret_key.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_mfa_challenge_token(token: str) -> int:
    """Verify HMAC signature and expiry, returning user_id."""
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 5 or parts[0] != "mfa1":
        raise AuthError("Invalid MFA challenge token")
    _, uid_str, exp_str, nonce, sig = parts
    body = f"mfa1.{uid_str}.{exp_str}.{nonce}"
    expected_sig = hmac.new(
        settings.session_secret_key.encode("utf-8"), body.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not constant_time_equals(sig, expected_sig):
        raise AuthError("Invalid MFA challenge token")
    try:
        user_id = int(uid_str)
        exp = int(exp_str)
    except ValueError as exc:
        raise AuthError("Invalid MFA challenge token") from exc
    if exp < int(time.time()):
        raise AuthError("MFA challenge expired; please log in again")
    return user_id


def _issue_session(
    db: Session,
    *,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
    mfa_verified: bool = False,
) -> tuple[str, str]:
    settings = get_settings()
    now = utcnow()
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
        details={"mfa_verified": mfa_verified},
    )
    return raw_session_token, raw_csrf_token


def _verify_password_step(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    request_id: str | None = None,
) -> User:
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = db.execute(
        select(User).options(joinedload(User.role)).where(User.email == normalized_email)
    ).scalar_one_or_none()

    now = utcnow()
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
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

    return user


def verify_credentials_for_login(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> tuple[User, str | None, str | None, str | None]:
    """Verify credentials. Issues MFA challenge instead of session when user.mfa_enabled is True."""
    user = _verify_password_step(
        db,
        email=email,
        password=password,
        ip_address=ip_address,
        request_id=request_id,
    )
    if user.mfa_enabled:
        challenge_token = create_mfa_challenge_token(user.id)
        log_audit_event(
            db,
            action="auth.mfa_challenge_issued",
            resource_type="user",
            resource_id=str(user.id),
            actor_id=user.id,
            actor_role=user.role.code,
            outcome="success",
            request_id=request_id,
            ip_address=ip_address,
        )
        return user, None, None, challenge_token

    raw_session_token, raw_csrf_token = _issue_session(
        db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
        mfa_verified=False,
    )
    return user, raw_session_token, raw_csrf_token, None


def complete_mfa_login(
    db: Session,
    *,
    challenge_token: str,
    code: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> tuple[User, str, str]:
    """Complete step-up MFA login and issue full HttpOnly session + CSRF cookies."""
    settings = get_settings()
    user_id = verify_mfa_challenge_token(challenge_token)
    user = db.execute(select(User).options(joinedload(User.role)).where(User.id == user_id)).scalar_one_or_none()
    now = utcnow()
    if user is None or user.account_status != "active" or not user.mfa_enabled:
        raise AuthError("Invalid MFA challenge")
    if user.locked_until and user.locked_until > now:
        raise AuthError("Account is temporarily locked due to failed login attempts")

    if not verify_user_mfa_code(user, code):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
        db.commit()
        log_audit_event(
            db,
            action="auth.mfa_failed",
            resource_type="user",
            resource_id=str(user.id),
            actor_id=user.id,
            actor_role=user.role.code,
            outcome="failed",
            request_id=request_id,
            ip_address=ip_address,
            details={"attempts": user.failed_login_attempts},
        )
        raise AuthError("Invalid MFA verification code")

    raw_session_token, raw_csrf_token = _issue_session(
        db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
        mfa_verified=True,
    )
    return user, raw_session_token, raw_csrf_token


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
    user = _verify_password_step(
        db,
        email=email,
        password=password,
        ip_address=ip_address,
        request_id=request_id,
    )
    raw_session_token, raw_csrf_token = _issue_session(
        db,
        user=user,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
        mfa_verified=False,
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
