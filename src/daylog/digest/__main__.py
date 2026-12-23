"""Il comando del Container Apps Job: python -m daylog.digest (ADR-DAY-010)."""

import argparse
import sys
from functools import partial

from daylog import digest
from daylog.jobs import run_job

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m daylog.digest")
    parser.add_argument("--subito", action="store_true", help="anche se a Roma non sono le 7")
    args = parser.parse_args()
    sys.exit(run_job(partial(digest.run, any_time=args.subito)))
