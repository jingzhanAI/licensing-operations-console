"""Licenses, notifications, the audit log, the renewal batch, and SQL reports."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app import service, workflow
from app.auth import require_roles
from app.db import get_db
from app.models import Applicant, AuditEvent, License, Notification
from app.pagination import decode_cursor, encode_cursor, paginate
from app.routers.params import Cursor, PageSize, Search, like
from app.schemas import AuditEventOut, BatchResultOut, LicenseOut, NotificationOut, Page

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
supervisor_only = [Depends(require_roles(workflow.SUPERVISOR))]

REPORTS_DIR = Path(__file__).resolve().parents[2] / "reports" / "postgresql"


@router.get("/licenses", response_model=Page[LicenseOut], tags=["licenses"])
def list_licenses(
    db: Db,
    status: Annotated[list[str] | None, Query()] = None,
    expiring_within: Annotated[int | None, Query(ge=0, le=730, alias="expiringWithin")] = None,
    q: Search = None,
    page_size: PageSize = 25,
    cursor: Cursor = None,
):
    """Soonest expiry first."""
    today = service.agency_day(datetime.now(UTC))
    stmt = select(License).join(License.applicant)
    if status:
        stmt = stmt.where(License.status.in_(status))
    if expiring_within is not None:
        stmt = stmt.where(
            License.status == workflow.ACTIVE,
            License.expires_on >= today,
            License.expires_on <= today + timedelta(days=expiring_within),
        )
    if q:
        name = Applicant.first_name + " " + Applicant.last_name
        conditions = [name.ilike(like(q), escape="\\")]
        digits = q.rpartition("-")[2].lstrip("0")
        if digits.isdecimal() and len(digits) < 10:
            conditions.append(License.license_id == int(digits))
        stmt = stmt.where(or_(*conditions))

    offset = decode_cursor(cursor)
    stmt = stmt.order_by(License.expires_on, License.license_id)
    rows = db.scalars(stmt.offset(offset).limit(page_size + 1)).all()
    return Page[LicenseOut](
        items=[
            LicenseOut(
                license_id=row.license_id,
                number=row.number,
                status=row.status,
                issued_on=row.issued_on,
                expires_on=row.expires_on,
                applicant=row.applicant,
                license_type=row.license_type,
                renewal_block=service.renewal_block(row, today),
            )
            for row in rows[:page_size]
        ],
        next_cursor=encode_cursor(offset + page_size) if len(rows) > page_size else None,
    )


@router.get("/notifications", response_model=Page[NotificationOut], tags=["notifications"])
def list_notifications(db: Db, page_size: PageSize = 25, cursor: Cursor = None):
    """Newest first."""
    stmt = select(Notification).order_by(
        Notification.created_at.desc(), Notification.notification_id.desc()
    )
    return paginate(db, stmt, NotificationOut, page_size, cursor)


@router.get(
    "/audit-events",
    response_model=Page[AuditEventOut],
    dependencies=supervisor_only,
    tags=["audit"],
)
def list_audit_events(db: Db, page_size: PageSize = 25, cursor: Cursor = None):
    """Newest first."""
    stmt = select(AuditEvent).order_by(AuditEvent.occurred_at.desc(), AuditEvent.event_id.desc())
    return paginate(db, stmt, AuditEventOut, page_size, cursor)


@router.post(
    "/batch/renewals", response_model=BatchResultOut, dependencies=supervisor_only, tags=["batch"]
)
def run_batch(db: Db):
    """The same job as `python -m app.batch`, for running it on demand."""
    return service.run_renewal_batch(db)


@router.get("/reports/{name}", dependencies=supervisor_only, tags=["reports"])
def run_report(
    name: Literal["pipeline_aging", "time_in_status", "expirations_by_month"], db: Db
) -> list[dict[str, Any]]:
    """Run one of the hand-written SQL files in reports/postgresql."""
    sql = (REPORTS_DIR / f"{name}.sql").read_text(encoding="utf-8")
    return [dict(row) for row in db.execute(text(sql)).mappings()]
