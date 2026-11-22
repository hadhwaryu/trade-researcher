# Plan: Local desk first

## Goal

Make localhost the primary desk: today’s Denver schedule strip + clearer empty-state generate copy, with Cloudflare Worker board parked in docs. Spec: `docs/features/local-desk-first.md` (R1–R7).

## Done when

- R1 → `tests/test_dashboard.py::test_today_schedule_strip_shows_three_denver_slots`
- R2 → same test (or `test_today_schedule_strip_pending_when_no_slot_row`) asserts `pending` when no row
- R3 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_catalyst` (updated) names both commands and omits Worker URL as generate path
- R4 → existing day/run/missed tests in `tests/test_dashboard.py` still pass
- R5 → `tests/test_desk_visual.py` / desk-home call-first tests still pass (no regression)
- R6 → parked wording present in operations, remote-desk-board, backlog (already started; confirm + small docs test or explicit assert in a dashboard/docs check)
- R7 → escape coverage for strip status text + `test_home_url` unchanged

## Design

None: single-component change — `dashboard.py` shell presentation (+ thin helper for today’s slot statuses from `load_slots` / `SLOTS`), docs already partially updated.

## Security

- New HTML: schedule strip from local slot records. Threat: injection via date/slot/status. Mitigation: fixed slot labels from `SLOTS`; status only from allowlisted words (`ran`/`missed`/`failed`/`pending`); `_escape` on any dynamic bits. Category 5.
- No new secrets, network, or host binding. Category 9 unchanged.

## Tasks

- [x] 1. [parallel] Write failing tests for today’s schedule strip (R1–R2) and strengthen empty-state assertions (R3); add escape case if status/date can be dynamic (R7).  
  **Check:** `pytest tests/test_dashboard.py::test_today_schedule_strip_shows_three_denver_slots tests/test_dashboard.py::test_today_schedule_strip_pending_when_no_slot_row tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_catalyst -q` — strip tests fail; empty test fails for missing `catalyst NVDA` / bare `catalyst` until implemented (or fails only the new asserts).

- [x] 2. Implement today’s schedule strip helper + render in `_shell` header/chrome (R1–R2); wire `load_slots` already available to the handler. Do not call Worker/network.  
  **Check:** strip tests from task 1 pass.

- [x] 3. Update empty main-pane / no-reports copy to name `catalyst NVDA` and bare `catalyst`; no Worker URL as generate path (R3). ⚠ `dashboard.py` high-risk path — escape only, no host change.  
  **Check:** `pytest tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_catalyst -q`

- [x] 4. [parallel] Confirm parked docs (R6): finish any missing parked lines in `docs/operations.md`, `docs/features/remote-desk-board.md`, `docs/backlog.md`; do not delete `worker/` or remote-desk workflow. Optional: one assert that those files contain `parked`.  
  **Check:** `rg -n -i 'parked' docs/operations.md docs/features/remote-desk-board.md docs/backlog.md` and `test -d worker/src`

- [x] 5. Regression: day/run expand + missed slot + desk-visual call-first + home URL (R4, R5, R7).  
  **Check:** `pytest tests/test_dashboard.py tests/test_desk_visual.py tests/test_desk_home.py -q`

- [x] 6. Mark spec `built` fields only at ship time; for build end, set feature History note pending ship. Manual: `catalyst --dashboard` strip + empty folder copy.  
  **Check:** manual glance against Done when; `ruff check catalyst_desk/desk/dashboard.py tests/test_dashboard.py`

## Docs to update

- `docs/features/local-desk-first.md` (status → built at /ship; How it works / Tests / History)
- `docs/operations.md` (park — may already be done)
- `docs/features/remote-desk-board.md` (park — may already be done)
- `docs/backlog.md` (park row — may already be done)
- `docs/architecture.md` only if shell description needs one line about the schedule strip

## Notes

Worktree: `/Users/hadhwaryu/Desktop/Heman_Projects/Trading/catalyst-desk-local-desk` on `feat/local-desk-first-ux`. Park docs partially applied before build. Shipped 2026-11-21.
