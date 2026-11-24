# Plan: Desk researcher UX

## Goal

Make the localhost desk feel like a researcher notebook per [docs/features/desk-researcher-ux.md](../../docs/features/desk-researcher-ux.md): top **Runs | Track record** tabs, a non-distorted board with bias/action/gaps, a bullet ticker workspace, a Track scorecard with followed marks, and a clearer point-form full card — without changing chance/bias/action math or calling vendors from the dashboard.

## Done when

- R1 → `tests/test_dashboard.py::test_shell_has_runs_and_track_tabs`
- R2 → `tests/test_dashboard.py::test_runs_tab_keeps_board_and_workspace_flow` (board home + workspace + full-card control still present)
- R3 → `tests/test_desk_home.py::test_board_primary_columns_do_not_force_sideways_clip`
- R4 → `tests/test_desk_home.py::test_board_row_shows_bias_action_and_gap_count`
- R5 → `tests/test_desk_home.py::test_workspace_uses_bullet_researcher_sections`
- R6 → `tests/test_dashboard.py::test_track_tab_shows_scorecard_from_calls`
- R7 → `tests/test_dashboard.py::test_track_tab_empty_says_so`
- R8 → `tests/test_dashboard.py::test_followed_mark_persists_and_filters` (mark, clear, followed section/filter)
- R9 → `tests/test_outlook.py::test_full_card_point_form_section_hierarchy` (or sibling in `tests/test_report_story_visual.py`)
- R10 → extend existing escape tests in `tests/test_desk_home.py` / outlook for new board/workspace/track/card text
- R11 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive` still passes (extend if new handlers)
- R12 → `tests/security/test_boundaries.py::test_followed_write_stays_under_track` (unsafe id rejected)

## Design

Two UI surfaces, one local store:

```mermaid
flowchart LR
  Shell[dashboard shell tabs] --> Runs[Runs: board + workspace]
  Shell --> Track[Track: scorecard + followed]
  Runs --> DeskJSON[desk.json]
  Track --> Calls[track/calls.jsonl]
  Track --> Followed[track/followed.json or call flag]
  Runs --> FullCard[report.html card polish]
```

**Followed store (recommend):** sibling file `track/followed.json` as a set of stable call keys (e.g. `as_of|ticker` or existing call id fields), not rewriting `calls.jsonl` history. Simpler append/clear; review scoring stays untouched. Alternative: mutate each JSONL row — rejected (harder append-only semantics, messier tests).

**Board bias/action/gaps:** `desk.json` already carries `bias`, `action`, `gap_count`. Promote them into primary scannable cells (or an always-visible primary subline that cannot clip R3 columns), not only buried mosaic text.

**Full card:** presentation-only reflow in `html_report.py` to match workspace section order; no field drops; no math changes.

## Security

- New HTML (tabs, track rows, followed controls, card headings): escape untrusted strings (category 5).
- New write `track/followed.json` (or equivalent): path under results/track; validate key tokens; no secrets (categories 3, 1).
- Loopback file serve only; no new env/secrets; chance/bias/action unchanged (categories 4, 8, 9). Covered in R10–R12 tests above.

## Tasks

- [x] Write failing tests for top **Runs | Track record** tabs and default **Runs** (R1); Runs still serves board/workspace/full-card control (R2)
  - Check: `pytest tests/test_dashboard.py::test_shell_has_runs_and_track_tabs tests/test_dashboard.py::test_runs_tab_keeps_board_and_workspace_flow -q` fails for missing tabs
- [x] Implement shell tabs in `dashboard.py` (Track may be empty placeholder until later tasks; Runs behavior unchanged)
  - Check: those two tests pass; `pytest tests/test_dashboard.py -q` green for prior cases
- [x] Write failing tests for board primary bias/action/gap count and non-clipping primary columns (R3, R4); markup escape on new cells (R10)
  - Check: `pytest tests/test_desk_home.py::test_board_row_shows_bias_action_and_gap_count tests/test_desk_home.py::test_board_primary_columns_do_not_force_sideways_clip -q` fails for the right reason
- [x] ⚠ Implement board column/layout fixes in `desk_home.py` (and shared CSS if needed) so R3–R4 hold
  - Check: those board tests pass; `pytest tests/test_desk_home.py tests/test_desk_visual.py -q`
- [x] Write failing tests for workspace bullet section order Call → Why → Watch/kill → Gaps → Massive cues → Scenarios (R5); escape on section text (R10)
  - Check: `pytest tests/test_desk_home.py::test_workspace_uses_bullet_researcher_sections -q` fails before reflow
- [x] ⚠ Implement bullet researcher workspace in `desk_home.py` (R5); keep suggestions from existing fields only
  - Check: workspace tests pass; `pytest tests/test_desk_home.py -q`
- [x] Write failing tests for Track scorecard (R6), empty track copy (R7), followed mark/clear/filter (R8), followed path confinement (R12); implement Track tab + `track/followed.json` helpers (`track.py`, `dashboard.py`) and keep no-Massive serve (R11)
  - Check: `pytest tests/test_dashboard.py::test_track_tab_shows_scorecard_from_calls tests/test_dashboard.py::test_track_tab_empty_says_so tests/test_dashboard.py::test_followed_mark_persists_and_filters tests/security/test_boundaries.py::test_followed_write_stays_under_track tests/test_dashboard.py::test_serving_desk_does_not_call_massive -q`
- [x] ⚠ Write failing test for full-card point-form hierarchy (R9); implement presentation polish in `html_report.py` without dropping fields or changing chance/bias/action; confirm escape (R10)
  - Check: `pytest tests/test_outlook.py::test_full_card_point_form_section_hierarchy tests/test_report_story_visual.py -q`; `pytest tests/security -q`

## Docs to update

- `docs/features/desk-researcher-ux.md` → built + How it works / Tests / History on `/ship`
- `docs/architecture.md` — Decisions bullet for desk tabs + track tab + followed file
- `docs/security.md` — followed write + Track tab output row if not already covered
- `docs/operations.md` — only if dashboard URL/query for tabs needs an operator note
- AGENTS.md — unchanged unless a new command appears (none planned)

## Notes

If task 7 balloons past one agent run, split Track+followed into a follow-up plan on the same branch before task 8 — do not weaken tests.
