"""Append-only Audit Log service with SHA-256 hash chaining & redaction."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging_redaction import sanitize_value
from app.core.security import canonicalize_payload, sha256_hex, utcnow
from app.models.audit import AuditLog

GENESIS_HASH = "0" * 64


def _compute_record_hash(
    prev_hash: str,
    event_uuid: str,
    actor_id: int | None,
    actor_role: str | None,
    actor_agent: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    outcome: str,
    details_sanitized: dict[str, Any] | None,
    created_at_iso: str,
) -> str:
    body = canonicalize_payload(
        {
            "prev_hash": prev_hash,
            "event_uuid": event_uuid,
            "actor_id": actor_id,
            "actor_role": actor_role,
            "actor_agent": actor_agent,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "outcome": outcome,
            "details": details_sanitized or {},
            "created_at": created_at_iso,
        }
    )
    return sha256_hex(body)


def log_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    outcome: str,
    actor_id: int | None = None,
    actor_role: str | None = None,
    actor_agent: str | None = None,
    resource_id: str | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditLog:
    last_row = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).scalar_one_or_none()
    prev_hash = last_row.record_hash if last_row else GENESIS_HASH

    now = utcnow()
    event_uuid = str(uuid.uuid4())
    sanitized_details = sanitize_value(details) if details else None

    record_hash = _compute_record_hash(
        prev_hash=prev_hash,
        event_uuid=event_uuid,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_agent=actor_agent,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        details_sanitized=sanitized_details,
        created_at_iso=now.isoformat(),
    )

    entry = AuditLog(
        event_uuid=event_uuid,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_agent=actor_agent,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        request_id=request_id,
        ip_address=ip_address,
        details_sanitized_json=sanitized_details,
        prev_hash=prev_hash,
        record_hash=record_hash,
        created_at=now,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry


def verify_audit_chain(db: Session) -> dict[str, Any]:
    rows = db.execute(select(AuditLog).order_by(AuditLog.id.asc())).scalars().all()
    expected_prev = GENESIS_HASH
    for row in rows:
        if row.prev_hash != expected_prev:
            return {"valid": False, "checked": len(rows), "broken_at_id": row.id, "reason": "prev_hash_mismatch"}
        recomputed = _compute_record_hash(
            prev_hash=row.prev_hash,
            event_uuid=row.event_uuid,
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            actor_agent=row.actor_agent,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            outcome=row.outcome,
            details_sanitized=row.details_sanitized_json,
            created_at_iso=row.created_at.isoformat(),
        )
        if recomputed != row.record_hash:
            return {"valid": False, "checked": len(rows), "broken_at_id": row.id, "reason": "record_hash_mismatch"}
        expected_prev = row.record_hash
    return {"valid": True, "checked": len(rows), "broken_at_id": None, "reason": None}
