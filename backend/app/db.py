"""Database engine and per-request session dependency."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    # CURRENT_DATE in the SQL reports follows the agency's clock too.
    connect_args={"options": f"-c timezone={settings.agency_timezone}"},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: open one session per request and always close it."""
    with SessionLocal() as session:
        yield session
