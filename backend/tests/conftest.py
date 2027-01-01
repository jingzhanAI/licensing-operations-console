"""Test fixtures: a fresh database per test, wired into the app.

By default the tests use in-memory SQLite, which needs no setup. Set TEST_DATABASE_URL to
an EMPTY PostgreSQL database to run the same tests there, plus the ones marked
`postgres` (row locking, the audit trigger, SQL reports). CI does both.
"""

import os
from pathlib import Path

# Must be set before the app (and its settings) are imported.
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
os.environ["COOKIE_SECURE"] = "false"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
if TEST_DATABASE_URL:
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from collections.abc import Callable, Iterator  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, event  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from alembic import command  # noqa: E402
from app.db import engine as app_engine  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, LicenseType, User  # noqa: E402
from app.users import create_user  # noqa: E402

PASSWORD = "correct-horse-battery"


def pytest_collection_modifyitems(items):
    if not TEST_DATABASE_URL:
        skip = pytest.mark.skip(reason="needs TEST_DATABASE_URL (PostgreSQL)")
        for item in items:
            if "postgres" in item.keywords:
                item.add_marker(skip)


@pytest.fixture
def engine() -> Iterator[Engine]:
    if TEST_DATABASE_URL:
        # Build the schema with the real migrations, so they are tested too.
        config = Config(str(Path(__file__).parent.parent / "alembic.ini"))
        config.set_main_option("script_location", str(Path(__file__).parent.parent / "alembic"))
        command.upgrade(config, "head")
        yield app_engine
        app_engine.dispose()
        command.downgrade(config, "base")
        return
    test_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # SQLite ignores foreign keys unless asked; PostgreSQL always enforces them.
    event.listen(test_engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False, autoflush=False) as session:
        yield session


@pytest.fixture
def license_type(db: Session) -> LicenseType:
    item = LicenseType(
        code="AGT",
        name="Sales Agent",
        term_months=24,
        fee_cents=18500,
        renewal_fee_cents=11000,
        required_hours=180,
        renewal_hours=18,
    )
    db.add(item)
    db.commit()
    return item


@pytest.fixture
def sign_in(engine: Engine, db: Session) -> Iterator[Callable[..., TestClient]]:
    """Factory: create a user with `role` and return a client signed in as them."""

    def one_session_per_request() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False, autoflush=False) as session:
            yield session

    app.dependency_overrides[get_db] = one_session_per_request
    clients: list[TestClient] = []

    def make(role: str, username: str | None = None) -> TestClient:
        create_user(db, username or role, PASSWORD, role, full_name=(username or role).title())
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        response = client.post(
            "/api/auth/login", json={"username": username or role, "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)
    app.dependency_overrides.clear()


@pytest.fixture
def staff(sign_in, license_type) -> dict[str, TestClient]:
    return {role: sign_in(role) for role in ("intake", "reviewer", "supervisor")}


def get_user(db: Session, username: str) -> User:
    return db.query(User).filter_by(username=username).one()
