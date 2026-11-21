# Plan: Desk home

## Goal

Implement [docs/features/desk-home.md](../../docs/features/desk-home.md): localhost dashboard opens on a saved-run signal board with Massive cues and a detail pane; full `report.html` remains the deep read. Hosting stays local only.

## Done when

- R1 → `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe`
- R2 → `tests/test_desk_home.py::test_board_row_columns_and_em_dashes`
- R3 → `tests/test_desk_home.py::test_massive_cues_or_gap_mark`
- R4 → `tests/test_desk_home.py::test_sentiment_and_gaps_on_board`
- R5 → `tests/test_dashboard.py::test_detail_pane_shows_judgment_massive_board_gaps`
- R6 → `tests/test_dashboard.py::test_detail_offers_full_card_link` + existing report card test still passes
- R7 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R8 → existing/updated `test_dashboard_without_reports_says_to_run_catalyst`
- R9 → `tests/test_desk_home.py::test_board_and_detail_escape_markup` (+ detail pane escape asserts)
- R10 → `tests/test_dashboard.py::test_home_url`

## Design

Two options:

1. **Write `desk.json` at report time; dashboard shell renders board + detail** — Dashboard stays a file server; no live vendors. Clear R7. Older runs without `desk.json` fall back to the report iframe.
2. **Enrich only `report.html` landing + keep iframe as the home** — Less new surface, but a real detail pane inside the iframe fights the shell, and Massive cues on the board stay buried in card CSS.

**Recommend 1.** Shared pure builders for Massive cue judgments (reuse the same rules as the wire-and-tape rail) feed both `desk.json` and, where needed, the existing rail HTML.

```mermaid
flowchart LR
  Run[write_reports] --> DeskJSON[desk.json]
  Run --> Report[report.html]
  Dash[dashboard shell] --> DeskJSON
  Dash -->|full card link| Report
```

## Security

Covered by the spec. Extra: `desk.json` is served only under the run path constraints already on `/run/<id>/…` (category 3/5). Escape at HTML render time, not only in JSON. No new secrets.

## Tasks

- [x] 1. Write failing tests for board payload: columns, em dashes, Massive cues/gap, sentiment/gaps, markup fields (R2–R4, R9 data shape)
  - Check: `pytest tests/test_desk_home.py -q` fails on missing module/builders
- [x] 2. Implement `desk_home` builders + write `desk.json` from `write_reports` (reuse Massive judgment rules; no network)
  - Check: `pytest tests/test_desk_home.py -q` passes
- [x] 3. Write failing tests for dashboard home = signal board from `desk.json`, empty state, no Massive call on serve (R1, R7, R8)
  - Check: those new tests in `tests/test_dashboard.py` fail for the right reason
- [x] 4. ⚠ Implement dashboard board home from `desk.json` (fallback iframe if missing); keep loopback `/catalyst-desk` (R1, R8, R10)
  - Check: `pytest tests/test_dashboard.py -q` board/empty/home_url pass
- [x] 5. Write failing tests for detail pane + full-card link + HTML escaping on board/detail (R5, R6, R9)
  - Check: those tests fail for the right reason
- [x] 6. ⚠ Implement detail pane + full-card link into `report.html`; escape all vendor/model strings (R5, R6, R9)
  - Check: `pytest tests/test_desk_home.py tests/test_dashboard.py -q` and `pytest tests/test_outlook.py -q` (report card unchanged)
- [x] 7. Confirm R7 spy and R10; run focused suite + security tests for desk paths
  - Check: `pytest tests/test_desk_home.py tests/test_dashboard.py tests/security -q`

## Docs to update

`docs/features/desk-home.md` (how it works / tests on /ship), `docs/architecture.md` (desk.json + board home), `docs/operations.md` if the open flow changes, `docs/security.md` if a new output row is needed for `desk.json`.

## Notes

Built on `feat/desk-home` from updated `main` (left unrelated `cursor/desk-design-skill`). Focused suite + security: 29 passed, 1 xfailed (known javascript: backlog).

## Status

Done — shipped 2026-11-21.
