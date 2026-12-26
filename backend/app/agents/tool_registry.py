"""Least-Privilege Tool Registry with Double-Layer Backend Permission Checks.

Invariants enforced here (PDF Section 5.5):
- it_ops_agent may ONLY access IT Operations, KB, and read-only governance/admin query tools.
- security_agent may ONLY access Security tools.
- NO agent may EVER access approval.approve / approval.reject / approval.revise.
- Layer 1: Agent allowlist check.
- Layer 2: Triggering user's Backend RBAC permission check.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError
from app.core.logging_redaction import sanitize_value
from app.models.chat import ToolInvocation
from app.models.user import User
from app.services.audit_service import log_audit_event
from app.services.rbac_service import has_permission


@dataclass(frozen=True)
class ToolSpec:
    name: str
    allowed_agents: frozenset[str]
    required_permission: str
    risk_level: str  # Low | Medium | High | Critical
    requires_approval: bool
    description: str


TOOL_REGISTRY: dict[str, ToolSpec] = {
    # --- IT Operations & Internal Query Tools (Strictly Read-Only except ticket.create) ---
    "dashboard.summary": ToolSpec(
        name="dashboard.summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="dashboard:read",
        risk_level="Low",
        requires_approval=False,
        description="Read real 10 KPI summary metrics from PostgreSQL",
    ),
    "ticket.search": ToolSpec(
        name="ticket.search",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="ticket:read_own",
        risk_level="Low",
        requires_approval=False,
        description="Search IT tickets visible to the requesting user (object-level ACL)",
    ),
    "ticket.create": ToolSpec(
        name="ticket.create",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="ticket:create",
        risk_level="Low",
        requires_approval=False,
        description="Create a new IT Helpdesk ticket",
    ),
    "asset.lookup": ToolSpec(
        name="asset.lookup",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="asset:read",
        risk_level="Low",
        requires_approval=False,
        description="Lookup and summarize IT assets from PostgreSQL",
    ),
    "asset.lookup_by_qr": ToolSpec(
        name="asset.lookup_by_qr",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="asset:read",
        risk_level="Low",
        requires_approval=False,
        description="Lookup IT asset by QR code",
    ),
    "asset.update": ToolSpec(
        name="asset.update",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="asset:write",
        risk_level="High",
        requires_approval=True,
        description="Propose modification to an IT asset (requires Human Approval)",
    ),
    "kb.rag_search": ToolSpec(
        name="kb.rag_search",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="kb:read",
        risk_level="Low",
        requires_approval=False,
        description="ACL-filtered internal Knowledge Base search",
    ),
    "approval.list_pending": ToolSpec(
        name="approval.list_pending",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="approval:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only list of approval requests (NEVER approves)",
    ),
    "users.summary": ToolSpec(
        name="users.summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="users:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only summary of user accounts and roles",
    ),
    "roles.summary": ToolSpec(
        name="roles.summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="users:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only summary of RBAC roles and permission counts",
    ),
    "audit.summary": ToolSpec(
        name="audit.summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="audit:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only audit log summary and hash-chain integrity check",
    ),
    "agent.history_summary": ToolSpec(
        name="agent.history_summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="orchestrator:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only summary of agent execution history",
    ),
    "reports.summary": ToolSpec(
        name="reports.summary",
        allowed_agents=frozenset({"it_ops_agent"}),
        required_permission="reports:read",
        risk_level="Low",
        requires_approval=False,
        description="Read-only IT and Security report summary",
    ),
    # --- Security Agent Tools ---
    "security.list_events": ToolSpec(
        name="security.list_events",
        allowed_agents=frozenset({"security_agent"}),
        required_permission="security:read",
        risk_level="Low",
        requires_approval=False,
        description="List security events and anomalies",
    ),
    "security.list_scopes": ToolSpec(
        name="security.list_scopes",
        allowed_agents=frozenset({"security_agent"}),
        required_permission="security:read",
        risk_level="Low",
        requires_approval=False,
        description="List authorized security scan scopes",
    ),
    "security.analyze_event": ToolSpec(
        name="security.analyze_event",
        allowed_agents=frozenset({"security_agent"}),
        required_permission="security:read",
        risk_level="Low",
        requires_approval=False,
        description="Analyze risk severity from database events and recommend remediation",
    ),
    "security.run_nmap_scan": ToolSpec(
        name="security.run_nmap_scan",
        allowed_agents=frozenset({"security_agent"}),
        required_permission="security:write",
        risk_level="Critical",
        requires_approval=True,
        description="Scoped Nmap scan (MUST have approved scope + HITL approval)",
    ),
    "security.run_zap_scan": ToolSpec(
        name="security.run_zap_scan",
        allowed_agents=frozenset({"security_agent"}),
        required_permission="security:write",
        risk_level="Critical",
        requires_approval=True,
        description="Scoped OWASP ZAP scan (MUST have approved scope + HITL approval)",
    ),
}

FORBIDDEN_AGENT_TOOLS = frozenset(
    {"approval.approve", "approval.reject", "approval.revise", "config.modify_secret", "code.write"}
)


def authorize_and_log_tool(
    db: Session,
    *,
    execution_id: int,
    agent_name: str,
    tool_name: str,
    user: User,
    args: dict[str, Any],
    request_id: str | None = None,
) -> ToolSpec:
    """Enforces Layer 1 (agent allowlist) + Layer 2 (user RBAC) and records ToolInvocation."""
    sanitized_args = sanitize_value(args)

    if tool_name in FORBIDDEN_AGENT_TOOLS or tool_name not in TOOL_REGISTRY:
        db.add(
            ToolInvocation(
                execution_id=execution_id,
                agent_name=agent_name,
                tool_name=tool_name,
                sanitized_args_json=sanitized_args,
                permission_passed=False,
                approval_required=False,
                execution_status="denied",
            )
        )
        log_audit_event(
            db,
            action="agent.tool_forbidden",
            resource_type="tool",
            resource_id=tool_name,
            outcome="denied",
            actor_id=user.id,
            actor_role=user.role.code,
            actor_agent=agent_name,
            request_id=request_id,
            details={"reason": "tool_forbidden_or_unregistered"},
            commit=False,
        )
        db.commit()
        raise ForbiddenError(f"Tool '{tool_name}' is strictly forbidden for AI agents")

    spec = TOOL_REGISTRY[tool_name]

    # Layer 1: Agent Least-Privilege Allowlist
    if agent_name not in spec.allowed_agents:
        db.add(
            ToolInvocation(
                execution_id=execution_id,
                agent_name=agent_name,
                tool_name=tool_name,
                sanitized_args_json=sanitized_args,
                permission_passed=False,
                approval_required=spec.requires_approval,
                execution_status="denied",
            )
        )
        log_audit_event(
            db,
            action="agent.cross_permission_blocked",
            resource_type="tool",
            resource_id=tool_name,
            outcome="denied",
            actor_id=user.id,
            actor_role=user.role.code,
            actor_agent=agent_name,
            request_id=request_id,
            details={"allowed_agents": sorted(spec.allowed_agents)},
            commit=False,
        )
        db.commit()
        raise ForbiddenError(f"Agent '{agent_name}' is not authorized to invoke tool '{tool_name}'")

    # Layer 2: User Backend RBAC Check (ticket:read_all satisfies ticket:read_own)
    user_ok = has_permission(db, user, spec.required_permission)
    if not user_ok and spec.required_permission == "ticket:read_own":
        user_ok = has_permission(db, user, "ticket:read_all")

    if not user_ok:
        db.add(
            ToolInvocation(
                execution_id=execution_id,
                agent_name=agent_name,
                tool_name=tool_name,
                sanitized_args_json=sanitized_args,
                permission_passed=False,
                approval_required=spec.requires_approval,
                execution_status="denied",
            )
        )
        log_audit_event(
            db,
            action="agent.user_rbac_denied",
            resource_type="tool",
            resource_id=tool_name,
            outcome="denied",
            actor_id=user.id,
            actor_role=user.role.code,
            actor_agent=agent_name,
            request_id=request_id,
            details={"required_permission": spec.required_permission},
            commit=False,
        )
        db.commit()
        raise ForbiddenError(f"User lacks permission '{spec.required_permission}' for tool '{tool_name}'")

    return spec


def record_tool_outcome(
    db: Session,
    *,
    execution_id: int,
    agent_name: str,
    tool_name: str,
    args: dict[str, Any],
    approval_required: bool,
    status: str,
    approval_request_id: int | None = None,
) -> ToolInvocation:
    inv = ToolInvocation(
        execution_id=execution_id,
        agent_name=agent_name,
        tool_name=tool_name,
        sanitized_args_json=sanitize_value(args),
        permission_passed=True,
        approval_required=approval_required,
        approval_request_id=approval_request_id,
        execution_status=status,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv
