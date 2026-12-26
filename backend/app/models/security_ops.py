"""Security, Agent execution telemetry, and System Settings ORM models."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdType
from app.core.security import utcnow


class AuthorizedScanScope(Base):
    __tablename__ = "authorized_scan_scopes"

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    scope_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    scanner_type: Mapped[str] = mapped_column(String(30), nullable=False)  # nmap | owasp_zap
    target_cidr_or_domain: Mapped[str] = mapped_column(Text, nullable=False)
    exclusions: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approval_request_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    valid_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SecurityEvent(Base):
    __tablename__ = "security_events"
    __table_args__ = (
        Index("ix_security_risk_status_date", "risk_level", "security_status", "detection_date"),
    )

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    source: Mapped[str] = mapped_column(String(150), nullable=False)
    target: Mapped[str] = mapped_column(String(200), nullable=False)
    target_asset_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("it_assets.id", ondelete="SET NULL"), nullable=True
    )
    scan_scope_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("authorized_scan_scopes.id", ondelete="SET NULL"), nullable=True
    )
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)  # Critical | High | Medium | Low
    detection_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    scan_result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    security_status: Mapped[str] = mapped_column(String(30), nullable=False, default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class AgentExecution(Base):
    __tablename__ = "agent_executions"
    __table_args__ = (
        Index("ix_agent_exec_agent_status", "selected_agent", "status", "started_at"),
    )

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    execution_uuid: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    triggered_by_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    orchestrator_plan: Mapped[str] = mapped_column(Text, nullable=False, default="")
    selected_agent: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued")
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False, default="Low")
    summary_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    setting_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    setting_value_enc: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_by_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
