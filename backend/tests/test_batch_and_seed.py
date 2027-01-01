from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.models import Application, AuditEvent, License, Notification
from app.scripting import run_script
from app.seed import OUTCOMES, seed
from app.service import add_months, agency_day, run_renewal_batch
from tests.test_workflow import add_license

NOW = datetime.now(UTC)


def plan(days_left: int, renewal_open: bool = False) -> dict:
    today = date(2027, 3, 1)
    return run_script(
        "RenewalBatch",
        {
            "today": today.isoformat(),
            "licenses": [
                {
                    "licenseId": 7,
                    "number": "AGT-000007",
                    "typeName": "Sales Agent",
                    "firstName": "Ada",
                    "expiresOn": (today + timedelta(days=days_left)).isoformat(),
                    "renewalOpen": renewal_open,
                }
            ],
        },
    )


@pytest.mark.parametrize(
    ("days_left", "threshold"),
    [(91, None), (90, 90), (61, 90), (60, 60), (31, 60), (30, 30), (0, 30)],
)
def test_reminder_thresholds(days_left, threshold):
    result = plan(days_left)
    assert result["expire"] == []
    templates = [item["template"] for item in result["reminders"]]
    assert templates == ([f"renewal_reminder_{threshold}"] if threshold else [])


def test_license_expires_the_day_after_its_last_valid_day():
    assert plan(0)["expire"] == []
    assert plan(-1) == {"expire": [7], "reminders": []}


def test_no_reminder_when_the_renewal_is_already_in_progress():
    assert plan(20, renewal_open=True) == {"expire": [], "reminders": []}


def test_batch_is_safe_to_run_twice(db, license_type):
    add_license(db, license_type, days_left=-3)
    add_license(db, license_type, days_left=45)
    add_license(db, license_type, days_left=-3, status="SUSPENDED")
    assert run_renewal_batch(db, NOW) == {"expired": 1, "reminded": 1}
    assert run_renewal_batch(db, NOW) == {"expired": 0, "reminded": 0}
    # 20 days later the next threshold is due.
    assert run_renewal_batch(db, NOW + timedelta(days=20)) == {"expired": 0, "reminded": 1}


def test_license_does_not_expire_while_it_is_still_the_last_day_in_texas(db, license_type):
    license_ = add_license(db, license_type, days_left=0)
    last = license_.expires_on
    evening = datetime(last.year, last.month, last.day, 23, 30, tzinfo=ZoneInfo("America/Chicago"))
    assert evening.astimezone(UTC).date() > last  # already tomorrow in UTC
    assert run_renewal_batch(db, evening)["expired"] == 0
    assert run_renewal_batch(db, evening + timedelta(hours=1))["expired"] == 1


def test_add_months_clamps_to_the_end_of_the_month():
    assert add_months(date(2028, 2, 29), 24) == date(2030, 2, 28)
    assert add_months(date(2026, 12, 31), 2) == date(2027, 2, 28)
    assert add_months(date(2027, 1, 15), -12) == date(2026, 1, 15)


def test_seed_reaches_every_outcome_with_complete_history(db):
    assert seed(db, NOW) is True
    counts = dict(
        db.execute(select(Application.status, func.count()).group_by(Application.status)).all()
    )
    assert counts == dict(OUTCOMES)
    # Every application's latest status change in the log matches its current status.
    for application in db.scalars(select(Application)):
        last = db.scalar(
            select(AuditEvent)
            .where(
                AuditEvent.entity_type == "APPLICATION",
                AuditEvent.entity_id == application.application_id,
            )
            .order_by(AuditEvent.event_id.desc())
            .limit(1)
        )
        assert last.to_status == application.status
        assert last.occurred_at.replace(tzinfo=UTC) <= NOW
    assert seed(db, NOW) is False


@pytest.mark.postgres
def test_sql_reports_agree_with_the_data(sign_in, db):
    seed(db, NOW)
    supervisor = sign_in("supervisor")
    aging = supervisor.get("/api/reports/pipeline_aging").json()
    expected = {k: v for k, v in OUTCOMES if k not in ("APPROVED", "DENIED", "WITHDRAWN")}
    assert {row["status"]: row["open_count"] for row in aging} == expected

    duration = {r["status"]: r for r in supervisor.get("/api/reports/time_in_status").json()}
    assert duration["RECOMMENDED"]["completed_visits"] == dict(OUTCOMES)["APPROVED"]
    assert all(row["average_hours"] > 0 for row in duration.values())

    months = supervisor.get("/api/reports/expirations_by_month").json()
    assert all(
        row["total"] == row["sales_agent"] + row["broker"] + row["property_inspector"]
        for row in months
    )
    within = db.scalar(
        select(func.count())
        .select_from(License)
        .where(
            License.status == "ACTIVE",
            License.expires_on < add_months(agency_day(NOW), 12),
            License.expires_on >= agency_day(NOW),
        )
    )
    assert sum(row["total"] for row in months) == within
    assert supervisor.get("/api/reports/users").status_code == 422
    assert db.scalar(select(func.count()).select_from(Notification)) > 0
