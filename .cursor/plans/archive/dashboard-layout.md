# Dashboard layout

User approved [docs/features/dashboard-layout.md](docs/features/dashboard-layout.md) on 2026-10-08. Build set the status to `approved`.

## Goal

Make a run scannable, then navigable, using fields the report already has. Requirements are R1–R10 in the spec.

## Done when

- R1, R2, R5 → updated `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card` plus `test_landing_price_and_today_are_em_dashes_when_missing`
- R3, R4 → `test_landing_why_is_the_headline_and_escapes_markup`, `test_landing_why_is_an_em_dash_when_the_headline_is_empty`
- R6, R7 → `test_card_shows_horizon_targets_and_unique_jumps`
- R8 → `test_a_source_with_no_data_has_no_direction`
- R9 → existing `tests/test_dashboard.py::test_dashboard_page_embeds_latest_and_lists_others` still passes
- R10 → `test_dashboard_without_reports_says_to_run_catalyst`
- Manual: `catalyst --dashboard`, newest run does not scroll sideways, each jump lands, empty folder says to run `catalyst` and refresh

## Design

None: single-component change. [catalyst_desk/desk/dashboard.py](catalyst_desk/desk/dashboard.py) already iframes `/run/<id>/report.html`, so [catalyst_desk/desk/html_report.py](catalyst_desk/desk/html_report.py) `render` is the only layout. Rank stays `summary_rows` (strength, then verified). Usable chance stays `Decision.usable_text()`. Decision stays `display_setup`. Why stays `card.headline`.

Section jumps are buttons, not links. `fromHash` treats any hash that is not a ticker id as "back to the board", so an `href="#PCVX-decision"` would close the card. The ticker hash stays `#TICKER`. The button calls `scrollIntoView` on `{ticker}-decision|evidence|chatter|price`.

## Security

The why cell is a new place model text is written. Threat: a headline such as `<b>` becomes HTML. Mitigation: the existing `escape()` in `html_report.py`, same as the lead line. Category 5 (injection), proved by R4. No new input, secret, or outbound call. Chance, bias, and action stay in `decision.py` (category 8). The server stays on `127.0.0.1` and still only reads report files (category 9).

## Tasks

- [x] 1. Set the spec status to `approved`.
- [x] 2. Write failing landing tests (R1–R5) in `tests/test_outlook.py`.
- [x] 3. Write failing card tests (R6–R8) in the same file.
- [x] 4. Lock the empty dashboard (R10) in `tests/test_dashboard.py`.
- [x] 5. Implement the landing list and the why clamp in `html_report.py`.
- [x] 6. Implement the jump bar, section ids, and horizon targets on the card.
- [x] 7. `pytest tests/test_outlook.py tests/test_dashboard.py` — 42 passed.

## Docs to update

`/ship` updates `docs/features/dashboard-layout.md` (status `built`, bottom half) and one sentence in `docs/features/report.md` for the seven-column landing and the jump bar. None for `docs/architecture.md`, `docs/security.md`, `docs/operations.md`, or `AGENTS.md`.

## Notes
