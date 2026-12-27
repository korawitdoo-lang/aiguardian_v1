"""Authentication endpoints with HttpOnly session cookies, CSRF token, and optional MFA."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AuthError
from app.core.security import generate_secure_token
from app.models.user import User, UserSession
from app.schemas.security import (
    LoginRequest,
    LoginResponse,
    MfaCodeRequest,
    MfaLoginRequest,
    MfaSetupResponse,
    UserProfileResponse,
)
from app.services.auth_service import (
    complete_mfa_login,
    enable_mfa,
    revoke_session,
    setup_mfa_secret,
    verify_credentials_for_login,
    verify_user_mfa_code,
)
from app.services.rbac_service import get_current_session, get_current_user, get_user_permission_codes

router = APIRouter(prefix="/auth", tags=["auth"])


def _build_profile(db: Session, user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        employee_id=user.employee_id,
        employee_name=user.employee_name,
        department=user.department,
        position=user.position,
        email=user.email,
        role_code=user.role.code,
        account_status=user.account_status,
        mfa_enabled=user.mfa_enabled,
        permissions=sorted(get_user_permission_codes(db, user.role_id)),
    )


def _set_auth_cookies(response: Response, raw_session_token: str, raw_csrf_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=raw_csrf_token,
        httponly=False,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
    )


@router.get("/csrf")
def get_csrf_token(response: Response) -> dict[str, str]:
    settings = get_settings()
    token = generate_secure_token(24)
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        httponly=False,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )
    return {"csrf_token": token}


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    user, raw_session_token, raw_csrf_token, mfa_challenge_token = verify_credentials_for_login(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )

    if mfa_challenge_token is not None:
        return LoginResponse(mfa_required=True, mfa_challenge_token=mfa_challenge_token)

    assert raw_session_token is not None and raw_csrf_token is not None
    _set_auth_cookies(response, raw_session_token, raw_csrf_token)
    return LoginResponse(user=_build_profile(db, user), csrf_token=raw_csrf_token)


@router.post("/login/mfa", response_model=LoginResponse)
def login_mfa(
    payload: MfaLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    user, raw_session_token, raw_csrf_token = complete_mfa_login(
        db,
        challenge_token=payload.mfa_challenge_token,
        code=payload.code,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )
    _set_auth_cookies(response, raw_session_token, raw_csrf_token)
    return LoginResponse(user=_build_profile(db, user), csrf_token=raw_csrf_token)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    settings = get_settings()
    revoke_session(
        db,
        session,
        ip_address=request.client.host if request.client else None,
        request_id=getattr(request.state, "request_id", None),
    )
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
    response.delete_cookie(
        settings.csrf_cookie_name,
        path="/",
        httponly=False,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
    return {"status": "logged_out"}


@router.get("/me", response_model=UserProfileResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserProfileResponse:
    return _build_profile(db, user)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def mfa_setup(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MfaSetupResponse:
    secret, uri = setup_mfa_secret(db, user)
    return MfaSetupResponse(secret=secret, provisioning_uri=uri)


@router.post("/mfa/enable")
def mfa_enable(
    payload: MfaCodeRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    enable_mfa(
        db,
        user,
        payload.code,
        request_id=getattr(request.state, "request_id", None),
    )
    return {"mfa_enabled": True}


@router.post("/mfa/verify")
def mfa_verify(
    payload: MfaCodeRequest,
    user: User = Depends(get_current_user),
) -> dict[str, bool]:
    if not verify_user_mfa_code(user, payload.code):
        raise AuthError("Invalid MFA code")
    return {"verified": True}
