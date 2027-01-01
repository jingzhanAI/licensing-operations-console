"""Pydantic request and response models.

Fields are snake_case in Python but serialized as camelCase in JSON.
"""

from datetime import date, datetime
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


T = TypeVar("T")


class Page(ApiModel, Generic[T]):
    items: list[T]
    # Opaque token for the next page; null when there are no more records.
    next_cursor: str | None


class LicenseTypeOut(ApiModel):
    code: str
    name: str
    term_months: int
    fee_cents: int
    renewal_fee_cents: int
    required_hours: int
    renewal_hours: int


class PersonOut(ApiModel):
    """Email is intentionally excluded."""

    applicant_id: int
    full_name: str


class ApplicationOut(ApiModel):
    application_id: int
    number: str
    kind: str
    status: str
    submitted_on: date
    assigned_to: str | None
    applicant: PersonOut
    license_type: LicenseTypeOut


class AuditEventOut(ApiModel):
    event_id: int
    occurred_at: datetime
    actor: str
    actor_role: str
    action: str
    entity_type: str
    entity_number: str
    from_status: str | None
    to_status: str | None
    comment: str | None
    changes: dict[str, list[Any]] | None


class ActionOut(ApiModel):
    action: str
    label: str
    comment_required: bool
    blockers: list[str]


class ApplicationDetailOut(ApplicationOut):
    license_id: int | None
    license_number: str | None
    fee_paid: bool
    education_hours: int
    required_hours: int
    background_check: str
    recommended_by: str | None
    version: int
    actions: list[ActionOut]
    # Checks the signed-in user may change at this stage.
    editable_checks: list[str]
    history: list[AuditEventOut]


class StatusCount(ApiModel):
    status: str
    count: int


class LicenseOut(ApiModel):
    license_id: int
    number: str
    status: str
    issued_on: date
    expires_on: date
    applicant: PersonOut
    license_type: LicenseTypeOut
    # Why it cannot be renewed today; null when it can.
    renewal_block: str | None


class NotificationOut(ApiModel):
    notification_id: int
    template: str
    subject: str
    body: str
    status: str
    created_at: datetime
    applicant: PersonOut


class BatchResultOut(ApiModel):
    expired: int
    reminded: int


# --- Requests -------------------------------------------------------------------------

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class NewApplicationIn(ApiModel):
    type_code: str = Field(max_length=16)
    first_name: Name
    last_name: Name
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
        ),
    ]


class ChecksIn(ApiModel):
    """Only the fields that are sent are changed."""

    version: int
    fee_paid: bool | None = None
    education_hours: int | None = Field(default=None, ge=0, le=2000)
    background_check: Literal["PENDING", "CLEAR", "FLAGGED"] | None = None


class ActionIn(ApiModel):
    action: str = Field(max_length=32)
    version: int
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class LoginIn(ApiModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserOut(ApiModel):
    """The signed-in user. The password hash is never included."""

    user_id: int
    username: str
    full_name: str | None
    role: str


class TokenOut(BaseModel):
    # OAuth2 requires these exact snake_case names, so no camelCase alias here.
    access_token: str
    token_type: str = "bearer"
