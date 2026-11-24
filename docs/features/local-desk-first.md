# Feature: Local desk first

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/dashboard.py`, `tests/test_dashboard.py`

## Problem and goal

Cloudflare Worker work pulled focus away from the desk that already works: localhost reports that persist, a day/run list you can expand, and a signal board you can scan. You want the Mac desk to be the primary product again — generate manually or via scan, see today’s schedule, keep history — while the remote Worker board is parked (code kept, not deleted). Chance, bias, and action stay run-computed. Done means the local shell makes schedule + how to generate obvious, without a second cloud UI pass.

## Requirements

- R1. When the local dashboard shell is rendered, it shall show today’s America/Denver weekday slots **7:00**, **9:00**, and **14:15** in one strip, each labeled with status `ran`, `missed`, `failed`, or `pending` from the existing local schedule records (`load_slots` / slot semantics), without calling Cloudflare or the Worker.
- R2. When a slot has no local schedule row yet for today, that slot in the strip shall show `pending` (not invent a board or a successful run).
- R3. When the dashboard has no reports, the main empty state shall tell the operator to run both `trade-researcher NVDA` (named tickers) and bare `trade-researcher` (scan, then deep on the best names), and shall not present the Cloudflare Worker URL as the way to generate or read reports.
- R4. When the runs pane lists dates and times, choosing a date shall still expand that day’s runs (and missed/failed slot notes), and choosing a run with a report shall still open that run’s board or report — same behavior as `docs/features/scheduled-scans.md` R4–R7.
- R5. When a run with `desk.json` is shown, the command board shall still lead with ticker, setup, and usable chance · bias · action before secondary mosaic/cues (no regression of `docs/features/desk-visual.md` call-first hierarchy).
- R6. When this feature ships, `docs/operations.md` and `docs/features/remote-desk-board.md` shall state that the Cloudflare Worker **board** is **parked** (no further Worker UI work; code and Actions produce may remain). `docs/backlog.md` shall carry a parked ops row. The `worker/` tree and remote-desk workflow shall not be deleted by this feature.
- R7. When schedule status or empty-state copy is rendered, the page shall escape dynamic strings as HTML text; the desk shall remain on `127.0.0.1` under `/trade-researcher` with no new dependency.

## Out of scope

- Deleting, undeploying, or rewriting the Cloudflare Worker; closing unrelated PRs; changing GitHub Actions scan produce beyond doc notes.
- Restyling `report.html` as a new visual pass (desk-visual already at mark 4); React/SPA; live Massive from the dashboard.
- Recomputing chance, bias, or action; new scores or sources.

## Experience

Open `trade-researcher --dashboard`. Header (or adjacent chrome) shows today’s three slots and their status. Left: dates expand to runs as today. Main: newest board, call-first. No reports: empty copy names `trade-researcher NVDA` and `trade-researcher`. Cloudflare is not part of the daily path; docs say the Worker board is parked.

## Data and interfaces

No new env vars or secrets. Reuse `trade_researcher/desk/schedule.py` `load_slots` and existing slot folder semantics. Presentation changes in `dashboard.py` (and tests). Docs only for park. New reports sit directly under `~/.trade-researcher/reports/`. A run still under `reports/catalyst/` still opens.

## Security

- New/changed output: schedule strip HTML from local slot records + empty-state copy. Threat: injection if status/date strings are unsanitized. Mitigation: escape dynamic values (category 5).
- No new network from the dashboard; loopback only (category 9). No new secrets (categories 1–2). Chance/bias/action unchanged (category 8).

## Verification

- R1, R2 → dashboard tests: today’s strip shows three times; missing row → `pending`; known missed/failed/ran labels from fixtures.
- R3 → empty-results test asserts both command strings and no Worker URL as the generate path.
- R4 → existing scheduled-scans / dashboard day-run tests still pass.
- R5 → desk-visual / desk-home call-first tests still pass.
- R6 → docs contain the parked wording (or a small docs assertion if the repo already patterns that); manual read of operations + remote-desk-board + backlog.
- R7 → escape + `home_url` loopback tests.
- Manual: with `trade-researcher --dashboard` open, confirm the strip, expand a day, open NVDA board; with empty folder, confirm both generate commands.

## Open questions

---

## How it works

`dashboard.today_slot_statuses` maps today’s Denver `SLOTS` (7:00, 9:00, 14:15) onto local schedule rows (`ran` / `missed` / `failed`); missing rows are `pending`. `_schedule_strip_html` renders that into the shell header. Empty main pane copy names `<code>trade-researcher NVDA</code>` and bare `<code>trade-researcher</code>`. Docs park the Cloudflare Worker board; `worker/` stays in the repo.

## Tests

- R1 → `tests/test_dashboard.py::test_today_schedule_strip_shows_three_denver_slots`
- R2 → `tests/test_dashboard.py::test_today_schedule_strip_pending_when_no_slot_row`
- R3 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`
- R4 → `tests/test_dashboard.py` day/run/missed tests (existing)
- R5 → `tests/test_desk_visual.py`, `tests/test_desk_home.py` (regression)
- R6 → `tests/test_dashboard.py::test_remote_worker_board_is_parked_in_docs`
- R7 → `tests/test_dashboard.py::test_schedule_strip_ignores_unknown_status_as_pending`, `test_home_url`

## History

- 2026-11-21 · `.cursor/plans/archive/local-desk-first.md` · local-desk-first (schedule strip + empty copy + park Worker board)
