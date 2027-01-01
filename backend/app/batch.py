"""Scheduled jobs. Run nightly from cron or a container scheduler:

python -m app.batch
"""

from app.db import SessionLocal
from app.service import run_renewal_batch


def main() -> None:
    with SessionLocal() as session:
        result = run_renewal_batch(session)
    print(f"Renewal batch: {result['expired']} expired, {result['reminded']} reminders queued.")


if __name__ == "__main__":
    main()
