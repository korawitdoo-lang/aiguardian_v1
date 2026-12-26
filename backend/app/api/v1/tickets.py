"""IT Helpdesk & Ticket Management API with object-level ACL."""

import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models.it_ops import ITTicket
from app.models.user import User
from app.schemas.core_ops import TicketCreateRequest, TicketResponse, TicketUpdateRequest
from app.services.audit_service import log_audit_event
from app.services.rbac_service import get_current_user, has_permission, require_permission

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=list[TicketResponse])
def list_tickets(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ITTicket]:
    can_read_all = has_permission(db, user, "ticket:read_all")
    can_read_own = has_permission(db, user, "ticket:read_own")
    if not (can_read_all or can_read_own):
        raise ForbiddenError("Insufficient permissions to view tickets")

    stmt = select(ITTicket).order_by(ITTicket.created_date.desc()).limit(limit)
    if not can_read_all:
        stmt = stmt.where(ITTicket.requester_id == user.id)
    if status:
        stmt = stmt.where(ITTicket.status == status)
    if priority:
        stmt = stmt.where(ITTicket.priority == priority)
    return list(db.execute(stmt).scalars().all())


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ITTicket:
    ticket = db.execute(select(ITTicket).where(ITTicket.ticket_id == ticket_id)).scalar_one_or_none()
    if ticket is None:
        raise NotFoundError("Ticket not found")

    if not has_permission(db, user, "ticket:read_all"):
        if not (has_permission(db, user, "ticket:read_own") and ticket.requester_id == user.id):
            raise ForbiddenError("You do not have permission to view this ticket")
    return ticket


@router.post("", response_model=TicketResponse, status_code=201)
def create_ticket(
    payload: TicketCreateRequest,
    request: Request,
    user: User = Depends(require_permission("ticket:create")),
    db: Session = Depends(get_db),
) -> ITTicket:
    ticket = ITTicket(
        ticket_id=f"TKT-{uuid.uuid4().hex[:8].upper()}",
        requester_id=user.id,
        department=payload.department.strip(),
        problem_category=payload.problem_category.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status="open",
        created_date=utcnow(),
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    log_audit_event(
        db,
        action="ticket.created",
        resource_type="it_ticket",
        resource_id=ticket.ticket_id,
        outcome="success",
        actor_id=user.id,
        actor_role=user.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"category": ticket.problem_category, "priority": ticket.priority},
    )
    return ticket


@router.patch("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: str,
    payload: TicketUpdateRequest,
    request: Request,
    user: User = Depends(require_permission("ticket:update")),
    db: Session = Depends(get_db),
) -> ITTicket:
    ticket = db.execute(select(ITTicket).where(ITTicket.ticket_id == ticket_id)).scalar_one_or_none()
    if ticket is None:
        raise NotFoundError("Ticket not found")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(ticket, field, value)
    if changes.get("status") in ("resolved", "closed") and ticket.closed_date is None:
        ticket.closed_date = utcnow()
    db.commit()
    db.refresh(ticket)

    log_audit_event(
        db,
        action="ticket.updated",
        resource_type="it_ticket",
        resource_id=ticket.ticket_id,
        outcome="success",
        actor_id=user.id,
        actor_role=user.role.code,
        request_id=getattr(request.state, "request_id", None),
        details={"status": ticket.status, "priority": ticket.priority},
    )
    return ticket
