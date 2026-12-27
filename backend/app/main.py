"""FastAPI application factory for STD AI GUARDIAN V2.0."""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1 import approvals, assets, audit, auth, chat, dashboard, health, kb, reports, roles, security as security_api, settings as settings_api, tickets, users
from app.core.config import get_settings
from app.core.logging_redaction import configure_logging
from app.middleware.csrf import CSRFProtectionMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )

    # Order: outermost runs first on request
    app.add_middleware(CSRFProtectionMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    if settings.enforce_trusted_hosts:
        allowed_hosts = [h.strip() for h in settings.trusted_hosts.split(",") if h.strip()]
        if allowed_hosts:
            app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": getattr(request.state, "request_id", None)},
        )

    prefix = settings.api_v1_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(chat.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(roles.router, prefix=prefix)
    app.include_router(assets.router, prefix=prefix)
    app.include_router(tickets.router, prefix=prefix)
    app.include_router(approvals.router, prefix=prefix)
    app.include_router(security_api.router, prefix=prefix)
    app.include_router(kb.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)
    app.include_router(settings_api.router, prefix=prefix)

    static_dir = os.getenv("STATIC_DIR")
    if static_dir and Path(static_dir).is_dir():
        _serve_frontend(app, Path(static_dir).resolve())
    return app


_SPA_EXCLUDED_PATHS = frozenset({"docs", "redoc", "openapi.json"})


def _serve_frontend(app: FastAPI, root: Path) -> None:
    """Serve the built UI with cache headers and explicit 404s for API/disabled docs paths."""

    @app.get("/{full_path:path}", include_in_schema=False)
    def frontend(full_path: str) -> FileResponse:
        normalized = full_path.strip("/")
        if (
            normalized == "api"
            or normalized.startswith("api/")
            or normalized in _SPA_EXCLUDED_PATHS
        ):
            raise HTTPException(status_code=404, detail="Not Found")

        file = (root / normalized).resolve()
        is_static_file = file.is_relative_to(root) and file.is_file()
        if not is_static_file:
            file = root / "index.html"

        if is_static_file and normalized.startswith("assets/"):
            cache_control = "public, max-age=31536000, immutable"
        elif is_static_file and file.name != "index.html":
            cache_control = "public, max-age=86400"
        else:
            cache_control = "no-cache"

        return FileResponse(file, headers={"Cache-Control": cache_control})


app = create_app()
