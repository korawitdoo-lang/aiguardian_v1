"""Session-bound CSRF protection for cookie-authenticated state-changing requests."""

from fastapi import status
from sqlalchemy import select
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import get_settings
from app.core import database
from app.core.security import constant_time_equals, sha256_hex
from app.models.user import UserSession

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
EXEMPT_PATHS = frozenset({
    "/api/v1/auth/login",
    "/api/v1/auth/login/mfa",
    "/api/v1/auth/csrf",
    "/api/v1/health/live",
    "/api/v1/health/ready",
})


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method in SAFE_METHODS or request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        settings = get_settings()
        raw_session = request.cookies.get(settings.session_cookie_name)
        if not raw_session:
            # Let auth dependency return 401 cleanly if unauthenticated
            return await call_next(request)

        header_csrf = request.headers.get("X-CSRF-Token")
        cookie_csrf = request.cookies.get(settings.csrf_cookie_name)
        if not header_csrf or not cookie_csrf or not constant_time_equals(header_csrf, cookie_csrf):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "Invalid or missing CSRF token"},
            )

        with database.SessionLocal() as db:
            session = db.execute(
                select(UserSession).where(
                    UserSession.session_token_hash == sha256_hex(raw_session),
                    UserSession.is_revoked.is_(False),
                )
            ).scalar_one_or_none()
            if session is None or not constant_time_equals(sha256_hex(header_csrf), session.csrf_token_hash):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "CSRF token does not match active session"},
                )

        return await call_next(request)
