# Plan: desk-redesign

## Goal

Redesign the localhost desk (shell, board, workspace, full card) for call-first clarity, plain wording, and a readable price chart — per [docs/features/desk-redesign.md](../../docs/features/desk-redesign.md). Decision math and field set stay unchanged.

## Done when

- R1 → `tests/test_desk_visual.py::test_shell_and_report_share_token_names` (and any new shared-token assertions)
- R2 → `tests/test_desk_visual.py::test_workspace_leads_with_call_then_kill` (+ board highlight assertions if added)
- R3 → `tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case` (+ chart caption / empty-state assertions)
- R4 → `tests/test_desk_visual.py::test_price_chart_has_path_axes_volume_and_gap` (new)
- R5 → `tests/test_desk_visual.py::test_semantic_color_not_brand_red_tickers`
- R6 → `tests/test_desk_visual.py::test_hairline_low_radius_no_pill_hero`
- R7 → existing `tests/test_desk_home.py` and `tests/test_outlook.py` field coverage still pass
- R8 → escape tests + `tests/test_dashboard.py` empty/loopback; chart tip escape assertion; `pyproject.toml` unchanged for UI deps
- R9 → feature History desk-design mark 4+; Impeccable finish disposition `ship`

## Design

Two options:

1. **Extend `desk_css.py` in place** — keep HTML field structure; tighten tokens, hierarchy classes, chart SVG/CSS, and labels. Lower risk to R7; matches current tests.
2. **Rewrite markup shells** — new section trees in `desk_home` / `html_report`. More freedom, higher chance of dropping fields or breaking embed navigation.

Recommendation: **(1)**. Same data, clearer presentation. Impeccable code-first; direction contract records FIRST VIEWPORT and signature interaction without a comp gate.

```mermaid
flowchart LR
  desk_css[desk_css tokens] --> shell[dashboard shell]
  desk_css --> board[desk_home board/workspace]
  desk_css --> card[html_report card/chart]
  shell --> browser[127.0.0.1 dashboard]
  board --> browser
  card --> browser
```

## Security

None beyond the spec: restyled HTML + chart tip text remain escaped (category 5); no new secrets or vendor I/O; chance/bias/action stay code-owned (category 8). High-risk paths `dashboard.py` and `html_report.py` need explicit care on escape paths.

## Tasks

- [x] 1. Write Impeccable surface brief with direction contract (THESIS, OWN-WORLD, STORY, FIRST VIEWPORT, FORM, FINISH) for the desk Operate surface; ground it in PRODUCT.md + desk-design mark-4 craft floor.
  - Check: brief on disk under `.impeccable/` (or surface-brief write) contains all six contract blocks and names code-first build.

- [x] 2. Write failing tests for R1–R3, R5–R6 clarity/hierarchy/copy (extend `tests/test_desk_visual.py`; assert sentence-case chart legend language and call-metric highlight hooks the redesign will require).
  - Check: `pytest tests/test_desk_visual.py -q` shows new/updated assertions failing for the right reason (missing class/copy), not import errors.

- [x] 3. Write failing tests for R4 chart path/axes/volume/a11y name and gap message; tip/event text escape (R8).
  - Check: `pytest tests/test_desk_visual.py::test_price_chart_has_path_axes_volume_and_gap tests/test_desk_visual.py::test_price_chart_tip_events_are_escaped -q` fails for missing chart chrome / escape until implemented.

- [x] 4. Implement shared token and type updates in `trade_researcher/desk/desk_css.py` so shell and report consume one system (R1, R5, R6 foundation).
  - Check: `pytest tests/test_desk_visual.py::test_shell_and_report_share_token_names tests/test_desk_visual.py::test_semantic_color_not_brand_red_tickers tests/test_desk_visual.py::test_hairline_low_radius_no_pill_hero tests/test_desk_visual.py::test_serif_and_mono_type_stacks -q`

- [x] 5. ⚠ Implement board/workspace hierarchy and plain labels in `trade_researcher/desk/desk_home.py` and shell chrome in `trade_researcher/desk/dashboard.py` (R2, R3); keep escape paths.
  - Check: `pytest tests/test_desk_visual.py::test_workspace_leads_with_call_then_kill tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case tests/test_desk_home.py -q`

- [x] 6. ⚠ Implement card wording and `price_chart` clarity in `trade_researcher/desk/html_report.py` (R3, R4, tip escape).
  - Check: `pytest tests/test_desk_visual.py::test_price_chart_has_path_axes_volume_and_gap tests/test_desk_visual.py::test_price_chart_tip_events_are_escaped tests/test_outlook.py -q`

- [x] 7. Confirm R7/R8 regressions: desk fields, escapes, empty dashboard, no new UI dependency.
  - Check: `pytest tests/test_desk_home.py tests/test_dashboard.py tests/test_desk_visual.py -q` and `git diff -- pyproject.toml` empty for dependency adds.

- [x] 8. Impeccable inspect (desktop/mobile screenshots), finish reviewer → ship disposition, write desk-design mark into feature History (R9); documenter for DESIGN.md when world changed.
  - Check: History note mark ≥4; `.impeccable` finish ship (or disclosed degraded review); `DESIGN.md` present if world replaced.

## Docs to update

- `docs/features/desk-redesign.md` (built + How it works / Tests / History)
- `docs/architecture.md` only if shell/card structure decision changes
- `DESIGN.md` / `.impeccable/design.json` at Impeccable finish
- Not AGENTS.md, security.md, or operations.md unless a new constraint appears

## Notes

(empty)
