"""The application workflow: statuses, and which role may move between them.

This table is the whole state machine. Conditions that depend on the record (fee
paid, hours met, separation of duties) live in scripts/ApplicationActionBefore.js.
"""

from dataclasses import dataclass

SUBMITTED = "SUBMITTED"
IN_REVIEW = "IN_REVIEW"
INFO_REQUESTED = "INFO_REQUESTED"
RECOMMENDED = "RECOMMENDED"
APPROVED = "APPROVED"
DENIED = "DENIED"
WITHDRAWN = "WITHDRAWN"

OPEN_STATUSES = (SUBMITTED, IN_REVIEW, INFO_REQUESTED, RECOMMENDED)
# Once recommended, the facts the recommendation rests on are frozen.
EDITABLE_STATUSES = (SUBMITTED, IN_REVIEW, INFO_REQUESTED)

ACTIVE = "ACTIVE"
EXPIRED = "EXPIRED"
SUSPENDED = "SUSPENDED"

INTAKE = "intake"
REVIEWER = "reviewer"
SUPERVISOR = "supervisor"


@dataclass(frozen=True)
class Action:
    label: str
    from_statuses: tuple[str, ...]
    to_status: str
    roles: tuple[str, ...]


# A supervisor can cover for a reviewer, which is why approval also checks that the
# approver is not the person who recommended.
ACTIONS: dict[str, Action] = {
    "start_review": Action("Start review", (SUBMITTED,), IN_REVIEW, (REVIEWER, SUPERVISOR)),
    "request_info": Action(
        "Request information", (IN_REVIEW,), INFO_REQUESTED, (REVIEWER, SUPERVISOR)
    ),
    "resume_review": Action("Resume review", (INFO_REQUESTED,), IN_REVIEW, (REVIEWER, SUPERVISOR)),
    "recommend": Action("Recommend approval", (IN_REVIEW,), RECOMMENDED, (REVIEWER, SUPERVISOR)),
    "approve": Action("Approve", (RECOMMENDED,), APPROVED, (SUPERVISOR,)),
    "return_to_review": Action("Return to review", (RECOMMENDED,), IN_REVIEW, (SUPERVISOR,)),
    "deny": Action("Deny", (IN_REVIEW, RECOMMENDED), DENIED, (SUPERVISOR,)),
    "withdraw": Action("Withdraw", OPEN_STATUSES, WITHDRAWN, (INTAKE, SUPERVISOR)),
}

# Who may record which check on an application.
CHECK_ROLES: dict[str, tuple[str, ...]] = {
    "fee_paid": (INTAKE, SUPERVISOR),
    "education_hours": (REVIEWER, SUPERVISOR),
    "background_check": (REVIEWER, SUPERVISOR),
}

# Renewals open this many days before expiry, and stay open this many days after.
RENEWAL_OPENS_DAYS = 90
LATE_RENEWAL_DAYS = 180


def actions_for(status: str, role: str) -> list[str]:
    return [
        name
        for name, action in ACTIONS.items()
        if status in action.from_statuses and role in action.roles
    ]
