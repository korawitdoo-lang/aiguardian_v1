"""Phase 4 core domain tables: assets, tickets, scan scopes, security events, agent executions, settings.

Revision ID: 0002_phase4_core_domain
Revises: 0001_phase2_security
Create Date: 2026-12-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase4_core_domain"
down_revision: Union[str, None] = "0001_phase2_security"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id_type() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "it_assets",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("asset_id", sa.String(40), nullable=False, unique=True),
        sa.Column("asset_name", sa.String(150), nullable=False),
        sa.Column("asset_type", sa.String(80), nullable=False),
        sa.Column("brand", sa.String(80), nullable=False, server_default=""),
        sa.Column("model", sa.String(100), nullable=False, server_default=""),
        sa.Column("serial_number", sa.String(120), nullable=False, unique=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("mac_address", sa.String(32), nullable=True),
        sa.Column("department", sa.String(100), nullable=False, server_default="IT"),
        sa.Column("responsible_employee_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("asset_status", sa.String(30), nullable=False, server_default="active"),
        sa.Column("qr_code", sa.String(100), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_it_assets_asset_id", "it_assets", ["asset_id"])
    op.create_index("ix_it_assets_serial_number", "it_assets", ["serial_number"])
    op.create_index("ix_it_assets_qr_code", "it_assets", ["qr_code"])
    op.create_index("ix_it_assets_responsible", "it_assets", ["responsible_employee_id"])

    op.create_table(
        "it_tickets",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("ticket_id", sa.String(40), nullable=False, unique=True),
        sa.Column("requester_id", _id_type(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("department", sa.String(100), nullable=False),
        sa.Column("problem_category", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("assigned_technician_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="open"),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.Column("created_date", sa.DateTime(), nullable=False),
        sa.Column("closed_date", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_it_tickets_ticket_id", "it_tickets", ["ticket_id"])
    op.create_index("ix_tickets_status_created", "it_tickets", ["status", "created_date"])
    op.create_index("ix_tickets_requester_status", "it_tickets", ["requester_id", "status"])

    op.create_table(
        "authorized_scan_scopes",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("scope_name", sa.String(120), nullable=False, unique=True),
        sa.Column("scanner_type", sa.String(30), nullable=False),
        sa.Column("target_cidr_or_domain", sa.Text(), nullable=False),
        sa.Column("exclusions", sa.Text(), nullable=True),
        sa.Column("approved_by_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approval_request_id", _id_type(), sa.ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("valid_from", sa.DateTime(), nullable=False),
        sa.Column("valid_until", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "security_events",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(40), nullable=False, unique=True),
        sa.Column("event_type", sa.String(120), nullable=False),
        sa.Column("source", sa.String(150), nullable=False),
        sa.Column("target", sa.String(200), nullable=False),
        sa.Column("target_asset_id", _id_type(), sa.ForeignKey("it_assets.id", ondelete="SET NULL"), nullable=True),
        sa.Column("scan_scope_id", _id_type(), sa.ForeignKey("authorized_scan_scopes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("detection_date", sa.DateTime(), nullable=False),
        sa.Column("scan_result_json", sa.JSON(), nullable=True),
        sa.Column("recommended_action", sa.Text(), nullable=False, server_default=""),
        sa.Column("security_status", sa.String(30), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_security_events_event_id", "security_events", ["event_id"])
    op.create_index("ix_security_risk_status_date", "security_events", ["risk_level", "security_status", "detection_date"])

    op.create_table(
        "agent_executions",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("execution_uuid", sa.String(36), nullable=False, unique=True),
        sa.Column("triggered_by_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("orchestrator_plan", sa.Text(), nullable=False, server_default=""),
        sa.Column("selected_agent", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="queued"),
        sa.Column("risk_level", sa.String(20), nullable=False, server_default="Low"),
        sa.Column("summary_output", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_agent_exec_agent_status", "agent_executions", ["selected_agent", "status", "started_at"])

    op.create_table(
        "system_settings",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("setting_key", sa.String(120), nullable=False, unique=True),
        sa.Column("setting_value_enc", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_secret", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("updated_by_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_system_settings_key", "system_settings", ["setting_key"])


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_table("agent_executions")
    op.drop_table("security_events")
    op.drop_table("authorized_scan_scopes")
    op.drop_table("it_tickets")
    op.drop_table("it_assets")
