# Feature: README desk design

- Status: built
- Risk: medium
- Key files: `desk/desk_css.py`, `desk/dashboard.py`, `desk/desk_home.py`, `desk/html_report.py` under `trade_researcher/`

## Problem and goal

The [README design reference](../images/desk-board.png) shows a warm paper layout, a compact run rail, and a ticker workspace that leads with the research call. Bring that hierarchy to the live localhost dashboard and the generated HTML reports. The current UI rates 3/5 on the desk-design scale. The call is readable, but the dashboard workspace separates it from the scenario comparison and the saved report uses a different page layout.

## Requirements

- R1. When the dashboard opens on desktop, it shall use the reference’s warm paper palette, serif masthead, narrow run rail, and hairline-bordered content pane.
- R2. When a run is selected, the dashboard shall keep the ranked comparison board and distinguish runs by date and time in the rail.
- R3. When a ticker workspace opens, it shall lead with the ticker, a prominent serif setup, a monospaced chance/bias/action line, and the invalidation if present.
- R4. When a ticker has saved scenarios, the workspace and full card shall show labeled proportional bars and percentages directly after the call and invalidation, before the deeper research sections. Bar direction shall follow the existing desk color conventions.
- R5. When a newly generated `report.html` or `{TICKER}.html` opens directly from disk, it shall use the same visual system and retain its existing report navigation and research sections.
- R6. When the viewport is narrow, the rails and content shall fit the viewport, comparison tables shall scroll within their own region, and ticker navigation shall remain usable by keyboard.
- R7. When a run has missing sources, scenarios, or a failed ticker, the dashboard and reports shall use their existing gap and fallback states with the shared styling.
- R8. When the visual treatment changes, the displayed decision fields and scenario probabilities shall match the values supplied by the existing run and report logic.

## Scope

The localhost dashboard, ticker workspace, and generated full and batch HTML reports. Previously exported HTML remains readable as saved. Existing runs with `desk.json` use the updated dashboard styling when opened in the desk. Remote Worker design and bulk rewriting of archived HTML are outside this proposal.

## Experience

Open the newest saved run, scan the ranked board, then select a ticker. The workspace follows the reference’s call-first layout, with the full card available for the evidence and appendix. The same hierarchy carries through to opening the full ticker HTML directly.

## Data and interfaces

Existing dashboard routes, report filenames, and saved data formats. Reports embed their own styling and work offline. The current report light and dark modes share the updated visual tokens.

## Security

The feature reuses the existing HTML outputs and data. Keep escaping research text and scenario labels under security category 5 and retain the loopback and saved-file boundaries under categories 3 and 9. Vendor access and dependencies stay as configured today.

## Verification

- R1–R4 → Dashboard and workspace rendering tests cover the selected run, call order, and labeled scenario bars with fixture data.
- R5–R7 → Open generated batch and ticker HTML from disk in browser tests. Check keyboard navigation, narrow and wide viewports, and legacy, empty, and failed states.
- R8 → Compare the rendered values to fixture values and run the existing decision and HTML escaping tests.
- Capture desktop and mobile views from the real renderers with synthetic data. Compare with the README reference and meet at least 4/5 on the desk-design scale.

## Open questions

---

## How it works

The dashboard and generated HTML share the paper surfaces, masthead, call typography, and scenario layout. The dashboard opens on the ranked board and renders the selected workspace from `desk.json`. The batch and ticker HTML embed the shared styles for offline viewing. Both ticker views use the same scenario renderer with the run’s existing probabilities.

## Tests

- R1–R3, R5–R6 → Chrome comparison with synthetic output from `write_reports`, using the loopback dashboard and both saved HTML files at 1280px and 390px. Checked the reference hierarchy, keyboard ticker selection, chapter jumps, and viewport overflow. Visual assessment 4/5.
- R2 → `tests/test_dashboard.py::test_run_list_shows_distinct_times_for_same_day_runs`.
- R3–R4, R8 → `tests/test_hallmark_desk.py::test_reference_scenarios_follow_the_call_on_both_ticker_surfaces` and the decision test suite.
- R7 → `tests/test_desk_home.py::test_workspace_suggestions_strip_and_empty_scenarios`, `tests/test_dashboard.py::test_dashboard_serves_a_legacy_run_and_a_new_run`, and `tests/test_multi_stock_report.py::test_ticker_page_escapes_headline_name_and_failure`.

## History

- 2026-12-02 · [README desk design plan](../../.cursor/plans/archive/readme-desk-design.md)
