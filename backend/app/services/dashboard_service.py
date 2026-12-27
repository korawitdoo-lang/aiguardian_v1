"""Shared Dashboard KPI & chart query service (single source of truth for API & AI Agent).

Optimized to fetch all KPI counts in a single DB round-trip via scalar subqueries.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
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

    stmt = select(
        select(func.count(ITAsset.id)).scalar_subquery().label("total_assets"),
        select(func.count(ITTicket.id))
        .where(ITTicket.status.in_(["open", "in_progress", "pending_user"]))
        .scalar_subquery()
        .label("open_tickets"),
        select(func.count(ITTicket.id))
        .where(ITTicket.status.in_(["resolved", "closed"]))
        .scalar_subquery()
        .label("resolved_tickets"),
        select(func.count(SecurityEvent.id))
        .where(SecurityEvent.security_status.in_(["open", "investigating", "remediation_pending"]))
        .scalar_subquery()
        .label("security_alerts"),
        select(func.count(SecurityEvent.id))
        .where(
            SecurityEvent.risk_level == "Critical",
            SecurityEvent.security_status.notin_(["closed", "false_positive"]),
        )
        .scalar_subquery()
        .label("critical_vulns"),
        select(func.count(ApprovalRequest.id))
        .where(ApprovalRequest.approval_status == "Pending")
        .scalar_subquery()
        .label("pending_approvals"),
        select(func.count(AgentExecution.id))
        .where(AgentExecution.status == "completed")
        .scalar_subquery()
        .label("completed_tasks"),
        select(func.count(AgentExecution.id))
        .where(AgentExecution.status == "failed")
        .scalar_subquery()
        .label("failed_tasks"),
    )

    try:
        row = db.execute(stmt).one()
        db_ok = True
        return DashboardSummaryResponse(
            total_it_assets=int(row.total_assets or 0),
            open_tickets=int(row.open_tickets or 0),
            resolved_tickets=int(row.resolved_tickets or 0),
            security_alerts=int(row.security_alerts or 0),
            critical_vulnerabilities=int(row.critical_vulns or 0),
            active_agents=ACTIVE_AGENTS_COUNT,
            pending_approvals=int(row.pending_approvals or 0),
            completed_agent_tasks=int(row.completed_tasks or 0),
            failed_agent_tasks=int(row.failed_tasks or 0),
            system_health="healthy" if db_ok else "degraded",
            database_status="up" if db_ok else "down",
            environment=settings.app_env,
        )
    except Exception:
        return DashboardSummaryResponse(
            total_it_assets=0,
            open_tickets=0,
            resolved_tickets=0,
            security_alerts=0,
            critical_vulnerabilities=0,
            active_agents=ACTIVE_AGENTS_COUNT,
            pending_approvals=0,
            completed_agent_tasks=0,
            failed_agent_tasks=0,
            system_health="degraded",
            database_status="down",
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
