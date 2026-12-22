"""Il comando del Container Apps Job: python -m daylog.reminders (ADR-0012)."""

import sys

from daylog import reminders
from daylog.jobs import run_job

if __name__ == "__main__":
    sys.exit(run_job(reminders.run))
