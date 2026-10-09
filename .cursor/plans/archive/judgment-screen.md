# Judgment screen

Spec: docs/features/judgment.md. Status is approved.

## Goal

A row click shows Go or No, the three gates, the headline, and the about-two-week target. The full card opens only when asked. Requirements are R1–R11.

## Done when

- R1, R2, R3 → `tests/test_outlook.py::test_judgment_says_go_only_for_setup`
- R4, R5 → `tests/test_outlook.py::test_judgment_lists_the_three_gates_or_none`
- R6, R7, R8 → `tests/test_outlook.py::test_judgment_expects_the_headline_and_two_week_target`
- R9 → existing `test_the_report_page_tells_the_story_card_by_card` still passes
- R10, R11 → `tests/test_outlook.py::test_row_opens_judgment_before_the_full_card`
- Manual: refresh the dashboard after a new run, open a Setup name and a Wait name, and confirm the longer horizons appear only after Full card

## Tasks

- [x] 1. Failing Go/No, gate, headline, and two-week target tests.
- [x] 2. Failing test that a row opens judgment before the full card.
- [x] 3. Implement the judgment screen and show-full toggle.
- [x] 4. `pytest tests/test_outlook.py` — 40 passed.

## Docs to update

`/ship` marks docs/features/judgment.md built and adds one sentence to docs/features/report.md.

## Notes
