# Architecture

```
Browser ──► nginx ──┬─ /       React app
                    └─ /api ─► FastAPI
                                ├─ routers      HTTP in, JSON out
                                ├─ workflow.py  statuses and roles
                                ├─ service.py   every write, one transaction each
                                │    └─ scripting.py ─► scripts/*.js (embedded V8)
                                └─ PostgreSQL
```

## The workflow

```
SUBMITTED ─► IN_REVIEW ─► RECOMMENDED ─► APPROVED ─► license issued or extended
              │    ▲        │    │
              ▼    │        │    └─► DENIED   (also possible from IN_REVIEW)
        INFO_REQUESTED      └─► back to IN_REVIEW

Any open status ─► WITHDRAWN
```

## One approval, step by step

1. The browser sends the action, the comment, and the `version` it was looking at.
2. `service.perform_action` checks the role, then locks the row (`SELECT … FOR UPDATE`).
3. If the version is not the current one, it answers 409 and nothing changes.
4. `ApplicationActionBefore.js` returns any reasons to refuse. They come back as 422.
5. The status changes, the license is issued, an audit event is written, and
   `ApplicationActionAfter.js` supplies the notification.
6. One commit saves all of it.

## Decisions

| Decision | Reason |
| --- | --- |
| The same script answers "may I?" for the screen and enforces it on save | The button and the server cannot disagree |
| Approval repeats the eligibility checks | The record decides, not the earlier recommendation |
| Nobody can approve their own recommendation | Supervisors may cover for reviewers, so roles alone do not separate the duties |
| Checks are frozen once recommended | The supervisor decides on the same facts the reviewer saw |
| Row lock **and** version number | The lock stops simultaneous approvals; the version stops an old screen overwriting newer work |
| One open renewal per license is a partial unique index | It holds even if two clerks click at the same moment |
| Reminder keys contain license, expiry date and threshold | The batch can run twice, or miss a night, without duplicate or lost reminders |
| A database trigger rejects UPDATE, DELETE and TRUNCATE on the audit log | It holds even if the application has a bug |
| Dates use the agency's time zone (`AGENCY_TIMEZONE`) | At 7 p.m. in Texas it is already tomorrow in UTC, and a license would expire a day early |
| One JavaScript engine behind a lock | Several engines running concurrently crashed the process in testing |
| Scripts get JSON and return JSON | They cannot touch the database, files or network, and are easy to test |
| Demo data is created by running the real workflow | Every seeded record obeys the rules and has a complete history |

## How the tests were checked

Each safeguard below was removed on purpose to confirm that a test fails: self-approval check,
row lock, version check, expiry boundary, agency time zone, remaining time on early renewal, and
the audit trigger.
