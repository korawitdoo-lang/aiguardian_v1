"""Phase 7 knowledge base & RAG chunk tables with ACL metadata.

Revision ID: 0004_phase7_kb_rag
Revises: 0003_phase5_agentic_ai
Create Date: 2026-12-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase7_kb_rag"
down_revision: Union[str, None] = "0003_phase5_agentic_ai"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id_type() -> sa.types.TypeEngine:
    return sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "kb_documents",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("doc_uuid", sa.String(36), nullable=False, unique=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("file_name", sa.String(200), nullable=False, server_default="manual.md"),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("min_role_code", sa.String(50), nullable=False, server_default="employee"),
        sa.Column("department_scope", sa.String(100), nullable=False, server_default="All"),
        sa.Column("index_status", sa.String(30), nullable=False, server_default="indexed"),
        sa.Column("uploaded_by_id", _id_type(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_kb_documents_doc_uuid", "kb_documents", ["doc_uuid"])

    op.create_table(
        "kb_chunks_meta",
        sa.Column("id", _id_type(), primary_key=True, autoincrement=True),
        sa.Column("document_id", _id_type(), sa.ForeignKey("kb_documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chroma_chunk_id", sa.String(80), nullable=False, unique=True),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("min_role_code", sa.String(50), nullable=False, server_default="employee"),
        sa.Column("department_scope", sa.String(100), nullable=False, server_default="All"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_kb_chunks_document_id", "kb_chunks_meta", ["document_id"])
    op.create_index("ix_kb_chunks_acl", "kb_chunks_meta", ["min_role_code", "department_scope"])


def downgrade() -> None:
    op.drop_table("kb_chunks_meta")
    op.drop_table("kb_documents")
