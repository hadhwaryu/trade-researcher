# Plan: Desk readability

## Goal

Make the shell, signal board, and report card easier to read inside the desk-design system in [docs/features/desk-visual.md](../../docs/features/desk-visual.md). Larger type, sentence-case labels, serif for the call, mono only on figures. Chance, bias, and action stay the numbers the run already computed.

## Done when

- Readable type and sentence-case labels → `tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case`
- Scenario bar color follows up / down / flat → `tests/test_desk_visual.py::test_scenario_bar_color_follows_direction`
- Card gates stack as rows → `tests/test_desk_visual.py::test_card_gates_stack_as_rows`
- Existing visual, home, outlook, dashboard, and security tests still pass
- Coverage floor stays 72

## Design

None: single visual system already shared by `dashboard.py`, `desk_home.py`, and `html_report.py`. Direction stays the one in `.cursor/skills/desk-design/SKILL.md`.

## Security

No new inputs, secrets, or external writes. Vendor and model text stay escaped (category 5). Chance, bias, and action stay code-computed (category 8). `dashboard.py` and `html_report.py` are high-risk paths; this plan changes presentation only.

## Tasks

- [x] Write failing tests for readable type, sentence-case labels, and a colored session move (`tests/test_desk_visual.py`)
  - Check: `pytest tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case` fails on uppercase labels
- [x] ⚠ Raise type, drop tracked caps, and keep serif / mono / semantic color on the shell and the report (`desk_css.py`, `dashboard.py`, `html_report.py`, `desk_home.py`)
  - Check: `pytest tests/test_desk_visual.py tests/test_desk_home.py tests/test_outlook.py tests/test_dashboard.py tests/security -q`
- [x] Write failing tests for flat scenario bars and stacked card gates
  - Check: those two tests fail before the CSS and class fix
- [x] Color scenario bars up / down / flat, and lay tradability gates out as rows
  - Check: `pytest tests/test_desk_visual.py::test_scenario_bar_color_follows_direction tests/test_desk_visual.py::test_card_gates_stack_as_rows -q`

## Docs to update

`docs/features/desk-visual.md` History. Architecture, security, operations, and AGENTS.md stay as they are.

## Notes
