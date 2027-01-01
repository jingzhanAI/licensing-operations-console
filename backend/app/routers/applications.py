from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import service, workflow
from app.auth import CurrentUser, require_roles
from app.db import get_db
from app.models import Applicant, Application, AuditEvent, License, LicenseType, User
from app.pagination import paginate
from app.routers.params import Cursor, PageSize, Search, like
from app.schemas import (
    ActionIn,
    ApplicationDetailOut,
    ApplicationOut,
    ChecksIn,
    LicenseTypeOut,
    NewApplicationIn,
    Page,
    StatusCount,
)
from app.service import Actor

router = APIRouter(tags=["applications"])
Db = Annotated[Session, Depends(get_db)]
Intake = Annotated[User, Depends(require_roles(workflow.INTAKE, workflow.SUPERVISOR))]


def actor_of(user: User) -> Actor:
    return Actor(user.username, user.role)


def detail(db: Session, application: Application, user: User) -> dict:
    """The record plus everything the screen needs: history and permitted actions."""
    license_ = db.get(License, application.license_id) if application.license_id else None
    history = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.entity_type == "APPLICATION",
            AuditEvent.entity_id == application.application_id,
        )
        .order_by(AuditEvent.event_id.desc())
    ).all()
    editable = (
        [name for name, roles in workflow.CHECK_ROLES.items() if user.role in roles]
        if application.status in workflow.EDITABLE_STATUSES
        else []
    )
    config = application.license_type
    return {
        **{
            name: getattr(application, name)
            for name in (
                "application_id",
                "number",
                "kind",
                "status",
                "submitted_on",
                "assigned_to",
                "applicant",
                "license_type",
                "license_id",
                "fee_paid",
                "education_hours",
                "background_check",
                "recommended_by",
                "version",
            )
        },
        "license_number": license_.number if license_ else None,
        "required_hours": (
            config.renewal_hours if application.kind == "RENEWAL" else config.required_hours
        ),
        "actions": service.available_actions(application, actor_of(user)),
        "editable_checks": editable,
        "history": history,
    }


@router.get("/license-types", response_model=list[LicenseTypeOut])
def list_license_types(db: Db):
    return db.scalars(select(LicenseType).order_by(LicenseType.name)).all()


@router.get("/applications", response_model=Page[ApplicationOut])
def list_applications(
    db: Db,
    status: Annotated[list[str] | None, Query()] = None,
    q: Search = None,
    page_size: PageSize = 25,
    cursor: Cursor = None,
):
    """Oldest first, so the longest-waiting applicants are at the top."""
    stmt = select(Application).join(Application.applicant)
    if status:
        stmt = stmt.where(Application.status.in_(status))
    if q:
        name = Applicant.first_name + " " + Applicant.last_name
        digits = q.upper().removeprefix("APP-").lstrip("0")
        conditions = [name.ilike(like(q), escape="\\")]
        if digits.isdecimal() and len(digits) < 10:
            conditions.append(Application.application_id == int(digits))
        stmt = stmt.where(or_(*conditions))
    stmt = stmt.order_by(Application.submitted_on, Application.application_id)
    return paginate(db, stmt, ApplicationOut, page_size, cursor)


@router.get("/applications/summary", response_model=list[StatusCount])
def summarize(db: Db):
    rows = db.execute(select(Application.status, func.count()).group_by(Application.status)).all()
    return [StatusCount(status=name, count=count) for name, count in rows]


@router.post(
    "/applications", response_model=ApplicationDetailOut, status_code=status.HTTP_201_CREATED
)
def create_application(body: NewApplicationIn, db: Db, user: Intake):
    application = service.submit_new(db, actor_of(user), now=datetime.now(UTC), **body.model_dump())
    return detail(db, application, user)


@router.get("/applications/{application_id}", response_model=ApplicationDetailOut)
def get_application(application_id: int, db: Db, user: CurrentUser):
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    return detail(db, application, user)


@router.post("/applications/{application_id}/checks", response_model=ApplicationDetailOut)
def update_checks(application_id: int, body: ChecksIn, db: Db, user: CurrentUser):
    values = body.model_dump(exclude={"version"}, exclude_none=True)
    application = service.update_checks(
        db, actor_of(user), application_id, body.version, values, datetime.now(UTC)
    )
    return detail(db, application, user)


@router.post("/applications/{application_id}/actions", response_model=ApplicationDetailOut)
def perform_action(application_id: int, body: ActionIn, db: Db, user: CurrentUser):
    application = service.perform_action(
        db,
        actor_of(user),
        application_id,
        body.action,
        body.version,
        body.comment,
        datetime.now(UTC),
    )
    return detail(db, application, user)


@router.post(
    "/licenses/{license_id}/renewals",
    response_model=ApplicationDetailOut,
    status_code=status.HTTP_201_CREATED,
)
def start_renewal(license_id: int, db: Db, user: Intake):
    application = service.submit_renewal(db, actor_of(user), license_id, datetime.now(UTC))
    return detail(db, application, user)
