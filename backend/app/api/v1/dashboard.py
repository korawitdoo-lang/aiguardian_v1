"""Real Database-Backed Dashboard KPI & Chart endpoints (all 10 required metrics)."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_db_health, get_db
from app.models.approval import ApprovalRequest
from app.models.it_ops import ITAsset, ITTicket
from app.models.security_ops import AgentExecution, SecurityEvent
from app.models.user import User
from app.schemas.core_ops import (
    DashboardChartsResponse,
    DashboardSummaryResponse,
    RiskDistributionItem,
)
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    _: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    settings = get_settings()
    db_ok = check_db_health(db)

    total_assets = int(db.execute(select(func.count(ITAsset.id))).scalar_one())
    open_tickets = int(
        db.execute(
            select(func.count(ITTicket.id)).where(ITTicket.status.in_(["open", "in_progress", "pending_user"]))
        ).scalar_one()
    )
    resolved_tickets = int(
        db.execute(
            select(func.count(ITTicket.id)).where(ITTicket.status.in_(["resolved", "closed"]))
        ).scalar_one()
    )
    security_alerts = int(
        db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.security_status.in_(["open", "investigating", "remediation_pending"])
            )
        ).scalar_one()
    )
    critical_vulns = int(
        db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.risk_level == "Critical",
                SecurityEvent.security_status != "closed",
                SecurityEvent.security_status != "false_positive",
            )
        ).scalar_one()
    )
    pending_approvals = int(
        db.execute(
            select(func.count(ApprovalRequest.id)).where(ApprovalRequest.approval_status == "Pending")
        ).scalar_one()
    )
    completed_tasks = int(
        db.execute(
            select(func.count(AgentExecution.id)).where(AgentExecution.status == "completed")
        ).scalar_one()
    )
    failed_tasks = int(
        db.execute(
            select(func.count(AgentExecution.id)).where(AgentExecution.status == "failed")
        ).scalar_one()
    )

    return DashboardSummaryResponse(
        total_it_assets=total_assets,
        open_tickets=open_tickets,
        resolved_tickets=resolved_tickets,
        security_alerts=security_alerts,
        critical_vulnerabilities=critical_vulns,
        active_agents=3,  # Orchestrator, IT Operations Agent, Security Agent
        pending_approvals=pending_approvals,
        completed_agent_tasks=completed_tasks,
        failed_agent_tasks=failed_tasks,
        system_health="healthy" if db_ok else "degraded",
        database_status="up" if db_ok else "down",
        environment=settings.app_env,
    )


@router.get("/charts", response_model=DashboardChartsResponse)
def get_dashboard_charts(
    _: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardChartsResponse:
    risk_items = [
        RiskDistributionItem(
            name=level,
            value=int(
                db.execute(
                    select(func.count(SecurityEvent.id)).where(SecurityEvent.risk_level == level)
                ).scalar_one()
            ),
        )
        for level in ("Critical", "High", "Medium", "Low")
    ]
    ticket_items = [
        RiskDistributionItem(
            name=st,
            value=int(
                db.execute(select(func.count(ITTicket.id)).where(ITTicket.status == st)).scalar_one()
            ),
        )
        for st in ("open", "in_progress", "pending_user", "resolved", "closed")
    ]
    return DashboardChartsResponse(
        security_risk_distribution=risk_items,
        ticket_status_breakdown=ticket_items,
    )
