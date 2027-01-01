# Licensing Operations Console

A professional-licensing system for agency staff: applications, review, approval, renewal,
applicant notifications, and an audit log the database will not let anyone rewrite.

React + TypeScript, FastAPI, PostgreSQL, and JavaScript event scripts, packaged with Docker Compose.

Every person, license type, fee and rule here is fictional. This is an independent portfolio
project. It is not affiliated with any agency, and it is not built on Accela or any other
commercial licensing product.

## What it does

| Step | Who | What happens |
| --- | --- | --- |
| Apply | Intake | Submits a new application or a renewal, records the fee |
| Review | Reviewer | Records education hours and the background check, asks for more information, recommends |
| Decide | Supervisor | Approves, denies, or returns it. Approval issues or extends the license |
| Renew | Nightly batch | Expires lapsed licenses and queues reminders at 90, 60 and 30 days |
| Account for it | Supervisor | Reads who changed what, when, from which value to which |

## Demo

[![Play the demo video](docs/demo/video-poster.jpg)](docs/demo/licensing-console-demo.mp4)

**[Watch the demo video (.mp4)](docs/demo/licensing-console-demo.mp4)**, 100 seconds, captions, no sound.
Three people sign in with their own accounts and take one application from intake to an issued
license.

Screens are shown as the `supervisor` login unless noted. All data is fictional.

### Sign in

Each person has their own account, and access follows their role:

| Username | Role | Can do |
| --- | --- | --- |
| `intake` | Intake clerk | Submit applications and renewals, record the fee, withdraw |
| `reviewer` | Reviewer | Record education hours and the background check, request information, recommend |
| `supervisor` | Supervisor | Approve, deny or return, run the renewal batch, read the audit log. Can also cover the other two roles |

These demo accounts share the random `DEMO_PASSWORD` created when you first run the app.

![Sign-in page](docs/screenshots/sign-in.png)

### Overview

Open applications at each stage with their average and longest wait, the decisions waiting for
this person, and licenses about to expire.

![Overview with pipeline counts, pending decisions and expiring licenses](docs/screenshots/overview.png)

### Applications

Search by name or number, filter by status, and open a record to work on it.

![Applications list with search and status filter](docs/screenshots/applications.png)

### Add a new application

Choosing a license type shows its fee, required education hours and term.

![New application form filled in for a sales agent license](docs/screenshots/new-application.png)

### Review

When something is not allowed yet, the screen says why before anyone clicks. Shown as `reviewer`.

![A review that cannot be recommended yet, with the reasons listed](docs/screenshots/review-blocked.png)

### Licenses

Find licenses close to expiry, start a renewal, or run the renewal batch.

![Licenses expiring within 90 days with renewal buttons](docs/screenshots/licenses.png)

### Notifications

Messages the system wrote for applicants and license holders, queued for delivery.

![Notifications list with one renewal reminder open](docs/screenshots/notifications.png)

## Run it

You need Docker. On Windows, from this folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

It creates `.env` with random secrets, starts everything, and prints the address and password.

On macOS, Linux or Codespaces:

```sh
bash .devcontainer/init-env.sh        # creates .env with random secrets
docker compose up --build -d --wait
grep ^DEMO_PASSWORD= .env             # users: intake, reviewer, supervisor
```

Then open http://localhost:8080.

## Business rules in JavaScript

The workflow table ([backend/app/workflow.py](backend/app/workflow.py)) says which role may move an
application from one status to another. Everything that depends on the record is an event script
in [backend/scripts](backend/scripts), run in an embedded V8 engine inside the same database
transaction as the change:

| Script | When it runs | What it decides |
| --- | --- | --- |
| `ApplicationActionBefore.js` | Before a status change | Whether to block it, and every reason why |
| `ApplicationActionAfter.js` | After a status change | Which notification the applicant gets |
| `RenewalBatch.js` | Nightly, or on demand | Which licenses expire and who is reminded |

The before/after pattern is common in licensing platforms. The function names and the JSON passed
to them are this project's own.

## SQL reports

[backend/reports](backend/reports) has three hand-written reports: pipeline aging, time spent in each
status (window functions over the audit log), and expirations by month. Each has a PostgreSQL
and a SQL Server version. The PostgreSQL versions are tested against real data. The SQL Server
versions are written for that dialect and checked by a T-SQL parser, but have **not been run on
a SQL Server**.

## Checks

```sh
cd backend && uv run pytest                                  # SQLite, no setup
TEST_DATABASE_URL=postgresql+psycopg://... uv run pytest     # an EMPTY PostgreSQL database
cd frontend && npm run typecheck && npm run lint && npm run test && npm run build
DEMO_PASSWORD=... bash scripts/smoke-test.sh                 # against the running app
DEMO_PASSWORD=... python scripts/e2e.py                      # browser test, three roles
```

The PostgreSQL run adds the tests SQLite cannot do: two supervisors approving at the same moment,
two clerks starting the same renewal, and attempts to rewrite the audit log.

## Known limits

- Notifications are queued in a table. Nothing sends email.
- Staff enter applications; there is no public portal, document upload, or payment processing.
- The nightly batch needs a scheduler: `docker compose exec backend python -m app.batch`.
- The database owner could still disable the audit trigger. A real deployment would give the app a
  separate, less privileged database account.

Design decisions: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Authentication, pagination, styling
and deployment come from my
[Hotel Operations Console](https://github.com/jingzhanAI/hotel-operations-console).
Template attribution: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
