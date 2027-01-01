"""SQLAlchemy ORM models for license applications, licenses, and their history.

Status-like fields are plain strings; the allowed values and transitions live in
app/workflow.py, so there is one place to read them.
"""

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# A license may have only one renewal in progress. Used by the partial index below.
OPEN_RENEWAL = text("kind = 'RENEWAL' AND status NOT IN ('APPROVED', 'DENIED', 'WITHDRAWN')")


class Base(DeclarativeBase):
    pass


class LicenseType(Base):
    """Record-type configuration: what each license costs, requires, and lasts."""

    __tablename__ = "license_types"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    term_months: Mapped[int] = mapped_column(Integer)
    fee_cents: Mapped[int] = mapped_column(Integer)
    renewal_fee_cents: Mapped[int] = mapped_column(Integer)
    required_hours: Mapped[int] = mapped_column(Integer)
    renewal_hours: Mapped[int] = mapped_column(Integer)


class Applicant(Base):
    __tablename__ = "applicants"

    applicant_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    # Stored but never returned by the API.
    email: Mapped[str] = mapped_column(String(255))

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class License(Base):
    __tablename__ = "licenses"
    __table_args__ = (Index("ix_licenses_status_expires_on", "status", "expires_on"),)

    license_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.applicant_id"), index=True)
    type_code: Mapped[str] = mapped_column(ForeignKey("license_types.code"))
    status: Mapped[str] = mapped_column(String(32))
    issued_on: Mapped[date] = mapped_column(Date)
    # The license is valid through this day, inclusive.
    expires_on: Mapped[date] = mapped_column(Date)

    applicant: Mapped[Applicant] = relationship(lazy="joined")
    license_type: Mapped[LicenseType] = relationship(lazy="joined")

    @property
    def number(self) -> str:
        return f"{self.type_code}-{self.license_id:06d}"


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        Index("ix_applications_status_submitted_on", "status", "submitted_on"),
        Index(
            "uq_applications_open_renewal",
            "license_id",
            unique=True,
            postgresql_where=OPEN_RENEWAL,
            sqlite_where=OPEN_RENEWAL,
        ),
    )

    application_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16))  # NEW or RENEWAL
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.applicant_id"), index=True)
    type_code: Mapped[str] = mapped_column(ForeignKey("license_types.code"))
    # RENEWAL: the license being renewed. NEW: filled in when the license is issued.
    license_id: Mapped[int | None] = mapped_column(ForeignKey("licenses.license_id"))
    status: Mapped[str] = mapped_column(String(32))
    submitted_on: Mapped[date] = mapped_column(Date)
    fee_paid: Mapped[bool] = mapped_column(Boolean, default=False)
    education_hours: Mapped[int] = mapped_column(Integer, default=0)
    background_check: Mapped[str] = mapped_column(String(16), default="PENDING")
    assigned_to: Mapped[str | None] = mapped_column(String(64))
    recommended_by: Mapped[str | None] = mapped_column(String(64))
    # Incremented on every change; a client must send the version it was looking at.
    version: Mapped[int] = mapped_column(Integer, default=1)

    applicant: Mapped[Applicant] = relationship(lazy="joined", innerjoin=True)
    license_type: Mapped[LicenseType] = relationship(lazy="joined", innerjoin=True)

    @property
    def number(self) -> str:
        return f"APP-{self.application_id:05d}"


class Notification(Base):
    """Outbox: messages queued for delivery. This project does not send email."""

    __tablename__ = "notifications"

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.applicant_id"), index=True)
    template: Mapped[str] = mapped_column(String(64))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="QUEUED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    # Makes the nightly batch safe to run twice: the same reminder has the same key.
    dedupe_key: Mapped[str] = mapped_column(String(120), unique=True)

    applicant: Mapped[Applicant] = relationship(lazy="joined", innerjoin=True)


class AuditEvent(Base):
    """Append-only history. PostgreSQL rejects UPDATE and DELETE (see migration 0001)."""

    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_entity", "entity_type", "entity_id"),)

    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    actor: Mapped[str] = mapped_column(String(64))
    actor_role: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(32))  # APPLICATION or LICENSE
    entity_id: Mapped[int] = mapped_column(Integer)
    entity_number: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str | None] = mapped_column(String(32))
    comment: Mapped[str | None] = mapped_column(Text)
    # {"field": [before, after]}
    changes: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class User(Base):
    """A staff account."""

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    full_name: Mapped[str | None] = mapped_column(String(120))
    # Argon2 hash; the plain password is never stored.
    password_hash: Mapped[str] = mapped_column(String(255))
    # One of app.security.ROLES.
    role: Mapped[str] = mapped_column(String(32))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
