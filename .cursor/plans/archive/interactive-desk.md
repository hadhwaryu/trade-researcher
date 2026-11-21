# Plan: Interactive desk

## Goal

Ship [`docs/features/interactive-desk.md`](docs/features/interactive-desk.md): turn the saved-run desk home into a command board (overview + Massive mosaic) and a ticker workspace (judgment, mosaic, scenario diagram, suggestions strip), still frozen in `desk.json` and served on loopback.

## Done when

- R1 → `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe` (still board home) + board HTML asserts command-board markers
- R2 → `tests/test_desk_home.py::test_run_overview_strip_counts_and_massive_gaps`
- R3 → `tests/test_desk_home.py::test_board_renders_massive_mosaic_chips`
- R4 → `tests/test_desk_home.py::test_workspace_has_judgment_mosaic_scenarios` (+ dashboard detail test update)
- R5 → `tests/test_desk_home.py::test_suggestions_strip_from_existing_fields_only`
- R6 → `tests/test_desk_home.py::test_workspace_suggestions_strip_and_empty_scenarios`
- R7 → `tests/test_dashboard.py::test_detail_offers_full_card_link` (workspace still links full card)
- R8 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R9 → `tests/test_desk_home.py::test_workspace_escapes_scenario_and_suggestion_markup`
- R10 → `tests/test_desk_home.py::test_interactive_fields_do_not_change_decision_fields`
- R11 → `tests/test_dashboard.py::test_home_url` + assert no SPA asset path
- R12 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_catalyst`

## Design

Two options:

1. **Enrich `desk.json` + stdlib HTML in `desk_home` (recommend).** Add `overview`, per-ticker `scenarios`, `invalidation`, and `suggestions` at write time; `render_board` gains an overview strip and mosaic chip cells; `render_detail` becomes the three-region workspace + suggestions. CSS only in the dashboard shell. No new dependency. Matches R8/R11 and existing desk-home architecture.
2. **New client-side chart library or SPA.** Richer diagrams, but needs a dependency ask, larger surface, and fights out-of-scope “no SPA / no charting dependency.”

Recommendation: option 1. Scenario diagram = HTML/CSS horizontal probability bars from saved labels + probabilities (not a chart lib).

## Security

- New output fields: scenario names/triggers, invalidation, suggestion labels from model/vendor/run fields → escape on render (category 5).
- No new secrets, inputs, or external writes. Dashboard remains file-read / loopback (categories 1–3, 9).
- Suggestions format existing fields only; do not recompute chance/bias/action (category 8).

## Tasks

- [x] 1–7. Payload, board, workspace, R8/R11/R12 — all done.

## Docs to update

- `docs/features/interactive-desk.md`, `docs/architecture.md`, `docs/security.md` — done on /ship.

## Notes

Bugbot: R4 gate marks added to scenario region; suggestions backfill from frozen row fields when array absent.
