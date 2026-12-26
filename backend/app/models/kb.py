"""Knowledge Base & RAG chunk models with mandatory ACL metadata."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, IdType
from app.core.security import utcnow

# Higher rank sees lower-rank documents; enforced strictly in Backend queries
ROLE_ACL_RANK: dict[str, int] = {
    "employee": 10,
    "it_technician": 20,
    "auditor": 30,
    "it_admin": 40,
    "security_admin": 45,
    "project_owner": 100,
}


def allowed_role_codes_for(user_role_code: str) -> list[str]:
    user_rank = ROLE_ACL_RANK.get(user_role_code, 0)
    return [code for code, rank in ROLE_ACL_RANK.items() if rank <= user_rank]


class KBDocument(Base):
    __tablename__ = "kb_documents"

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    doc_uuid: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    file_name: Mapped[str] = mapped_column(String(200), nullable=False, default="manual.md")
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    min_role_code: Mapped[str] = mapped_column(String(50), nullable=False, default="employee")
    department_scope: Mapped[str] = mapped_column(String(100), nullable=False, default="All")
    index_status: Mapped[str] = mapped_column(String(30), nullable=False, default="indexed")
    uploaded_by_id: Mapped[int | None] = mapped_column(
        IdType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    chunks: Mapped[list["KBChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="KBChunk.chunk_index.asc()"
    )


class KBChunk(Base):
    __tablename__ = "kb_chunks_meta"
    __table_args__ = (Index("ix_kb_chunks_acl", "min_role_code", "department_scope"),)

    id: Mapped[int] = mapped_column(IdType, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        IdType, ForeignKey("kb_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chroma_chunk_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    min_role_code: Mapped[str] = mapped_column(String(50), nullable=False, default="employee")
    department_scope: Mapped[str] = mapped_column(String(100), nullable=False, default="All")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    document: Mapped["KBDocument"] = relationship(back_populates="chunks")
