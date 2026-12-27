"""Knowledge Base & ACL-Enforced RAG Search API (supports IT Operations Agent)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.core.security import sha256_hex
from app.models.kb import ROLE_ACL_RANK, KBChunk, KBDocument, allowed_role_codes_for
from app.models.user import User
from app.schemas.security import StrictSchema
from app.services.audit_service import log_audit_event
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/kb", tags=["kb"])


class KBCreateRequest(StrictSchema):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    file_name: str = Field(default="manual.md", max_length=200)
    content: str = Field(min_length=10, max_length=200000)
    min_role_code: str = Field(default="employee", max_length=50)
    department_scope: str = Field(default="All", max_length=100)


class KBDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    doc_uuid: str
    title: str
    category: str
    file_name: str
    min_role_code: str
    department_scope: str
    index_status: str
    chunk_count: int = 0
    created_at: datetime


class KBSearchRequest(StrictSchema):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class KBSearchResult(BaseModel):
    doc_uuid: str
    title: str
    category: str
    min_role_code: str
    chunk_index: int
    snippet: str


def _chunk_text(content: str, chunk_size: int = 500) -> list[str]:
    clean = content.strip()
    if not clean:
        return []
    return [clean[i : i + chunk_size] for i in range(0, len(clean), chunk_size)]


def search_kb_chunks_for_user(db: Session, *, user: User, query: str, top_k: int = 5) -> list[KBSearchResult]:
    """ACL-filtered RAG chunk retrieval (filters min_role_code + department in SQL BEFORE returning to LLM)."""
    allowed_roles = allowed_role_codes_for(user.role.code)
    stmt = (
        select(KBChunk)
        .options(joinedload(KBChunk.document))
        .where(KBChunk.min_role_code.in_(allowed_roles))
    )
    if user.role.code != "project_owner":
        stmt = stmt.where(
            or_(
                KBChunk.department_scope == "All",
                func.lower(KBChunk.department_scope) == user.department.lower(),
            )
        )
    rows = db.execute(stmt.order_by(KBChunk.id.asc()).limit(1000)).scalars().all()
    q_terms = [t for t in query.lower().split() if len(t) >= 2]

    scored: list[tuple[int, KBChunk]] = []
    for chunk in rows:
        haystack = f"{chunk.document.title} {chunk.document.category} {chunk.content_text}".lower()
        score = sum(1 for term in q_terms if term in haystack)
        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        KBSearchResult(
            doc_uuid=ch.document.doc_uuid,
            title=ch.document.title,
            category=ch.document.category,
            min_role_code=ch.min_role_code,
            chunk_index=ch.chunk_index,
            snippet=ch.content_text[:300],
        )
        for _, ch in scored[:top_k]
    ]


@router.get("/documents", response_model=list[KBDocumentResponse])
def list_documents(
    limit: int = Query(default=100, ge=1, le=200),
    user: User = Depends(require_permission("kb:read")),
    db: Session = Depends(get_db),
) -> list[KBDocumentResponse]:
    allowed_roles = allowed_role_codes_for(user.role.code)
    stmt = (
        select(KBDocument, func.count(KBChunk.id).label("chunk_count"))
        .outerjoin(KBChunk, KBChunk.document_id == KBDocument.id)
        .where(KBDocument.min_role_code.in_(allowed_roles))
    )
    if user.role.code != "project_owner":
        stmt = stmt.where(
            or_(
                KBDocument.department_scope == "All",
                func.lower(KBDocument.department_scope) == user.department.lower(),
            )
        )
    rows = db.execute(
        stmt.group_by(KBDocument.id).order_by(KBDocument.id.desc()).limit(limit)
    ).all()
    return [
        KBDocumentResponse(
            doc_uuid=doc.doc_uuid,
            title=doc.title,
            category=doc.category,
            file_name=doc.file_name,
            min_role_code=doc.min_role_code,
            department_scope=doc.department_scope,
            index_status=doc.index_status,
            chunk_count=int(chunk_count or 0),
            created_at=doc.created_at,
        )
        for doc, chunk_count in rows
    ]


@router.post("/documents", response_model=KBDocumentResponse, status_code=201)
def create_document(
    payload: KBCreateRequest,
    request: Request,
    actor: User = Depends(require_permission("kb:write")),
    db: Session = Depends(get_db),
) -> KBDocumentResponse:
    if payload.min_role_code not in ROLE_ACL_RANK:
        raise BadRequestError(f"Unknown min_role_code: {payload.min_role_code}")

    doc = KBDocument(
        doc_uuid=str(uuid.uuid4()),
        title=payload.title.strip(),
        category=payload.category.strip(),
        file_name=payload.file_name.strip(),
        file_sha256=sha256_hex(payload.content),
        min_role_code=payload.min_role_code,
        department_scope=payload.department_scope.strip(),
        index_status="indexed",
        uploaded_by_id=actor.id,
    )
    db.add(doc)
    db.flush()

    chunks = _chunk_text(payload.content)
    for idx, text in enumerate(chunks):
        db.add(
            KBChunk(
                document_id=doc.id,
                chroma_chunk_id=f"{doc.doc_uuid}:{idx}",
                chunk_index=idx,
                content_text=text,
                min_role_code=doc.min_role_code,
                department_scope=doc.department_scope,
            )
        )
    db.commit()
    db.refresh(doc)

    log_audit_event(
        db,
        action="kb.document_created",
        resource_type="kb_document",
        resource_id=doc.doc_uuid,
        outcome="success",
        actor_id=actor.id,
        actor_role=actor.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"min_role_code": doc.min_role_code, "chunk_count": len(chunks)},
    )
    return KBDocumentResponse(
        doc_uuid=doc.doc_uuid,
        title=doc.title,
        category=doc.category,
        file_name=doc.file_name,
        min_role_code=doc.min_role_code,
        department_scope=doc.department_scope,
        index_status=doc.index_status,
        chunk_count=len(chunks),
        created_at=doc.created_at,
    )


@router.post("/search", response_model=list[KBSearchResult])
def search_documents(
    payload: KBSearchRequest,
    user: User = Depends(require_permission("kb:read")),
    db: Session = Depends(get_db),
) -> list[KBSearchResult]:
    return search_kb_chunks_for_user(db, user=user, query=payload.query, top_k=payload.top_k)
