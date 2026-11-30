# Feature: Scheduled scans

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/schedule.py`, `trade_researcher/cli.py`, `trade_researcher/desk/dashboard.py`

## Problem and goal

A person wants today's scans without starting them by hand, and wants each one on the dashboard. Three weekday scans on this Mac match the open and the close. A missed time is skipped. The left side groups a day's runs by time. The dashboard stays on this machine.

## Requirements

- R1. When the schedule is active, the app shall start one scan, not watch mode, at 7:00, 9:00, and 14:15 America/Denver on Monday through Friday.
- R2. When a scheduled start is more than 20 minutes after its slot, the app shall record that slot as missed and shall not scan.
- R3. When a scan that started on time fails, the app shall record the failure, and the next slot shall still be allowed to run.
- R4. When the dashboard lists runs, it shall group them under dates, newest date first.
- R5. When a date is chosen, the dashboard shall list that day's times, newest first.
- R6. When a time that has a report is chosen, the dashboard shall show that run (signal board from `desk.json`, or the report iframe when that file is missing).
- R7. When a slot is missed, the dashboard shall show that time as missed and shall not embed a report for it.
- R8. The dashboard shall keep listening on `127.0.0.1` only.

## Out of scope

- A public host, Railway, GitHub Actions, a private-network login, or a second always-on computer.
- Watch mode, a fourth daily scan, weekend scans, and catch-up scans after a missed slot.
- Changing what a scan decides. Chance, bias, and action stay as they are.

## Experience

Leave `trade-researcher --dashboard` running. On a weekday the Mac runs a scan at the three times above if it is awake. The left side lists dates. Click a date to see that day's times. Click a time to open that run's desk board (or the report iframe for older runs). A missed time is labeled missed and has no report. Refresh the page to see a run that finished while the page was open.

## Data and interfaces

No new secrets. The schedule starts the existing `trade-researcher` scan. Missed and failed slots are local records the dashboard reads. Reports stay under the existing results directory. The home URL stays `http://127.0.0.1:8787/trade-researcher`.

## Security

No new input from the network. The schedule is a local clock. Threat: a missed-slot note is shown in the dashboard HTML. Mitigation: the note is fixed text, and any path or time drawn from a folder name is escaped the way run labels already are. `docs/security.md` category 5 (injection) and category 9 (the server stays on loopback). No new secret or external write.

## Verification

- R1 → a schedule test that the three weekday times are 7:00, 9:00, and 14:15 America/Denver, and that the job is one scan.
- R2 → a test that a start 21 minutes late records missed and does not call the scan.
- R3 → a test that a failed on-time scan is recorded and a later slot is not blocked.
- R4, R5, R6 → `tests/test_dashboard.py` for dates newest first, times under a date, and the report iframe for a chosen time.
- R7 → a dashboard test that a missed slot renders the word missed and no `<iframe>`.
- R8 → the existing home-URL test stays `http://127.0.0.1:8787/trade-researcher`.
- Manual: with the dashboard open, run one scan, refresh, and open that time from its date. A late fake slot shows missed.

## Open questions

---
<!-- Filled by /ship once built. -->

## How it works

`trade-researcher --install-schedule` writes a LaunchAgent whose working directory is the folder you ran it from, so the existing `.env` load still finds the keys. It also deletes `com.catalystdesk.scan.plist` from that LaunchAgents folder when the file is present. The plist is not given the key values. At 7:00, 9:00, and 14:15 America/Denver, Monday through Friday, it runs `trade-researcher --slot`. `run_due` scans when the clock is at most 20 minutes after that slot. Later than that, it appends `missed` to `<results_dir>/schedule/slots.jsonl` and does not scan. A scan that raises appends `failed`. If that date+slot already has a `ran` / `missed` / `failed` row, a later `--slot` returns that status and does not scan or append again (last row wins, same as the dashboard strip). The next fire is a new process, so a failure does not block the next slot. The dashboard groups report folders by date and lists that day's times. A missed or failed slot is a label, not an iframe.

## Tests

- R1 → `tests/test_schedule.py::test_weekday_slots_are_three_scan_times`
- R2 → `tests/test_schedule.py::test_a_late_start_is_missed_and_does_not_scan`
- R3 → `tests/test_schedule.py::test_a_failed_scan_is_recorded_and_the_next_slot_still_runs`, `test_already_failed_slot_is_not_retried_in_the_same_slot`
- R4, R5, R6 → `tests/test_dashboard.py::test_dashboard_page_embeds_latest_and_lists_others`
- R7 → `tests/test_dashboard.py::test_a_missed_slot_says_missed_and_has_no_report`
- R8 → `tests/test_dashboard.py::test_home_url`
- Slot already settled → `test_already_recorded_slot_is_not_rerun_or_remarked_missed`, `test_already_missed_slot_is_not_rescanned`, `test_an_on_time_wake_scans_and_records_ran`

## History

- 2026-11-29 · `fix/schedule-slot-idempotent` · `run_due` is idempotent for an already-recorded date+slot
- 2026-10-09 · `.cursor/plans/archive/scheduled-scans.md` · scheduled-scans
