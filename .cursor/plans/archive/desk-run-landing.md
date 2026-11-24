# Plan: Desk run landing

## Goal

Ship [docs/features/desk-run-landing.md](../../docs/features/desk-run-landing.md): keep run → board → workspace → full card, make same-day runs distinct by time, put Massive mosaic under the ticker so decision columns do not clip, and polish full-card typography/spacing without new scores or decision math.

## Done when

- R1 → `tests/test_dashboard.py::test_run_list_shows_distinct_times_for_same_day_runs`
- R2 → existing `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe` (still passes)
- R3, R4 → `tests/test_desk_home.py::test_board_primary_columns_and_mosaic_under_ticker`
- R5, R6 → existing workspace + `tests/test_dashboard.py::test_detail_offers_full_card_link` (still pass; assert control copy stays clear)
- R7 → `tests/test_outlook.py` full-card field presence (existing story/card tests still pass after polish)
- R8 → `tests/test_desk_home.py::test_board_primary_row_has_no_horizontal_clip_css` (and card CSS assertion in outlook/desk_visual as needed)
- R9 → existing escape tests in `tests/test_desk_home.py` / `tests/test_outlook.py`
- R10 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive` + home URL tests
- R11 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`
- Coverage floor stays 72; `ruff check` clean on touched paths

## Design

Two layout options for R4:

1. **Secondary line in the ticker cell** — one `<tr>` with decision columns only; mosaic chips wrap under the ticker inside `<td class="t">`. Fewest DOM changes; click-row behavior unchanged.
2. **Two `<tr>` per ticker** — primary decision row + mosaic sub-row. Clearer separation; more CSS and click-target care.

**Recommend 1:** matches the spec (“under the ticker”), keeps one `desk-pick` row for navigation, and shrinks column count so ~1280px fits without sideways scroll. Drop mosaic-only `<th>`/`<td>` siblings from the primary table grid; keep sentiment/gaps only if they fit without clipping (otherwise under ticker with mosaic).

```mermaid
flowchart TD
  RunList[Run list date and time] --> Board[Command board primary columns]
  Board --> Mosaic[Mosaic under ticker]
  Mosaic --> Workspace[Ticker workspace]
  Workspace --> FullCard[Full report card polish]
```

## Security

No new inputs, secrets, or external writes beyond the approved spec. Board/card HTML still escapes model/vendor text (category 5). Dashboard stays loopback file-read (3, 9). Chance/bias/action stay code-computed (8). ⚠ `desk/dashboard.py` and `desk/html_report.py` are high-risk paths — presentation only.

## Tasks

- [x] Write failing test: two same-day runs appear in the shell with distinct human-readable times (R1) in `tests/test_dashboard.py`
  - **Done when:** characterization test locks both clocks in the pane (behavior already present)
- [x] ⚠ Fix run-list labeling in `dashboard.py` if the test shows labels are ambiguous (R1)
  - **Done when:** no code change needed; R1 + `test_human_when` / `test_list_runs_newest_first` pass
- [x] Write failing tests: board primary columns match R3; mosaic (and dense tape cues) render under the ticker, not as extra primary-grid columns; CSS for the board does not horizontally clip primary columns (R3, R4, R8) in `tests/test_desk_home.py`
  - **Done when:** tests failed on wide mosaic layout, then locked the new shape
- [x] ⚠ Implement board layout in `desk_home.py` (+ shared desk CSS in `desk_css.py` / shell styles as needed): primary row = R3 columns; mosaic secondary under ticker (R3, R4, R8)
  - **Done when:** the two new board tests pass; `pytest tests/test_desk_home.py -q` green
- [x] Write failing tests for full-card presentation polish markers (spacing/hierarchy/no horizontal clip on card body) while asserting existing fields still appear (R7, R8); confirm workspace still opens before full card and “Open full card” remains (R5, R6)
  - **Done when:** polish test failed pre-change; `test_detail_offers_full_card_link` still passes
- [x] ⚠ Polish full-card typography/spacing/hierarchy in `html_report.py` (and tokens in `desk_css.py` if needed) without dropping fields or changing decision values (R7, R8)
  - **Done when:** card polish tests + outlook/desk_visual pass
- [x] Regression sweep for R2, R5, R6, R9–R11: dashboard board home, workspace, escape, no Massive on serve, empty folder
  - **Done when:** 115 passed on dashboard/desk_home/story/visual/outlook/security; touched-module cov 82%+

## Docs to update

`docs/features/desk-run-landing.md` (status built + How it works / Tests / History at ship). Architecture, security, operations, AGENTS.md unchanged unless ship finds a real doc conflict (then backlog).

## Notes

Doubt (board mosaic under ticker): claim — one primary row with mosaic in the ticker cell fits ~1280px without sideways scroll. Adversary — Kill/Why still wrap badly; sticky columns removed so scroll on tiny screens loses context. Accept: table-layout fixed + wrap; mobile already uses overflow:auto on `.desk-main`.