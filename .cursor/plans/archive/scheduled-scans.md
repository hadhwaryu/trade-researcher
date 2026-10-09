# Scheduled scans

Spec: docs/features/scheduled-scans.md. Status is approved.

## Goal

Three weekday scans run on this Mac without a terminal left open. A late wake is recorded as missed. The dashboard lists dates, then the times under a date.

## Tasks

- [x] 1. Failing schedule tests.
- [x] 2. Failing dashboard date, time, and missed-slot tests.
- [x] 3. Slot runner and LaunchAgent plist.
- [x] 4. Dashboard sidebar grouped by date and time.
- [x] 5. `pytest tests/test_schedule.py tests/test_dashboard.py` — 10 passed.

## Docs to update

`/ship` marks the spec built, adds the three times and `catalyst --install-schedule` to docs/operations.md, and adds the `day` and `slot` queries to docs/security.md.

## Notes
