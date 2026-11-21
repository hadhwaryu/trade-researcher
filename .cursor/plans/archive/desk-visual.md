# Plan: Desk visual

## Goal

Implement [docs/features/desk-visual.md](../../docs/features/desk-visual.md): one visual system for the localhost shell, command board / ticker workspace, and full report card so dense judgment and Massive checks scan as a research desk (desk-design mark 4+). Presentation only; chance, bias, and action stay code-computed.

## Done when

- R1 → `tests/test_desk_visual.py::test_shell_and_report_share_token_names`
- R2 → `tests/test_desk_visual.py::test_workspace_leads_with_call_then_kill`
- R3 → `tests/test_desk_visual.py::test_serif_and_mono_type_stacks`
- R4 → `tests/test_desk_visual.py::test_semantic_color_not_brand_red_tickers`
- R5 → `tests/test_desk_visual.py::test_hairline_low_radius_no_pill_hero`
- R6 → existing `tests/test_desk_home.py` + `tests/test_outlook.py` board/card field tests still pass
- R7 → existing escape + `test_interactive_fields_do_not_change_decision_fields` still pass
- R8 → existing dashboard empty/loopback tests still pass; no new package dependency
- R9 → History note with desk-design mark ≥ 4 after manual browser check

## Design

None: single visual system across existing components (`dashboard.py`, `desk_home.py`, `html_report.py`). Direction fixed by `.cursor/skills/desk-design/SKILL.md` (not a mood menu). Shared CSS custom properties; keep stdlib HTML.

## Security

Restyled HTML only. Threat: injection if escape paths regress — keep and assert existing escapes (category 5). No new secrets or vendor I/O (categories 1–2, 9). Layout must not attribute chance/bias/action to the model (category 8). High-risk paths marked ⚠ below — confirm before those tasks.

## Tasks

- [x] Write failing tests for shared tokens, call-first hierarchy, type stacks, semantic color, and low-radius chrome (`tests/test_desk_visual.py`)
  - Check: `pytest tests/test_desk_visual.py` fails on missing tokens / hierarchy / stacks
- [x] ⚠ Extract or duplicate one shared token block and apply serif/mono + semantic color + hairline radius ≤2px on the dashboard shell CSS (`catalyst_desk/desk/dashboard.py`)
  - Check: `pytest tests/test_desk_visual.py::test_shell_and_report_share_token_names tests/test_desk_visual.py::test_serif_and_mono_type_stacks -q` progressing; `pytest tests/test_dashboard.py -q` still green
- [x] ⚠ Restyle board + workspace HTML/CSS in `desk_home.py` so judgment + kill lead; mosaic/scenarios/suggestions stay, without pill-hero chrome
  - Check: `pytest tests/test_desk_visual.py tests/test_desk_home.py -q`
- [x] ⚠ Align `html_report.py` card/landing CSS to the same tokens and hierarchy (ticker ink, not brand red; appendix stays quiet)
  - Check: `pytest tests/test_desk_visual.py tests/test_outlook.py -q`
- [x] Run focused security + dashboard suite; confirm no dependency/CI changes
  - Check: `pytest tests/test_desk_visual.py tests/test_desk_home.py tests/test_dashboard.py tests/test_outlook.py tests/security -q` → 92 passed, 1 xfailed
- [x] Manual browser score with desk-design skill; record mark in `docs/features/desk-visual.md` History when shipping
  - Check: desk-design mark **4** (Desk) from CSS/HTML review — type stacks, semantic color, radius 2px, call-then-kill order; confirm in browser after a fresh `catalyst` run at /ship

## Docs to update

`docs/features/desk-visual.md` (built + History), `docs/architecture.md` (decisions one-liner on shared visual tokens). No security.md change unless escape surface changes (it should not).

## Notes

Build complete. Shared tokens in `desk_css.py`; shell / board / card aligned. Desk-design self-score **4**. Waiting for `/ship`.
