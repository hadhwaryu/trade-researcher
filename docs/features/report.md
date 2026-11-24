# Feature: Report and dashboard

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`, `trade_researcher/desk/report.py`, `trade_researcher/desk/outlook.py`, `trade_researcher/desk/dashboard.py`

## Problem and goal

A terminal table is not enough to judge a call. Each run needs one page per batch, with the decision, the evidence, and the price, and a local page that keeps the older runs.

## Requirements

As-built.

- R1. When a report page is rendered, the app shall include, per ticker, the sentiment board, the timeline, the evidence checklist, what the price has done, what usually follows, the two-week chance, the hype read, and the catalyst view.
- R2. When Street, related links, or top Reddit threads are present, the page shall show them.
- R3. When text from a source contains markup, the page shall escape it.
- R4. When Massive blocks are on the dossier, the page shall include the wire-and-tape rail with deal tags.
- R5. When the dashboard is opened, the app shall show the newest run in the main pane and list the older runs, newest first. (Home view is the desk signal board when `desk.json` exists; see `docs/features/desk-home.md`.)
- R6. When a saved run has no setup counts in `run.json`, the dashboard shall read them from the report HTML.
- R7. The dashboard home URL shall be `http://127.0.0.1:8787/trade-researcher`.

Each run also writes `summary.md`, one markdown file per ticker, one HTML card per ticker (`{TICKER}.html`; see `docs/features/multi-stock-report.md`), and `run.json` under the results directory. The Markdown leads with the code decision (bias, action, usable chance) and a past-calls scorecard; the full brief is not repeated, and analyst notes sit in an appendix. See `docs/features/one-decision-report.md`. `CATALYST_NO_BROWSER=1` skips opening the HTML. The dashboard is a stdlib HTTP server bound to localhost. `datalish` is an alias for the same server. There is no login.

The landing list is seven columns: rank, ticker, price, today's move, decision, usable chance, and a one-line why. A row opens the **full card** (not a separate judgment-first screen): sticky bar to Decision, Evidence, Chatter, and Price, plus Board, Previous, and Next. Card order is the decision box; why (headline, under-the-radar, near-term blip, statements, why/against, Bull/Bear when present, code signals, Radar snippet); Watch / kill (WATCH list plus invalidation); evidence and timeline; Street, chatter, and Massive rail; price chart (three horizon targets) and paths. On the desk board, a ticker click embeds `{TICKER}.html?embed=1` when that file exists (Board / Prev / Next then drive the parent dashboard URL). The theme is light, white with red brand accents. Setup colors stay blue, red, and green by meaning.

## Out of scope

- A public host, accounts, or editing a report in the browser.
- Recomputing a call. The page renders what the run already decided.

## Experience

Leave `trade-researcher --dashboard` running. Refresh after a new run to see it at the top. Click an older run to open it.

## Data and interfaces

Reports default to `~/.trade-researcher/reports/<run folder>/` (`TRADE_RESEARCHER_RESULTS_DIR`, or `CATALYST_RESULTS_DIR` when that is unset). The dashboard at `http://127.0.0.1:8787/trade-researcher` lists those runs and any still under `reports/catalyst/`. It does not fetch market data.

## Security

Report HTML is built from vendor text. R3 requires escaping. The server listens on 127.0.0.1. Paths are constrained to the reports root.

## Verification

`tests/test_outlook.py` for the page, `tests/test_dashboard.py` for the shell, `tests/test_catalyst_massive.py` for the rail.

## Open questions

## How it works

`outlook.build` turns a `CatalystResult` into a `Brief`. `html_report.render` lays out the page. `report.write_reports` writes the files and `track.record` appends the call. `summary.md` and each ticker file lead with `judgment_sentence`; the ticker file adds the chance recipe, the verified checklist, and an appendix. `dashboard.serve` lists run folders and returns the shell plus the selected HTML.
`outlook.build` turns a `CatalystResult` into a `Brief`. `html_report.render` lays out the page. `report.write_reports` writes the files and `track.record` appends the call. Each new run is a folder named like `November 21, 2026 NVDA 7.23.36 PM`: the analysis date, the stocks in rank order (six, then "and N more"), and the America/Denver clock, including seconds so two runs in one minute stay in order. Older folders named `YYYY-MM-DD_HHMMSS` still open. `dashboard.serve` lists both, newest by that clock, and returns the shell plus the selected HTML.

## Tests

- R1 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R2 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R3 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card` (asserts escaped markup)
- R4 → `tests/test_catalyst_massive.py::test_rail_from_dossier_and_html_section`
- R5 → `tests/test_dashboard.py::test_dashboard_page_embeds_latest_and_lists_others`, `tests/test_dashboard.py::test_list_runs_newest_first`
- R6 → `tests/test_dashboard.py::test_setup_mix_from_report_when_run_json_lacks_setup`
- R7 → `tests/test_dashboard.py::test_home_url`

## History

- 2026-10-08 · onboarding · as-built
- 2026-11-21 · readable run folder names (`November 21, 2026 NVDA 7.23.36 PM`); legacy ids still open
- 2026-11-24 · Full brief card: board click iframes `{TICKER}.html`; card adds Watch, blip/near, Bull/Bear, signals, Radar (escaped) · Plan: `.cursor/plans/archive/full-brief-card.md`
