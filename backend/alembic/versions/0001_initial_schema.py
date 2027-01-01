"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2027-01-01 14:58:54.213429
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The audit log is append-only: the database refuses changes even if the app has a bug.
AUDIT_FUNCTION = """
CREATE FUNCTION reject_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_events is append-only';
END;
$$
"""
AUDIT_TRIGGER = """
CREATE TRIGGER audit_events_append_only
BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_change()
"""


def upgrade() -> None:
    op.create_table(
        "applicants",
        sa.Column("applicant_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("applicant_id"),
    )
    op.create_table(
        "audit_events",
        sa.Column("event_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("entity_number", sa.String(length=32), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index(
        "ix_audit_events_entity", "audit_events", ["entity_type", "entity_id"], unique=False
    )
    op.create_index(
        op.f("ix_audit_events_occurred_at"), "audit_events", ["occurred_at"], unique=False
    )
    op.create_table(
        "license_types",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("term_months", sa.Integer(), nullable=False),
        sa.Column("fee_cents", sa.Integer(), nullable=False),
        sa.Column("renewal_fee_cents", sa.Integer(), nullable=False),
        sa.Column("required_hours", sa.Integer(), nullable=False),
        sa.Column("renewal_hours", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_table(
        "users",
        sa.Column("user_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "licenses",
        sa.Column("license_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("applicant_id", sa.Integer(), nullable=False),
        sa.Column("type_code", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["applicant_id"],
            ["applicants.applicant_id"],
        ),
        sa.ForeignKeyConstraint(
            ["type_code"],
            ["license_types.code"],
        ),
        sa.PrimaryKeyConstraint("license_id"),
    )
    op.create_index(op.f("ix_licenses_applicant_id"), "licenses", ["applicant_id"], unique=False)
    op.create_index(
        "ix_licenses_status_expires_on", "licenses", ["status", "expires_on"], unique=False
    )
    op.create_table(
        "notifications",
        sa.Column("notification_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("applicant_id", sa.Integer(), nullable=False),
        sa.Column("template", sa.String(length=64), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dedupe_key", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(
            ["applicant_id"],
            ["applicants.applicant_id"],
        ),
        sa.PrimaryKeyConstraint("notification_id"),
        sa.UniqueConstraint("dedupe_key"),
    )
    op.create_index(
        op.f("ix_notifications_applicant_id"), "notifications", ["applicant_id"], unique=False
    )
    op.create_index(
        op.f("ix_notifications_created_at"), "notifications", ["created_at"], unique=False
    )
    op.create_table(
        "applications",
        sa.Column("application_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("applicant_id", sa.Integer(), nullable=False),
        sa.Column("type_code", sa.String(length=16), nullable=False),
        sa.Column("license_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("submitted_on", sa.Date(), nullable=False),
        sa.Column("fee_paid", sa.Boolean(), nullable=False),
        sa.Column("education_hours", sa.Integer(), nullable=False),
        sa.Column("background_check", sa.String(length=16), nullable=False),
        sa.Column("assigned_to", sa.String(length=64), nullable=True),
        sa.Column("recommended_by", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["applicant_id"],
            ["applicants.applicant_id"],
        ),
        sa.ForeignKeyConstraint(
            ["license_id"],
            ["licenses.license_id"],
        ),
        sa.ForeignKeyConstraint(
            ["type_code"],
            ["license_types.code"],
        ),
        sa.PrimaryKeyConstraint("application_id"),
    )
    op.create_index(
        op.f("ix_applications_applicant_id"), "applications", ["applicant_id"], unique=False
    )
    op.create_index(
        "ix_applications_status_submitted_on",
        "applications",
        ["status", "submitted_on"],
        unique=False,
    )
    op.create_index(
        "uq_applications_open_renewal",
        "applications",
        ["license_id"],
        unique=True,
        postgresql_where=sa.text(
            "kind = 'RENEWAL' AND status NOT IN ('APPROVED', 'DENIED', 'WITHDRAWN')"
        ),
        sqlite_where=sa.text(
            "kind = 'RENEWAL' AND status NOT IN ('APPROVED', 'DENIED', 'WITHDRAWN')"
        ),
    )
    op.execute(AUDIT_FUNCTION)
    op.execute(AUDIT_TRIGGER)


def downgrade() -> None:
    op.drop_index(
        "uq_applications_open_renewal",
        table_name="applications",
        postgresql_where=sa.text(
            "kind = 'RENEWAL' AND status NOT IN ('APPROVED', 'DENIED', 'WITHDRAWN')"
        ),
        sqlite_where=sa.text(
            "kind = 'RENEWAL' AND status NOT IN ('APPROVED', 'DENIED', 'WITHDRAWN')"
        ),
    )
    op.drop_index("ix_applications_status_submitted_on", table_name="applications")
    op.drop_index(op.f("ix_applications_applicant_id"), table_name="applications")
    op.drop_table("applications")
    op.drop_index(op.f("ix_notifications_created_at"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_applicant_id"), table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_licenses_status_expires_on", table_name="licenses")
    op.drop_index(op.f("ix_licenses_applicant_id"), table_name="licenses")
    op.drop_table("licenses")
    op.drop_table("users")
    op.drop_table("license_types")
    op.drop_index(op.f("ix_audit_events_occurred_at"), table_name="audit_events")
    op.drop_index("ix_audit_events_entity", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("applicants")
    op.execute("DROP FUNCTION reject_audit_change()")
