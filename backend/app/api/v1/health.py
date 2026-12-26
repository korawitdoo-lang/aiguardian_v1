"""Health check endpoints (no secrets exposed)."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_db_health, get_db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "environment": settings.app_env}


@router.get("/ready")
def ready(response: Response, db: Session = Depends(get_db)) -> dict[str, object]:
    settings = get_settings()
    db_ok = check_db_health(db)
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if db_ok else "degraded",
        "environment": settings.app_env,
        "checks": {
            "database": "up" if db_ok else "down",
            "scanner_mode": settings.scanner_mode,
        },
    }
