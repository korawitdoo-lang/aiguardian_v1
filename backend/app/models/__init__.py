"""SQLAlchemy ORM model exports for Alembic metadata discovery."""

from app.core.database import Base
from app.models.approval import APPROVAL_STATUSES, RISK_LEVELS, ApprovalHistory, ApprovalRequest
from app.models.audit import AuditLog
from app.models.chat import ChatMessage, ChatSession, ToolInvocation
from app.models.it_ops import ASSET_STATUSES, TICKET_PRIORITIES, TICKET_STATUSES, ITAsset, ITTicket
from app.models.kb import KBChunk, KBDocument, ROLE_ACL_RANK, allowed_role_codes_for
from app.models.rbac import Permission, Role, RolePermission
from app.models.security_ops import AgentExecution, AuthorizedScanScope, SecurityEvent, SystemSetting
from app.models.user import User, UserSession

__all__ = [
    "Base",
    "Role",
    "Permission",
    "RolePermission",
    "User",
    "UserSession",
    "AuditLog",
    "ChatSession",
    "ChatMessage",
    "ToolInvocation",
    "ApprovalRequest",
    "ApprovalHistory",
    "ITAsset",
    "ITTicket",
    "KBDocument",
    "KBChunk",
    "ROLE_ACL_RANK",
    "allowed_role_codes_for",
    "AuthorizedScanScope",
    "SecurityEvent",
    "AgentExecution",
    "SystemSetting",
    "APPROVAL_STATUSES",
    "RISK_LEVELS",
    "ASSET_STATUSES",
    "TICKET_PRIORITIES",
    "TICKET_STATUSES",
]
