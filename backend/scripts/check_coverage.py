"""Fail when a critical module is under its floor: python scripts/check_coverage.py coverage.json

The floor for the whole application is fail_under in pyproject.toml.
"""

import json
import sys

FLOOR = 85.0
CRITICAL = [
    "app/api/deps.py",
    "app/core/database.py",
    "app/core/security.py",
    "app/services/auth_service.py",
    "app/services/availability_service.py",
    "app/services/booking_service.py",
    "app/services/projection_service.py",
    "app/services/request_service.py",
    "app/services/review_service.py",
    "app/services/session_service.py",
    "app/workers/outbox_worker.py",
]


def main(path: str) -> int:
    with open(path) as report:
        files = json.load(report)["files"]
    failed = 0
    for name in CRITICAL:
        covered = files[name]["summary"]["percent_covered"] if name in files else 0.0
        ok = covered >= FLOOR
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {covered:5.1f}%  {name}")
    print(f"Critical modules need {FLOOR:.0f}%: {failed} below")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
