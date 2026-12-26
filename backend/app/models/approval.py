"""Human-in-the-Loop Approval models (all 8 states + SHA-256 payload binding)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, IdType
from app.core.security import utcnow

APPROVAL_STATUSES = (
    "Pending",
    "Approved",
    "Rejected",
    "Revision Required",
    "Executing",
    "Completed",
    "Failed",
    "Expired",
)

RISK_LEVELS = ("Low", "Medium", "High", "Critical")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (
        Index("ix_approval_status_risk_expires", "approval_status", "risk_level", "expires_at"),
    )

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    approval_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    requested_by_id: Mapped[int] = mapped_column(
        IdType, ForeignKey("users.id"), nullable=False, index=True
    )
    requested_agent: Mapped[str] = mapped_column(String(80), nullable=False)
    tool_name: Mapped[str] = mapped_column(String(120), nullable=False)
    action_description: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    approval_nonce_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    nonce_consumed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    impact_summary: Mapped[str] = mapped_column(Text, nullable=False)
    before_state_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_state_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Pending")
    approved_by_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id"), nullable=True
    )
    approval_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    history: Mapped[list["ApprovalHistory"]] = relationship(
        back_populates="approval_request",
        cascade="all, delete-orphan",
        order_by="ApprovalHistory.id.asc()",
    )


class ApprovalHistory(Base):
    __tablename__ = "approval_history"

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    approval_request_id: Mapped[int] = mapped_column(
        IdType, ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_agent: Mapped[str | None] = mapped_column(String(80), nullable=True)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_sha256_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    approval_request: Mapped["ApprovalRequest"] = relationship(back_populates="history")
