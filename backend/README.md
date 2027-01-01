# Licensing Operations Console API

Interactive documentation: http://localhost:8000/docs while the server runs.

| Path | Purpose |
| --- | --- |
| `app/workflow.py` | Statuses, actions, and the roles that may use them |
| `app/service.py` | Every write: submit, check, decide, renew, nightly batch |
| `app/scripting.py` | Runs the JavaScript files in `scripts/` |
| `app/routers/` | HTTP endpoints |
| `app/batch.py` | `python -m app.batch`, the nightly job |
| `app/seed.py` | Fictional demo data |
| `app/users.py` | Staff accounts from the command line |
| `reports/` | SQL reports for PostgreSQL and SQL Server |
| `alembic/` | Database migration, including the audit trigger |

Run without Docker, with PostgreSQL available and `DATABASE_URL` and `JWT_SECRET` set:

```sh
uv sync
uv run alembic upgrade head
DEMO_PASSWORD=pick-one-here uv run python -m app.seed
uv run uvicorn app.main:app --reload
```
