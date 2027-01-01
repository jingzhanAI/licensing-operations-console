"""Load FICTIONAL demo data. All names, license types, fees and rules are invented.

Usage:
    python -m app.seed            # seed only if the database is empty

Set DEMO_PASSWORD to also create demo logins: intake, reviewer, supervisor.

Applications are not inserted in a finished state. They are submitted, checked and
decided through app.service, the same code the API uses, with past dates. So every
seeded record obeys the rules and has a complete audit trail.
"""

import os
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import service, workflow
from app.db import SessionLocal
from app.models import Applicant, License, LicenseType, User
from app.service import Actor
from app.users import create_user

LICENSE_TYPES = [
    LicenseType(
        code="AGT",
        name="Sales Agent",
        term_months=24,
        fee_cents=18500,
        renewal_fee_cents=11000,
        required_hours=180,
        renewal_hours=18,
    ),
    LicenseType(
        code="BRK",
        name="Broker",
        term_months=24,
        fee_cents=32000,
        renewal_fee_cents=21000,
        required_hours=900,
        renewal_hours=24,
    ),
    LicenseType(
        code="INS",
        name="Property Inspector",
        term_months=12,
        fee_cents=12000,
        renewal_fee_cents=9000,
        required_hours=110,
        renewal_hours=12,
    ),
]
FIRST_NAMES = [
    "Ada",
    "Bruno",
    "Clara",
    "Dmitri",
    "Elena",
    "Felix",
    "Grace",
    "Hugo",
    "Iris",
    "Jonah",
    "Keiko",
    "Luca",
    "Maya",
    "Nico",
    "Olive",
    "Priya",
    "Quinn",
    "Rosa",
    "Silas",
    "Tess",
]
LAST_NAMES = [
    "Abbott",
    "Bellamy",
    "Castell",
    "Delacroix",
    "Ellery",
    "Fontaine",
    "Garrick",
    "Holloway",
    "Ingram",
    "Juniper",
    "Kestrel",
    "Lindqvist",
    "Marchetti",
    "Northcott",
    "Oakley",
]
CLERK = Actor("t.moreau", workflow.INTAKE)
REVIEWERS = [Actor("a.rivera", workflow.REVIEWER), Actor("b.okafor", workflow.REVIEWER)]
SUPERVISOR = Actor("e.lindgren", workflow.SUPERVISOR)

# Where each group of applications ends up, and how many.
OUTCOMES = [
    ("SUBMITTED", 9),
    ("IN_REVIEW", 8),
    ("INFO_REQUESTED", 4),
    ("RECOMMENDED", 6),
    ("APPROVED", 14),
    ("DENIED", 3),
    ("WITHDRAWN", 2),
]


def _advance(db: Session, application, outcome: str, rng: random.Random, start: datetime) -> None:
    """Walk one application through the real workflow until it reaches `outcome`."""
    clock = start
    reviewer = rng.choice(REVIEWERS)

    def act(actor: Actor, action: str, comment: str = "") -> None:
        nonlocal clock
        clock += timedelta(hours=rng.randint(3, 40))
        service.perform_action(
            db, actor, application.application_id, action, application.version, comment, clock
        )

    def check(actor: Actor, **values) -> None:
        nonlocal clock
        clock += timedelta(hours=rng.randint(1, 20))
        service.update_checks(
            db, actor, application.application_id, application.version, values, clock
        )

    if outcome == "WITHDRAWN":
        act(CLERK, "withdraw", "Applicant asked to withdraw.")
        return
    if outcome != "SUBMITTED" or rng.random() < 0.6:
        check(CLERK, fee_paid=True)
    if outcome == "SUBMITTED":
        return
    act(reviewer, "start_review")
    if outcome == "INFO_REQUESTED":
        act(reviewer, "request_info", "Please send the certificate for your completed courses.")
        return
    config = application.license_type
    needed = config.renewal_hours if application.kind == "RENEWAL" else config.required_hours
    if outcome == "IN_REVIEW":
        if rng.random() < 0.7:
            check(reviewer, education_hours=rng.choice([needed, needed - 6]))
        return
    if outcome == "DENIED":
        check(reviewer, education_hours=needed, background_check="FLAGGED")
        act(SUPERVISOR, "deny", "The background check did not meet the eligibility standard.")
        return
    check(reviewer, education_hours=needed, background_check="CLEAR")
    act(reviewer, "recommend")
    if outcome == "APPROVED":
        act(SUPERVISOR, "approve")


def seed(db: Session, now: datetime | None = None) -> bool:
    """Insert demo data. Returns False when data already exists."""
    if db.scalar(select(LicenseType).limit(1)) is not None:
        return False
    now = now or datetime.now(UTC)
    today = service.agency_day(now)
    rng = random.Random(42)

    def person() -> dict[str, str]:
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        return {
            "first_name": first,
            "last_name": last,
            "email": f"{first}.{last}@example.com".lower(),
        }

    db.add_all(
        LicenseType(**{c.name: getattr(item, c.name) for c in LicenseType.__table__.columns})
        for item in LICENSE_TYPES
    )
    db.flush()

    # Licenses that were issued before this system existed.
    licenses = []
    for i in range(60):
        config = rng.choice(LICENSE_TYPES)
        # The first 24 expire soon or just did, so renewals have something to work on.
        offset = rng.randint(-12, 88) if i < 24 else rng.randint(95, config.term_months * 30)
        applicant = Applicant(**person())
        db.add(applicant)
        db.flush()
        expires_on = today + timedelta(days=offset)
        item = License(
            applicant_id=applicant.applicant_id,
            type_code=config.code,
            status=workflow.SUSPENDED if i in (30, 45) else workflow.ACTIVE,
            issued_on=service.add_months(expires_on, -config.term_months),
            expires_on=expires_on,
        )
        db.add(item)
        licenses.append(item)
    db.commit()

    outcomes = [name for name, count in OUTCOMES for _ in range(count)]
    rng.shuffle(outcomes)
    renewable = licenses[:10]
    ages = {
        "SUBMITTED": (1, 9),
        "IN_REVIEW": (8, 20),
        "INFO_REQUESTED": (10, 28),
        "RECOMMENDED": (12, 24),
    }
    for outcome in outcomes:
        low, high = ages.get(outcome, (20, 60))
        start = now - timedelta(days=rng.randint(low, high), hours=rng.randint(0, 8))
        config = rng.choice(LICENSE_TYPES)
        target = (
            renewable.pop() if renewable and outcome != "APPROVED" and rng.random() < 0.4 else None
        )
        if target and service.renewal_block(target, service.agency_day(start)) is None:
            application = service.submit_renewal(db, CLERK, target.license_id, start)
        else:
            application = service.submit_new(
                db, CLERK, type_code=config.code, now=start, **person()
            )
        _advance(db, application, outcome, rng, start)

    service.run_renewal_batch(db, now)
    return True


DEMO_USERS = [
    ("intake", workflow.INTAKE, "Demo Intake"),
    ("reviewer", workflow.REVIEWER, "Demo Reviewer"),
    ("supervisor", workflow.SUPERVISOR, "Demo Supervisor"),
]


def ensure_demo_users(session: Session, password: str) -> list[str]:
    """Create the demo accounts that do not exist yet. Returns the names created."""
    created = []
    for username, role, full_name in DEMO_USERS:
        if session.scalar(select(User).where(User.username == username)) is None:
            create_user(session, username, password, role, full_name)
            created.append(username)
    return created


def main() -> None:
    with SessionLocal() as session:
        if seed(session):
            print("Seeded fictional demo data.")
        else:
            print("Database already has data; skipped.")

        # Demo logins exist only when DEMO_PASSWORD is set, so no default
        # password ever ships with the app.
        demo_password = os.environ.get("DEMO_PASSWORD", "")
        if demo_password:
            created = ensure_demo_users(session, demo_password)
            if created:
                print(f"Created demo users: {', '.join(created)} (password from DEMO_PASSWORD).")
        else:
            print("DEMO_PASSWORD not set; no demo users created. Use `python -m app.users create`.")


if __name__ == "__main__":
    main()
