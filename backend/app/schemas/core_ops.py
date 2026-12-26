"""Strict Pydantic v2 schemas for Users, Roles, IT Assets, Tickets, Dashboard, and Settings."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.security import StrictSchema

AccountStatus = Literal["active", "inactive", "locked", "pending"]
AssetStatus = Literal["active", "in_maintenance", "retired", "lost", "disposed"]
TicketPriority = Literal["low", "medium", "high", "critical"]
TicketStatus = Literal["open", "in_progress", "pending_user", "resolved", "closed"]


# --- Users & Roles ---
class UserCreateRequest(StrictSchema):
    employee_id: str = Field(min_length=2, max_length=50)
    employee_name: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=1, max_length=100)
    position: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=256)
    role_code: str = Field(min_length=2, max_length=50)


class UserUpdateRequest(StrictSchema):
    employee_name: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=1, max_length=100)
    position: str | None = Field(default=None, min_length=1, max_length=100)
    role_code: str | None = Field(default=None, min_length=2, max_length=50)
    account_status: AccountStatus | None = None


class UserAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: str
    employee_name: str
    department: str
    position: str
    email: str
    role_code: str
    account_status: str
    mfa_enabled: bool
    last_login_at: datetime | None
    created_at: datetime


class RoleSummaryResponse(BaseModel):
    code: str
    name: str
    description: str | None
    is_system: bool
    permissions: list[str]
    user_count: int


# --- IT Assets & QR ---
class AssetCreateRequest(StrictSchema):
    asset_id: str | None = Field(default=None, max_length=40)
    asset_name: str = Field(min_length=2, max_length=150)
    asset_type: str = Field(min_length=2, max_length=80)
    brand: str = Field(default="", max_length=80)
    model: str = Field(default="", max_length=100)
    serial_number: str = Field(min_length=2, max_length=120)
    ip_address: str | None = Field(default=None, max_length=45)
    mac_address: str | None = Field(default=None, max_length=32)
    department: str = Field(min_length=1, max_length=100)
    responsible_employee_id: int | None = None
    asset_status: AssetStatus = "active"
    qr_code: str | None = Field(default=None, max_length=100)


class AssetUpdateRequest(StrictSchema):
    asset_name: str | None = Field(default=None, min_length=2, max_length=150)
    asset_type: str | None = Field(default=None, min_length=2, max_length=80)
    brand: str | None = Field(default=None, max_length=80)
    model: str | None = Field(default=None, max_length=100)
    ip_address: str | None = Field(default=None, max_length=45)
    mac_address: str | None = Field(default=None, max_length=32)
    department: str | None = Field(default=None, max_length=100)
    responsible_employee_id: int | None = None
    asset_status: AssetStatus | None = None


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: str
    asset_name: str
    asset_type: str
    brand: str
    model: str
    serial_number: str
    ip_address: str | None
    mac_address: str | None
    department: str
    responsible_employee_id: int | None
    asset_status: str
    qr_code: str
    created_at: datetime
    updated_at: datetime


class QrLookupRequest(StrictSchema):
    code: str = Field(min_length=2, max_length=100)


# --- IT Tickets ---
class TicketCreateRequest(StrictSchema):
    department: str = Field(min_length=1, max_length=100)
    problem_category: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=5, max_length=4000)
    priority: TicketPriority = "medium"


class TicketUpdateRequest(StrictSchema):
    priority: TicketPriority | None = None
    assigned_technician_id: int | None = None
    status: TicketStatus | None = None
    resolution: str | None = Field(default=None, max_length=4000)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: str
    requester_id: int
    department: str
    problem_category: str
    description: str
    priority: str
    assigned_technician_id: int | None
    status: str
    resolution: str | None
    created_date: datetime
    closed_date: datetime | None
    updated_at: datetime


# --- Dashboard (10 real DB KPIs) ---
class DashboardSummaryResponse(BaseModel):
    total_it_assets: int
    open_tickets: int
    resolved_tickets: int
    security_alerts: int
    critical_vulnerabilities: int
    active_agents: int
    pending_approvals: int
    completed_agent_tasks: int
    failed_agent_tasks: int
    system_health: str
    database_status: str
    environment: str


class RiskDistributionItem(BaseModel):
    name: str
    value: int


class DashboardChartsResponse(BaseModel):
    security_risk_distribution: list[RiskDistributionItem]
    ticket_status_breakdown: list[RiskDistributionItem]


# --- System Settings ---
class SettingResponse(BaseModel):
    setting_key: str
    value: str
    is_secret: bool
    is_configured: bool
    description: str | None
    updated_at: datetime


class SettingUpdateRequest(StrictSchema):
    value: str = Field(max_length=2000)
    is_secret: bool = False
    description: str | None = Field(default=None, max_length=255)
