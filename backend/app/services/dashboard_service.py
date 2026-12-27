"""Shared Dashboard KPI & chart query service (single source of truth for API & AI Agent)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_db_health
from app.models.approval import ApprovalRequest
from app.models.it_ops import ITAsset, ITTicket
from app.models.security_ops import AgentExecution, SecurityEvent
from app.schemas.core_ops import (
    DashboardChartsResponse,
    DashboardSummaryResponse,
    RiskDistributionItem,
)

ACTIVE_AGENTS_COUNT = 3  # Orchestrator, IT Operations Agent, Security Agent


def get_dashboard_summary_data(db: Session) -> DashboardSummaryResponse:
    settings = get_settings()
    db_ok = check_db_health(db)

    total_assets = int(db.execute(select(func.count(ITAsset.id))).scalar_one())
    open_tickets = int(
        db.execute(
            select(func.count(ITTicket.id)).where(
                ITTicket.status.in_(["open", "in_progress", "pending_user"])
            )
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
                SecurityEvent.security_status.notin_(["closed", "false_positive"]),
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
        active_agents=ACTIVE_AGENTS_COUNT,
        pending_approvals=pending_approvals,
        completed_agent_tasks=completed_tasks,
        failed_agent_tasks=failed_tasks,
        system_health="healthy" if db_ok else "degraded",
        database_status="up" if db_ok else "down",
        environment=settings.app_env,
    )


def get_dashboard_charts_data(db: Session) -> DashboardChartsResponse:
    risk_rows = dict(
        db.execute(
            select(SecurityEvent.risk_level, func.count(SecurityEvent.id)).group_by(
                SecurityEvent.risk_level
            )
        ).all()
    )
    ticket_rows = dict(
        db.execute(
            select(ITTicket.status, func.count(ITTicket.id)).group_by(ITTicket.status)
        ).all()
    )

    risk_items = [
        RiskDistributionItem(name=level, value=int(risk_rows.get(level, 0)))
        for level in ("Critical", "High", "Medium", "Low")
    ]
    ticket_items = [
        RiskDistributionItem(name=st, value=int(ticket_rows.get(st, 0)))
        for st in ("open", "in_progress", "pending_user", "resolved", "closed")
    ]
    return DashboardChartsResponse(
        security_risk_distribution=risk_items,
        ticket_status_breakdown=ticket_items,
    )
