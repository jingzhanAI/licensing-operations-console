"""Every write to applications and licenses goes through this module.

Each public function does the whole change in one transaction: check, update, audit
event, and notifications. Either all of it is saved or none of it is.
"""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import workflow
from app.config import settings
from app.models import Applicant, Application, AuditEvent, License, LicenseType, Notification
from app.scripting import run_script


@dataclass(frozen=True)
class Actor:
    username: str
    role: str


BATCH = Actor("renewal-batch", "system")


class ServiceError(Exception):
    """A change that was refused. `status` is the HTTP status the API returns."""

    def __init__(self, status: int, *messages: str):
        super().__init__(" ".join(messages))
        self.status = status
        self.messages = list(messages)


# --- Helpers ------------------------------------------------------------------------


def agency_day(now: datetime) -> date:
    """The calendar day at the agency. At 7 p.m. in Texas it is already tomorrow in UTC."""
    return now.astimezone(ZoneInfo(settings.agency_timezone)).date()


def add_months(day: date, months: int) -> date:
    """Same day of the month, or the last day when that month is shorter."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return date(year, month + 1, min(day.day, last))


def _audit(
    db: Session,
    actor: Actor,
    action: str,
    entity: Application | License,
    now: datetime,
    from_status: str | None = None,
    comment: str | None = None,
    changes: dict | None = None,
) -> None:
    is_application = isinstance(entity, Application)
    db.add(
        AuditEvent(
            occurred_at=now,
            actor=actor.username,
            actor_role=actor.role,
            action=action,
            entity_type="APPLICATION" if is_application else "LICENSE",
            entity_id=entity.application_id if is_application else entity.license_id,
            entity_number=entity.number,
            from_status=from_status,
            to_status=entity.status,
            comment=comment or None,
            changes=changes,
        )
    )


def _queue_once(db: Session, now: datetime, **values) -> bool:
    """Insert a notification unless its dedupe_key already exists. True if inserted."""
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    statement = (
        dialect.insert(Notification)
        .values(created_at=now, status="QUEUED", **values)
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
        .returning(Notification.notification_id)
    )
    return db.execute(statement).scalar() is not None


def _required_hours(application: Application) -> int:
    config = application.license_type
    return config.renewal_hours if application.kind == "RENEWAL" else config.required_hours


def _check_action(
    application: Application, action: str, actor: Actor, comment: str, preview: bool
) -> dict:
    return run_script(
        "ApplicationActionBefore",
        {
            "action": action,
            "actor": actor.username,
            "comment": comment,
            "preview": preview,
            "application": {
                "kind": application.kind,
                "feePaid": application.fee_paid,
                "educationHours": application.education_hours,
                "requiredHours": _required_hours(application),
                "backgroundCheck": application.background_check,
                "recommendedBy": application.recommended_by,
            },
        },
    )


def _notify(
    db: Session,
    application: Application,
    action: str,
    comment: str,
    now: datetime,
    license_: License | None = None,
) -> None:
    result = run_script(
        "ApplicationActionAfter",
        {
            "action": action,
            "comment": comment,
            "application": {
                "number": application.number,
                "kind": application.kind,
                "typeName": application.license_type.name,
                "firstName": application.applicant.first_name,
            },
            "license": license_
            and {"number": license_.number, "expiresOn": license_.expires_on.isoformat()},
        },
    )
    for index, message in enumerate(result["notifications"]):
        _queue_once(
            db,
            now,
            applicant_id=application.applicant_id,
            dedupe_key=f"application:{application.application_id}:{application.version}:{index}",
            **message,
        )


def _locked(db: Session, application_id: int, expected_version: int) -> Application:
    """Load the application for update and make sure the caller saw the latest version."""
    application = db.scalar(
        select(Application)
        .where(Application.application_id == application_id)
        .with_for_update(of=Application)
        .execution_options(populate_existing=True)
    )
    if application is None:
        raise ServiceError(404, "Application not found.")
    if application.version != expected_version:
        raise ServiceError(409, "Someone else changed this application. Reload it and try again.")
    return application


# --- Submitting ----------------------------------------------------------------------


def submit_new(
    db: Session,
    actor: Actor,
    *,
    type_code: str,
    first_name: str,
    last_name: str,
    email: str,
    now: datetime,
) -> Application:
    if db.get(LicenseType, type_code) is None:
        raise ServiceError(422, "Unknown license type.")
    applicant = Applicant(first_name=first_name, last_name=last_name, email=email)
    db.add(applicant)
    db.flush()
    return _submit(
        db,
        actor,
        now,
        kind="NEW",
        applicant_id=applicant.applicant_id,
        type_code=type_code,
        license_id=None,
    )


def submit_renewal(db: Session, actor: Actor, license_id: int, now: datetime) -> Application:
    license_ = db.get(License, license_id)
    if license_ is None:
        raise ServiceError(404, "License not found.")
    reason = renewal_block(license_, agency_day(now))
    if reason:
        raise ServiceError(422, reason)
    try:
        return _submit(
            db,
            actor,
            now,
            kind="RENEWAL",
            applicant_id=license_.applicant_id,
            type_code=license_.type_code,
            license_id=license_id,
        )
    except IntegrityError:
        # The partial unique index is the guarantee, even when two people click at once.
        db.rollback()
        raise ServiceError(409, "A renewal for this license is already in progress.") from None


def renewal_block(license_: License, today: date) -> str | None:
    """Why this license cannot be renewed today, or None if it can."""
    if license_.status == workflow.SUSPENDED:
        return "A suspended license cannot be renewed."
    if today < license_.expires_on - timedelta(days=workflow.RENEWAL_OPENS_DAYS):
        return f"Renewal opens {workflow.RENEWAL_OPENS_DAYS} days before the license expires."
    if today > license_.expires_on + timedelta(days=workflow.LATE_RENEWAL_DAYS):
        return (
            f"The license expired more than {workflow.LATE_RENEWAL_DAYS} days ago; "
            "a new application is needed."
        )
    return None


def _submit(db: Session, actor: Actor, now: datetime, **values) -> Application:
    application = Application(
        status=workflow.SUBMITTED,
        submitted_on=agency_day(now),
        fee_paid=False,
        education_hours=0,
        background_check="PENDING",
        version=1,
        **values,
    )
    db.add(application)
    db.flush()
    _audit(db, actor, "submit", application, now)
    _notify(db, application, "submit", "", now)
    db.commit()
    return application


# --- Reviewing -----------------------------------------------------------------------


def update_checks(
    db: Session,
    actor: Actor,
    application_id: int,
    expected_version: int,
    values: dict,
    now: datetime,
) -> Application:
    application = _locked(db, application_id, expected_version)
    for field in values:
        if actor.role not in workflow.CHECK_ROLES[field]:
            raise ServiceError(403, f"Your role cannot record {field.replace('_', ' ')}.")
    if application.status not in workflow.EDITABLE_STATUSES:
        raise ServiceError(409, "Checks can no longer be changed at this stage.")

    changes = {
        field: [getattr(application, field), value]
        for field, value in values.items()
        if getattr(application, field) != value
    }
    if changes:
        for field, (_, value) in changes.items():
            setattr(application, field, value)
        application.version += 1
        _audit(
            db,
            actor,
            "update_checks",
            application,
            now,
            from_status=application.status,
            changes=changes,
        )
    db.commit()
    return application


def available_actions(application: Application, actor: Actor) -> list[dict]:
    """Actions for this role and status, each with the reasons it is blocked, if any."""
    result = []
    for name in workflow.actions_for(application.status, actor.role):
        check = _check_action(application, name, actor, "", preview=True)
        result.append(
            {
                "action": name,
                "label": workflow.ACTIONS[name].label,
                "comment_required": check["commentRequired"],
                "blockers": check["messages"],
            }
        )
    return result


def perform_action(
    db: Session,
    actor: Actor,
    application_id: int,
    action: str,
    expected_version: int,
    comment: str,
    now: datetime,
) -> Application:
    definition = workflow.ACTIONS.get(action)
    if definition is None:
        raise ServiceError(422, "Unknown action.")
    if actor.role not in definition.roles:
        raise ServiceError(403, "Your role cannot perform this action.")
    application = _locked(db, application_id, expected_version)
    if application.status not in definition.from_statuses:
        raise ServiceError(
            409, f"This action is not available while the application is {application.status}."
        )
    check = _check_action(application, action, actor, comment, preview=False)
    if check["messages"]:
        raise ServiceError(422, *check["messages"])

    from_status = application.status
    application.status = definition.to_status
    application.version += 1
    if action == "start_review":
        application.assigned_to = actor.username
    if action == "recommend":
        application.recommended_by = actor.username
    if action == "return_to_review":
        application.recommended_by = None

    license_ = _grant(db, actor, application, now) if action == "approve" else None
    _audit(db, actor, action, application, now, from_status=from_status, comment=comment)
    _notify(db, application, action, comment, now, license_)
    db.commit()
    return application


def _grant(db: Session, actor: Actor, application: Application, now: datetime) -> License:
    """Issue the license (new) or extend it (renewal)."""
    today = agency_day(now)
    term = application.license_type.term_months
    if application.kind == "NEW":
        license_ = License(
            applicant_id=application.applicant_id,
            type_code=application.type_code,
            status=workflow.ACTIVE,
            issued_on=today,
            expires_on=add_months(today, term),
        )
        db.add(license_)
        db.flush()
        application.license_id = license_.license_id
        _audit(db, actor, "issue_license", license_, now, comment=f"From {application.number}")
        return license_

    license_ = db.scalar(
        select(License)
        .where(License.license_id == application.license_id)
        .with_for_update(of=License)
        .execution_options(populate_existing=True)
    )
    if license_.status == workflow.SUSPENDED:
        raise ServiceError(409, "The license was suspended after this renewal was submitted.")
    before, old_status = license_.expires_on, license_.status
    # Early renewals keep their remaining time; late ones start from today.
    license_.expires_on = add_months(max(before, today), term)
    license_.status = workflow.ACTIVE
    _audit(
        db,
        actor,
        "renew_license",
        license_,
        now,
        from_status=old_status,
        comment=f"From {application.number}",
        changes={"expires_on": [before.isoformat(), license_.expires_on.isoformat()]},
    )
    return license_


# --- Nightly batch --------------------------------------------------------------------


def run_renewal_batch(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Expire lapsed licenses and queue renewal reminders. Safe to run repeatedly."""
    now = now or datetime.now(UTC)
    licenses = {
        item.license_id: item
        for item in db.scalars(
            select(License)
            .where(License.status == workflow.ACTIVE)
            .order_by(License.license_id)
            .with_for_update(of=License)
            .execution_options(populate_existing=True)
        )
    }
    renewing = set(
        db.scalars(
            select(Application.license_id).where(
                Application.kind == "RENEWAL", Application.status.in_(workflow.OPEN_STATUSES)
            )
        )
    )
    plan = run_script(
        "RenewalBatch",
        {
            "today": agency_day(now).isoformat(),
            "licenses": [
                {
                    "licenseId": item.license_id,
                    "number": item.number,
                    "typeName": item.license_type.name,
                    "firstName": item.applicant.first_name,
                    "expiresOn": item.expires_on.isoformat(),
                    "renewalOpen": item.license_id in renewing,
                }
                for item in licenses.values()
            ],
        },
    )
    for license_id in plan["expire"]:
        license_ = licenses[license_id]
        license_.status = workflow.EXPIRED
        _audit(db, BATCH, "expire_license", license_, now, from_status=workflow.ACTIVE)

    reminded = sum(
        _queue_once(
            db,
            now,
            applicant_id=licenses[item["licenseId"]].applicant_id,
            dedupe_key=item["dedupeKey"],
            template=item["template"],
            subject=item["subject"],
            body=item["body"],
        )
        for item in plan["reminders"]
    )
    db.commit()
    return {"expired": len(plan["expire"]), "reminded": reminded}
