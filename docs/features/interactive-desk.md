# Feature: Interactive desk

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/dashboard.py`

## Problem and goal

The localhost desk already freezes a Massive-enriched signal board into `desk.json`, but the UI still reads like a dense table plus a short detail pane. You want a morning command center that becomes a rich ticker workspace on click — Massive mosaic tiles, scenario/path diagrams, and a suggestions strip — so in about ten seconds you know which few names deserve a deep read and why. Chance, bias, and action stay the run’s code-computed values; the dashboard still does not call Massive live.

## Requirements

- R1. When the dashboard has at least one run with `desk.json`, the home view for the selected run shall open on a multi-ticker command board (not the full report card stack), ordered strongest-first as today.
- R2. When the command board is shown, it shall include a run overview strip derived from that run only: at least Go vs No counts, and a compact Massive mosaic summary across tickers (e.g. how many have tone/shorts/peers/rel-vol cues vs gap marks). Missing Massive on a ticker shall count as a gap in that summary, not invent a direction.
- R3. When a board row is rendered, it shall keep today’s decision columns (rank, ticker, price, today, decision, usable chance, why) and show Massive cues as mosaic tiles or compact chip cells (tone, shorts, peers, rel vol, 5D/20D, earnings, trigger/watchlist marks when present). Gap fields shall use an explicit gap mark, not invent values.
- R4. When the user selects a ticker on the board, the desk shall open a ticker workspace pane for that name with three fixed regions: (a) judgment (decision, usable chance, bias/action, gates), (b) Massive mosaic for that ticker (existing cues + detail strip fields already on the payload), and (c) a scenario/path diagram built from the run’s saved scenarios and gate marks.
- R5. When the ticker workspace is open, it shall show a suggestions strip built only from existing run fields (at least: kill/invalidation line when present, failing or soft gates, gap count/labels, and “news since last run” when the strip provides it). The strip shall not invent new advice, scores, or actions beyond those fields.
- R6. When scenario or path data is missing for a ticker, the scenario region shall show an explicit empty state and shall not invent probabilities or path labels.
- R7. When the workspace is open, the desk shall still offer a control to open that ticker’s full `report.html` card (Street, evidence, timeline, chart, outlook). Standalone `report.html` remains the printable deep read.
- R8. When the dashboard serves the desk, it shall read only the selected saved run under the reports root. It shall not call Massive, LLMs, or other vendors from the dashboard process. Any new diagram/suggestion fields shall be written into `desk.json` at report-write time.
- R9. When model or vendor text (headlines, scenario labels, Massive titles, gap strings, suggestion source text) is shown on the board or workspace, the page shall escape it as HTML text.
- R10. Chance, bias, and action shown on the board and workspace shall remain the values already computed for the run; diagrams and suggestions shall not recompute or override them.
- R11. The desk shall remain on loopback only (`127.0.0.1` by default) via the existing stdlib server; home URL stays under `/trade-researcher`. UI stays stdlib HTML/CSS/JS (no SPA framework in this feature).
- R12. When the dashboard has no report, the page shall tell the user to run `trade-researcher` and refresh, and shall not invent board rows or diagrams.

## Out of scope

- Live Massive quotes, mid-day “refresh tape,” WebSockets, or any vendor fetch from the dashboard.
- A React/SPA stack, new charting dependency, or interactive zoom/pan price charts (full card chart stays as today).
- Side-by-side ticker compare; remote/hosted board (see `docs/features/remote-desk-board.md`).
- Editing calls; recomputing chance, bias, or action; LLM-authored “suggestions” beyond formatting existing fields.
- Dark theme as a product goal; splitting `html_report.py` (backlog).

## Experience

Open `trade-researcher --dashboard`. First screen: command board with a run overview strip and Massive mosaic cues on each row — scannable enough to pick the top few names in seconds. Click a row → ticker workspace with judgment, Massive mosaic, scenario/path diagram, and a suggestions strip (kill line, soft gates, gaps, news-since-last-run). Empty scenario data shows a clear empty state. “Open full card” still reaches the deep read. Empty results folder still says to run `trade-researcher` and refresh. After a new CLI run, refresh to update; nothing live-fetches.

## Data and interfaces

- Extend `desk.json` at write time with whatever the workspace needs beyond today’s board/detail: at least scenario/path payloads (labels + probabilities already on the call), invalidation/kill text already on the outlook/decision, and any small run-overview aggregates derived from the same tickers list.
- No new secrets or env vars. No live vendor I/O from the dashboard.
- Dashboard continue to serve board/workspace HTML from that file; full card remains `/run/<id>/report.html#TICKER`.

## Security

- New/changed output: richer `desk.json` and board/workspace HTML including scenario labels and suggestion text from saved run + vendor/model fields. Threat: injection. Mitigation: escape untrusted strings (category 5).
- Dashboard still loopback-only, file-read only under reports root (categories 3, 9). No new secret channel (categories 1–2).
- Diagrams/suggestions must not let model prose set chance, bias, or action (category 8).

## Verification

- R1, R2, R3, R12 → board/overview tests: home is command board; overview strip counts; mosaic/gap marks; empty folder copy.
- R4, R5, R6 → workspace tests: three regions present; suggestions only from existing fields; empty scenario state.
- R7 → control reaches full card; `report.html` still has the deep card stack.
- R8 → serving desk does not call Massive (extend existing spy).
- R9 → markup in scenario/suggestion/Massive text escaped.
- R10 → decision fields unchanged when diagram/suggestion fields are added in fixtures.
- R11 → host/URL and “no SPA framework” assertions (stdlib serve path unchanged).
- Manual: `trade-researcher --dashboard`, scan overview + mosaic, open a ticker workspace, confirm diagram + suggestions, open full card, refresh only after a new run.

## Open questions

---

## How it works

At report write, `desk_home.build` / `write_desk_json` freezes an `overview` (Go/No + Massive cue vs gap tallies) and per-ticker `scenarios`, `invalidation`, and `suggestions` into `desk.json` alongside the existing board fields. `render_board` prefixes the table with the overview strip and paints enrichment/Massive cells as mosaic chips. `render_detail` is the ticker workspace: judgment, Massive mosaic, scenario probability bars with gate marks, and a suggestions strip (kill / failing-or-soft gates / gaps / news). The dashboard shell adds CSS only; it still reads the saved run on loopback and never calls Massive.

## Tests

- R1 → `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe`, `tests/test_desk_home.py::test_command_board_overview_strip`
- R2 → `tests/test_desk_home.py::test_run_overview_strip_counts_and_massive_gaps`, `test_command_board_overview_strip`
- R3 → `tests/test_desk_home.py::test_board_renders_massive_mosaic_chips`
- R4 → `tests/test_desk_home.py::test_workspace_has_judgment_mosaic_scenarios`
- R5 → `tests/test_desk_home.py::test_suggestions_strip_from_existing_fields_only`, `test_workspace_suggestions_strip_and_empty_scenarios`
- R6 → `tests/test_desk_home.py::test_workspace_suggestions_strip_and_empty_scenarios`
- R7 → `tests/test_dashboard.py::test_detail_offers_full_card_link`
- R8 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R9 → `tests/test_desk_home.py::test_workspace_escapes_scenario_and_suggestion_markup`
- R10 → `tests/test_desk_home.py::test_interactive_fields_do_not_change_decision_fields`, `test_enrichment_does_not_change_decision_fields`
- R11 → `tests/test_dashboard.py::test_home_url`, `test_desk_home_shows_signal_board_not_report_iframe` (no SPA paths)
- R12 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`

## History

- 2026-11-21 · `.cursor/plans/archive/interactive-desk.md` · [#14](https://github.com/hadhwaryu/catalyst-desk/pull/14)
