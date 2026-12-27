"""IT & Security Reports API with Formula-Injection-safe CSV export."""

import csv
import io
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.it_ops import ITAsset, ITTicket
from app.models.security_ops import SecurityEvent
from app.models.user import User
from app.services.rbac_service import require_permission

router = APIRouter(prefix="/reports", tags=["reports"])

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_spreadsheet_cell(value: Any) -> str:
    """Neutralizes CSV / Excel Formula Injection attacks."""
    text = "" if value is None else str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return f"'{text}"
    return text


@router.get("/it")
def it_operations_report(
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    assets_total = int(db.execute(select(func.count(ITAsset.id))).scalar_one())
    tickets_total = int(db.execute(select(func.count(ITTicket.id))).scalar_one())
    tickets_open = int(
        db.execute(select(func.count(ITTicket.id)).where(ITTicket.status.in_(["open", "in_progress"]))).scalar_one()
    )
    tickets_resolved = int(
        db.execute(select(func.count(ITTicket.id)).where(ITTicket.status.in_(["resolved", "closed"]))).scalar_one()
    )
    return {
        "report_type": "it_operations",
        "assets_total": assets_total,
        "tickets_total": tickets_total,
        "tickets_open": tickets_open,
        "tickets_resolved": tickets_resolved,
    }


@router.get("/security")
def security_report(
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    counts = {
        lvl: int(db.execute(select(func.count(SecurityEvent.id)).where(SecurityEvent.risk_level == lvl)).scalar_one())
        for lvl in ("Critical", "High", "Medium", "Low")
    }
    return {
        "report_type": "security",
        "total_events": sum(counts.values()),
        "by_risk_level": counts,
    }


@router.get("/export")
def export_report_csv(
    report_type: Literal["tickets", "assets", "security"] = Query(default="tickets"),
    max_rows: int = Query(default=10000, ge=1, le=50000),
    _: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    def _row_to_csv(values: tuple[Any, ...]) -> str:
        buf = io.StringIO()
        csv.writer(buf).writerow([sanitize_spreadsheet_cell(x) for x in values])
        return buf.getvalue()

    def _stream():
        yield "\ufeff"
        if report_type == "assets":
            yield _row_to_csv(("asset_id", "asset_name", "asset_type", "serial_number", "ip_address", "department", "status"))
            stmt = select(ITAsset).order_by(ITAsset.id.asc()).limit(max_rows).execution_options(yield_per=500)
            for a in db.execute(stmt).scalars():
                yield _row_to_csv((a.asset_id, a.asset_name, a.asset_type, a.serial_number, a.ip_address, a.department, a.asset_status))
        elif report_type == "security":
            yield _row_to_csv(("event_id", "event_type", "source", "target", "risk_level", "status", "recommended_action"))
            stmt = select(SecurityEvent).order_by(SecurityEvent.id.asc()).limit(max_rows).execution_options(yield_per=500)
            for e in db.execute(stmt).scalars():
                yield _row_to_csv((e.event_id, e.event_type, e.source, e.target, e.risk_level, e.security_status, e.recommended_action))
        else:
            yield _row_to_csv(("ticket_id", "department", "category", "priority", "status", "description"))
            stmt = select(ITTicket).order_by(ITTicket.id.asc()).limit(max_rows).execution_options(yield_per=500)
            for t in db.execute(stmt).scalars():
                yield _row_to_csv((t.ticket_id, t.department, t.problem_category, t.priority, t.status, t.description))

    filename = f"std_guardian_{report_type}_report.csv"
    return StreamingResponse(
        _stream(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
