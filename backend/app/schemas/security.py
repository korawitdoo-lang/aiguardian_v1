"""Strict Pydantic v2 schemas for authentication, approvals, and audit logs."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Auth ---
class LoginRequest(StrictSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class UserProfileResponse(BaseModel):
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
    permissions: list[str]


class LoginResponse(BaseModel):
    user: UserProfileResponse | None = None
    csrf_token: str | None = None
    mfa_required: bool = False
    mfa_challenge_token: str | None = None


class MfaLoginRequest(StrictSchema):
    mfa_challenge_token: str = Field(min_length=20, max_length=512)
    code: str = Field(min_length=6, max_length=8, pattern=r"^\d+$")


class MfaSetupResponse(BaseModel):
    secret: str
    provisioning_uri: str


class MfaCodeRequest(StrictSchema):
    code: str = Field(min_length=6, max_length=8, pattern=r"^\d+$")


# --- Approvals ---
RiskLevel = Literal["Low", "Medium", "High", "Critical"]


class ApprovalCreateRequest(StrictSchema):
    requested_agent: str = Field(min_length=2, max_length=80)
    tool_name: str = Field(min_length=2, max_length=120)
    action_description: str = Field(min_length=3, max_length=2000)
    payload: dict[str, Any]
    rationale: str = Field(min_length=3, max_length=2000)
    risk_level: RiskLevel
    impact_summary: str = Field(min_length=3, max_length=2000)
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    ttl_hours: int | None = Field(default=None, ge=1, le=168)


class ApprovalApproveRequest(StrictSchema):
    expected_payload_sha256: str = Field(min_length=64, max_length=64)
    mfa_code: str | None = Field(default=None, max_length=8)
    note: str | None = Field(default=None, max_length=1000)


class ApprovalRejectRequest(StrictSchema):
    rejection_reason: str = Field(min_length=3, max_length=1000)


class ApprovalRevisionRequest(StrictSchema):
    note: str = Field(min_length=3, max_length=1000)


class ApprovalResubmitRequest(StrictSchema):
    new_payload: dict[str, Any]
    action_description: str | None = Field(default=None, max_length=2000)
    rationale: str | None = Field(default=None, max_length=2000)
    impact_summary: str | None = Field(default=None, max_length=2000)


class ApprovalHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    actor_agent: str | None
    from_status: str | None
    to_status: str
    note: str | None
    payload_sha256_snapshot: str
    created_at: datetime


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    approval_id: str
    request_id: str
    requested_by_id: int
    requested_agent: str
    tool_name: str
    action_description: str
    canonical_payload_json: str
    payload_sha256: str
    rationale: str
    risk_level: str
    impact_summary: str
    before_state_json: dict[str, Any] | None
    after_state_json: dict[str, Any] | None
    approval_status: str
    approved_by_id: int | None
    approval_date: datetime | None
    rejection_reason: str | None
    execution_result_json: dict[str, Any] | None
    expires_at: datetime
    created_at: datetime
    updated_at: datetime
    history: list[ApprovalHistoryResponse] = []


class ApprovalDecisionResponse(BaseModel):
    approval: ApprovalResponse
    execution_nonce: str | None = None


# --- Audit ---
class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_uuid: str
    actor_id: int | None
    actor_role: str | None
    actor_agent: str | None
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    request_id: str | None
    ip_address: str | None
    details_sanitized_json: dict[str, Any] | None
    prev_hash: str
    record_hash: str
    created_at: datetime


class AuditChainVerifyResponse(BaseModel):
    valid: bool
    checked: int
    broken_at_id: int | None
    reason: str | None
