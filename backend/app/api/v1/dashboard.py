"""Real Database-Backed Dashboard KPI & Chart endpoints (all 10 required metrics)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.core_ops import DashboardChartsResponse, DashboardSummaryResponse
from app.services.dashboard_service import get_dashboard_charts_data, get_dashboard_summary_data
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    _: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    return get_dashboard_summary_data(db)


@router.get("/charts", response_model=DashboardChartsResponse)
def get_dashboard_charts(
    _: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardChartsResponse:
    return get_dashboard_charts_data(db)
