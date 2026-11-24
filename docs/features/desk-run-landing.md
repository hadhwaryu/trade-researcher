# Feature: Desk run landing

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/dashboard.py`, `trade_researcher/desk/html_report.py`

## Problem and goal

After several Trade Researcher runs, the localhost desk still feels like static HTML: run times are easy to miss, the board table can clip or force sideways scroll, and the full ticker card is harder to scan than it should be. Day one keeps today’s flow (pick a run → board → ticker workspace → full card) but makes each run’s time obvious, fits the important board columns without clipping, and tightens full-card typography and section hierarchy so a five-stock run is readable without much scrolling.

## Requirements

- R1. When the dashboard lists saved runs, each entry with a report shall show a human-readable run time (date and clock, same timezone labeling as today’s list) so two runs on the same day remain distinct at a glance.
- R2. When a run with `desk.json` is selected, the main pane shall open on the existing multi-ticker command board (not the full card stack), ordered strongest-first as today.
- R3. When a board row is rendered, the primary row shall show at least: rank, ticker, price, today’s session move, decision (`display_setup`), usable chance (`usable_text`), and a one-line why (headline or em dash). Missing price or move shall be an em dash, not zero.
- R4. When Massive (or other mosaic) cues are shown on the board, they shall sit on a secondary line under the ticker (or an equivalent non-clipping layout), so the primary decision columns in R3 do not require horizontal scrolling at a typical laptop width (~1280px content area) and are not cut off by overflow hidden on the table.
- R5. When the user selects a ticker on the board, the desk shall open the existing ticker workspace (judgment, Massive mosaic, scenarios/suggestions as today), not jump straight past it to the full card.
- R6. When the ticker workspace is open, it shall offer one clear control to open that ticker’s full report card (`/run/<id>/report.html#TICKER` or equivalent).
- R7. When the full ticker card is rendered (dashboard link or standalone `report.html` / `{TICKER}.html`), typography, spacing, and section hierarchy shall keep every field already shown today somewhere on that card (or behind that section’s existing expand control), with no new scores, sources, or recomputed chance/bias/action.
- R8. When the full card or the board table is shown at a typical laptop width (~1280px), the page shall not force horizontal scrolling for the primary content (board primary columns or card body); long why/headline text shall wrap or clamp without clipping adjacent columns.
- R9. When model or vendor text (headlines, Massive titles, scenario/suggestion text, gap strings) is shown after this change, the page shall still escape it as HTML text.
- R10. When the desk is served, it shall remain loopback-only stdlib HTML/CSS/JS under `/trade-researcher`, read only the selected saved run under the reports root, and shall not call Massive, LLMs, or other vendors from the dashboard process.
- R11. When the dashboard has no report, the page shall tell the user to run `trade-researcher` and refresh, and shall not invent board rows.

## Out of scope

- Live refresh, WebSockets, React/SPA, new chart libraries, remote Worker board UI changes, editing calls, or recomputing chance, bias, or action.
- Skipping the ticker workspace to open the full card on first click.
- Replacing the dashboard shell with `report.html` as the primary home.
- Aggressive reordering or new collapse behavior beyond what `report-story-visual` already shipped (presentation polish only on the card).
- Splitting `html_report.py` (backlog refactor).

## Experience

Open `trade-researcher --dashboard` after several runs (e.g. `--top 5` twice). The run list shows distinct date/time entries. Selecting a run shows the command board: decision columns readable without sideways scroll; Massive cues under the ticker. Click a row → workspace. One clear control opens the full card, which reads cleaner (type, spacing, hierarchy) with the same fields. Empty results folder still says to run `trade-researcher` and refresh.

## Data and interfaces

Presentation and layout changes in `desk/dashboard.py`, `desk/desk_home.py`, `desk/html_report.py`, and shared desk CSS tokens as needed. No new secrets, env vars, or required `desk.json` schema fields. Chance, bias, and action stay the run’s code-computed values.

## Security

- Changed output: board/workspace/full-card HTML/CSS (and possibly light JS for layout). Threat: injection via model/vendor strings in new markup. Mitigation: keep existing `html.escape` paths; do not weaken escape tests (`docs/security.md` category 5).
- Dashboard stays loopback file-read under the reports root (categories 3, 9). No new secret channel (categories 1–2).
- Layout/CSS/JS must not recompute or override chance, bias, or action (category 8).

## Verification

- R1 → dashboard/run-list tests: two same-day runs show distinct human-readable times.
- R2, R3, R5, R6, R11 → extend existing desk-home / dashboard tests (board home, columns/em dashes, workspace, full-card link, empty folder).
- R4, R8 → unit or e2e assertions that primary board markup separates mosaic from the primary columns (e.g. mosaic not in the same clipped cell row as decision columns) and that board/card CSS does not set `overflow-x: hidden` in a way that cuts primary columns; optional Playwright smoke at ~1280px for no horizontal overflow on board primary content.
- R7 → outlook/full-card tests: existing fields still present after polish; no new decision math.
- R9 → existing escape tests still pass (board, workspace, card).
- R10 → existing “serving desk does not call Massive” and loopback/home URL tests still pass.
- Manual: run twice with a few tickers, open dashboard, confirm run times, scan board without sideways scroll, open workspace then full card, confirm readability.

## Open questions

---

## How it works

The dashboard run pane already labels each run with `human_when` (date · clock · timezone). The command board’s primary table is rank, ticker, price, today, decision, usable, why, and kill. Massive/tape cues (rel vol, returns, earnings, trigger, tone, shorts, peers, sentiment, gaps) render in a `mosaic-under` flex row inside the ticker cell so the grid stays `width: 100%` with `table-layout: fixed` instead of `width: max-content`. Long mosaic and decision strings wrap or stay clipped inside their cells (`overflow: hidden` on the ticker cell; no `nowrap` chips). Row click still opens the ticker workspace; “Open full card” still links to `/run/<id>/report.html#TICKER`. The full card wraps story content in `.card-story` (readable measure, `overflow-wrap`, `minmax(0,1fr)` grids) without dropping fields or changing chance, bias, or action.

## Tests

- R1 → `tests/test_dashboard.py::test_run_list_shows_distinct_times_for_same_day_runs`
- R2 → `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe`
- R3, R4 → `tests/test_desk_home.py::test_board_primary_columns_and_mosaic_under_ticker`
- R5, R6 → `tests/test_dashboard.py::test_detail_offers_full_card_link`
- R7, R8 → `tests/test_report_story_visual.py::test_full_card_polish_readable_measure_no_horizontal_clip`, `tests/test_desk_home.py::test_board_primary_row_has_no_horizontal_clip_css`, `tests/test_desk_home.py::test_board_mosaic_chips_cannot_paint_over_neighbors`
- R9 → `tests/test_desk_home.py::test_board_and_detail_escape_markup`, `test_workspace_escapes_scenario_and_suggestion_markup`, `tests/test_board_renders_massive_mosaic_chips` (escaped why)
- R10 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R11 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`

## History

- 2026-11-24 · `.cursor/plans/archive/desk-run-landing.md` · desk-run-landing
