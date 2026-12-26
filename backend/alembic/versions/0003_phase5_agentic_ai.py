"""Phase 5 agentic AI tables: chat_sessions, chat_messages, tool_invocations.

Revision ID: 0003_phase5_agentic_ai
Revises: 0002_phase4_core_domain
Create Date: 2026-12-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase5_agentic_ai"
down_revision: Union[str, None] = "0002_phase4_core_domain"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id_type() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "chat_sessions",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("session_uuid", sa.String(36), nullable=False, unique=True),
        sa.Column("user_id", _id_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False, server_default="New Conversation"),
        sa.Column("language", sa.String(10), nullable=False, server_default="th"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chat_sessions_session_uuid", "chat_sessions", ["session_uuid"])
    op.create_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])

    op.create_table(
        "chat_messages",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("session_id", _id_type(), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_type", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("selected_agent", sa.String(80), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chat_messages_session_created", "chat_messages", ["session_id", "created_at"])

    op.create_table(
        "tool_invocations",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("execution_id", _id_type(), sa.ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_name", sa.String(80), nullable=False),
        sa.Column("tool_name", sa.String(120), nullable=False),
        sa.Column("sanitized_args_json", sa.JSON(), nullable=True),
        sa.Column("permission_passed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approval_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approval_request_id", _id_type(), sa.ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True),
        sa.Column("execution_status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("invoked_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_tool_invocations_exec_id", "tool_invocations", ["execution_id"])


def downgrade() -> None:
    op.drop_table("tool_invocations")
    op.drop_table("chat_messages")
    op.drop_table("chat_sessions")
