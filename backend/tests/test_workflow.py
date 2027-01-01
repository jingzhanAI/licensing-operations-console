"""The application workflow, exercised through the HTTP API."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.models import Applicant, AuditEvent, License, Notification
from app.service import agency_day

PERSON = {"typeCode": "AGT", "firstName": "Ada", "lastName": "Kestrel", "email": "ada@example.com"}


def submit(staff) -> dict:
    response = staff["intake"].post("/api/applications", json=PERSON)
    assert response.status_code == 201, response.text
    return response.json()


def act(client, application, action, comment=""):
    return client.post(
        f"/api/applications/{application['applicationId']}/actions",
        json={"action": action, "version": application["version"], "comment": comment},
    )


def check(client, application, **values):
    return client.post(
        f"/api/applications/{application['applicationId']}/checks",
        json={"version": application["version"], **values},
    )


def ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def ready_for_recommendation(staff, application=None) -> dict:
    application = application or submit(staff)
    application = ok(check(staff["intake"], application, feePaid=True))
    application = ok(act(staff["reviewer"], application, "start_review"))
    return ok(check(staff["reviewer"], application, educationHours=180, backgroundCheck="CLEAR"))


def recommended(staff) -> dict:
    return ok(act(staff["reviewer"], ready_for_recommendation(staff), "recommend"))


def add_license(db, license_type, days_left: int, status="ACTIVE") -> License:
    applicant = Applicant(first_name="Hugo", last_name="Oakley", email="hugo@example.com")
    db.add(applicant)
    db.flush()
    today = agency_day(datetime.now(UTC))
    item = License(
        applicant_id=applicant.applicant_id,
        type_code=license_type.code,
        status=status,
        issued_on=today - timedelta(days=600),
        expires_on=today + timedelta(days=days_left),
    )
    db.add(item)
    db.commit()
    return item


def test_full_path_issues_a_license_with_audit_and_notifications(staff, db):
    application = ok(act(staff["supervisor"], recommended(staff), "approve"))
    assert application["status"] == "APPROVED"
    assert application["licenseNumber"] == "AGT-000001"
    assert application["actions"] == [] and application["editableChecks"] == []

    actions = [event["action"] for event in reversed(application["history"])]
    assert actions == [
        "submit",
        "update_checks",
        "start_review",
        "update_checks",
        "recommend",
        "approve",
    ]
    assert db.scalar(select(License.status)) == "ACTIVE"
    templates = db.scalars(
        select(Notification.template).order_by(Notification.notification_id)
    ).all()
    assert templates == ["submit", "approve"]


def test_recommendation_is_blocked_and_every_reason_is_listed(staff, db):
    application = ok(act(staff["reviewer"], submit(staff), "start_review"))
    response = act(staff["reviewer"], application, "recommend")
    assert response.status_code == 422
    assert response.json()["messages"] == [
        "The application fee has not been recorded.",
        "Education hours are short: 0 of 180.",
        "The background check is not clear.",
    ]
    # The screen is told the same reasons before anyone clicks.
    preview = {item["action"]: item["blockers"] for item in application["actions"]}
    assert preview["recommend"] == response.json()["messages"]
    # A refused action leaves no trace.
    current = staff["reviewer"].get(f"/api/applications/{application['applicationId']}").json()
    assert current["version"] == application["version"]
    assert current["status"] == "IN_REVIEW"


def test_nobody_approves_their_own_recommendation(staff, sign_in):
    application = ready_for_recommendation(staff)
    application = ok(act(staff["supervisor"], application, "recommend"))
    response = act(staff["supervisor"], application, "approve")
    assert response.status_code == 422
    assert "another supervisor" in response.json()["messages"][0]
    other = sign_in("supervisor", "second.supervisor")
    assert ok(act(other, application, "approve"))["status"] == "APPROVED"


@pytest.mark.parametrize(
    ("role", "action", "expected"),
    [
        ("intake", "start_review", 403),
        ("reviewer", "withdraw", 403),
        ("reviewer", "approve", 403),
        ("supervisor", "approve", 409),
        ("supervisor", "no_such_action", 422),
    ],
)
def test_wrong_role_or_wrong_stage(staff, role, action, expected):
    assert act(staff[role], submit(staff), action, "because").status_code == expected


def test_roles_record_only_their_own_checks(staff):
    application = submit(staff)
    assert check(staff["reviewer"], application, feePaid=True).status_code == 403
    assert check(staff["intake"], application, backgroundCheck="CLEAR").status_code == 403


def test_checks_are_frozen_after_recommendation(staff):
    assert check(staff["reviewer"], recommended(staff), educationHours=0).status_code == 409


def test_denial_needs_a_reason_and_tells_the_applicant(staff, db):
    application = recommended(staff)
    assert act(staff["supervisor"], application, "deny", "   ").status_code == 422
    ok(act(staff["supervisor"], application, "deny", "Incomplete disclosure."))
    body = db.scalar(select(Notification.body).where(Notification.template == "deny"))
    assert "Incomplete disclosure." in body


def test_stale_screen_cannot_overwrite_a_newer_change(staff):
    application = submit(staff)
    ok(check(staff["intake"], application, feePaid=True))
    response = act(staff["reviewer"], application, "start_review")  # still the old version
    assert response.status_code == 409
    assert "Reload" in response.json()["detail"]


def test_early_renewal_keeps_remaining_time(staff, db, license_type):
    license_ = add_license(db, license_type, days_left=40)
    before = license_.expires_on
    response = staff["intake"].post(f"/api/licenses/{license_.license_id}/renewals")
    assert response.status_code == 201, response.text
    application = response.json()
    assert application["requiredHours"] == 18
    duplicate = staff["intake"].post(f"/api/licenses/{license_.license_id}/renewals")
    assert duplicate.status_code == 409

    application = ready_for_recommendation(staff, application)
    application = ok(act(staff["reviewer"], application, "recommend"))
    ok(act(staff["supervisor"], application, "approve"))
    db.refresh(license_)
    assert (license_.expires_on.year, license_.expires_on.month) == (before.year + 2, before.month)


def test_expired_license_restarts_from_today(staff, db, license_type):
    license_ = add_license(db, license_type, days_left=-20, status="EXPIRED")
    application = staff["intake"].post(f"/api/licenses/{license_.license_id}/renewals").json()
    application = ready_for_recommendation(staff, application)
    application = ok(act(staff["reviewer"], application, "recommend"))
    ok(act(staff["supervisor"], application, "approve"))
    db.refresh(license_)
    assert license_.status == "ACTIVE"
    assert license_.expires_on.year == agency_day(datetime.now(UTC)).year + 2


@pytest.mark.parametrize(
    ("days_left", "status"), [(91, "ACTIVE"), (-181, "EXPIRED"), (30, "SUSPENDED")]
)
def test_renewals_that_are_not_allowed(staff, db, license_type, days_left, status):
    license_ = add_license(db, license_type, days_left, status)
    response = staff["intake"].post(f"/api/licenses/{license_.license_id}/renewals")
    assert response.status_code == 422


def test_suspension_during_renewal_stops_the_approval(staff, db, license_type):
    license_ = add_license(db, license_type, days_left=20)
    application = staff["intake"].post(f"/api/licenses/{license_.license_id}/renewals").json()
    application = ready_for_recommendation(staff, application)
    application = ok(act(staff["reviewer"], application, "recommend"))
    license_.status = "SUSPENDED"
    db.commit()
    assert act(staff["supervisor"], application, "approve").status_code == 409
    current = staff["supervisor"].get(f"/api/applications/{application['applicationId']}").json()
    assert current["status"] == "RECOMMENDED"


def test_search_treats_wildcards_as_text_and_hides_email(staff):
    submit(staff)
    search = lambda q: staff["intake"].get("/api/applications", params={"q": q})  # noqa: E731
    assert len(search("kestrel").json()["items"]) == 1
    assert len(search("APP-00001").json()["items"]) == 1
    assert search("%").json()["items"] == []
    assert "example.com" not in search("").text


@pytest.mark.parametrize("bad", [{"firstName": "  "}, {"email": "nope"}, {"typeCode": "XXX"}])
def test_invalid_submissions_are_rejected(staff, db, bad):
    assert staff["intake"].post("/api/applications", json=PERSON | bad).status_code == 422
    assert db.scalar(select(func.count()).select_from(Applicant)) == 0


@pytest.mark.postgres
def test_two_simultaneous_approvals_issue_one_license(staff, sign_in, db):
    application = recommended(staff)
    clients = [staff["supervisor"], sign_in("supervisor", "second.supervisor")]
    with ThreadPoolExecutor(2) as pool:
        codes = list(
            pool.map(lambda client: act(client, application, "approve").status_code, clients)
        )
    assert sorted(codes) == [200, 409]
    assert db.scalar(select(func.count()).select_from(License)) == 1


@pytest.mark.postgres
def test_two_simultaneous_renewals_create_one(staff, sign_in, db, license_type):
    license_ = add_license(db, license_type, days_left=30)
    clients = [staff["intake"], sign_in("intake", "second.clerk")]
    url = f"/api/licenses/{license_.license_id}/renewals"
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda client: client.post(url).status_code, clients))
    assert sorted(codes) == [201, 409]


@pytest.mark.postgres
@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_events SET actor = 'x'", "DELETE FROM audit_events", "TRUNCATE audit_events"],
)
def test_audit_log_cannot_be_rewritten(staff, db, statement):
    submit(staff)
    with pytest.raises(DBAPIError, match="append-only"):
        db.execute(text(statement))
    db.rollback()
    assert db.scalar(select(func.count()).select_from(AuditEvent)) == 1
