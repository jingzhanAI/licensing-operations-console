from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.security import create_access_token, decode_access_token, hash_password, verify_password
from tests.conftest import PASSWORD, get_user

PROTECTED = [
    "/api/license-types",
    "/api/applications",
    "/api/applications/summary",
    "/api/applications/1",
    "/api/licenses",
    "/api/notifications",
    "/api/audit-events",
    "/api/reports/pipeline_aging",
]


def test_password_hash_is_not_the_password():
    hashed = hash_password(PASSWORD)
    assert PASSWORD not in hashed
    assert verify_password(PASSWORD, hashed)
    assert not verify_password("wrong-password", hashed)
    assert not verify_password(PASSWORD, None)


def test_tokens_that_must_be_rejected():
    assert decode_access_token(create_access_token(42)) == 42
    assert decode_access_token(create_access_token(42, timedelta(seconds=-1))) is None
    claims = {"sub": "42", "exp": 9999999999, "iat": 0}
    assert decode_access_token(jwt.encode(claims, "other-secret" * 4, "HS256")) is None
    assert decode_access_token(jwt.encode(claims, None, "none")) is None


@pytest.mark.parametrize("path", PROTECTED)
def test_data_requires_sign_in(sign_in, path):
    assert TestClient(app).get(path).status_code == 401


def test_bad_credentials_get_the_same_answer(sign_in):
    sign_in("intake")
    client = TestClient(app)
    answers = [
        client.post("/api/auth/login", json={"username": name, "password": word})
        for name, word in (("intake", "wrong-password"), ("nobody", PASSWORD))
    ]
    assert [a.status_code for a in answers] == [401, 401]
    assert answers[0].json() == answers[1].json()


def test_session_cookie_is_protected(sign_in):
    sign_in("intake")
    response = TestClient(app).post(
        "/api/auth/login", json={"username": "intake", "password": PASSWORD}
    )
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/api" in cookie


def test_deactivated_user_loses_access_immediately(sign_in, db):
    client = sign_in("intake")
    assert client.get("/api/applications").status_code == 200
    get_user(db, "intake").is_active = False
    db.commit()
    assert client.get("/api/applications").status_code == 401


def test_audit_log_batch_and_reports_are_for_supervisors(staff):
    for role in ("intake", "reviewer"):
        assert staff[role].get("/api/audit-events").status_code == 403
        assert staff[role].get("/api/reports/pipeline_aging").status_code == 403
        assert staff[role].post("/api/batch/renewals").status_code == 403
    assert staff["supervisor"].get("/api/audit-events").status_code == 200
