# Report call-first card

## Goal

Reshape the full ticker card (`report.html` / `{TICKER}.html`) into one call-first desk surface: setup, mono metrics, kill, Related above the fold; no outline bureaucracy; dense sections collapsed; type by job. Spec: [docs/features/report-call-first.md](../../docs/features/report-call-first.md) (approved). Presentation only — chance/bias/action unchanged.

## Done when

- R1 → `tests/test_report_call_first.py::test_first_viewport_is_call_metrics_kill_then_related`
- R2 → `tests/test_report_call_first.py::test_related_strip_under_call_above_dense`
- R3 → `tests/test_report_call_first.py::test_one_call_first_surface_no_pre_story_splash`
- R4 → `tests/test_report_call_first.py::test_no_outline_sec_labels_chapters_carry_nav`
- R5 → `tests/test_report_call_first.py::test_dense_sections_start_collapsed_call_open`
- R6 → `tests/test_report_call_first.py::test_type_jobs_semantic_color_low_radius`
- R7 → existing escape / decision-field tests still pass (`tests/test_outlook.py`, honest-card / multi-stock as applicable)
- R8 → `tests/test_report_call_first.py::test_no_remote_assets_shared_tokens_board_untouched` (+ board/workspace tests unchanged)
- R9 → History note in the feature doc at desk-design **4+** (filled at ship)
- Manual: dashboard → full card; call + kill + Related above fold; dense collapsed; board unchanged

## Design

None: single-component presentation change in the report card (shared tokens only if needed). Board and workspace out of scope.

## Security

- Changed HTML/CSS/JS output on the full card (Related hrefs, structure, collapse). Threat: XSS. Mitigation: keep `html.escape` / `_link`; no weakened escape tests. Category 5.
- No new secrets or vendor I/O. Category 8: layout must not imply the model chose chance/bias/action.

## Tasks

- [x] 1. Write failing tests for R1–R2 (first-viewport order + Related under call) in `tests/test_report_call_first.py`.
  Check: `pytest tests/test_report_call_first.py::test_first_viewport_is_call_metrics_kill_then_related tests/test_report_call_first.py::test_related_strip_under_call_above_dense -q` fails for the right reason (Related missing above dense / order wrong).

- [x] 2. ⚠ Implement call-first lead + Related strip under call in `html_report.py` (structure before Street/evidence/price).
  Check: the two R1–R2 tests pass.

- [x] 3. Write failing tests for R3–R5 (one surface, no outline `sec-label` Call/Why/Watch/Evidence/Chatter, dense collapsed by default).
  Check: those three tests fail for the right reason.

- [x] 4. ⚠ Implement one call-first surface (fold Go/No/gates/target into quiet call content; drop outline labels; collapse dense `details` by default; keep sticky chapter nav). Update intentional assertion markers in `tests/test_report_story_visual.py` / judgment outlook tests if structure moved — do not weaken escape or decision-field coverage.
  Check: R3–R5 tests pass; `pytest tests/test_report_call_first.py tests/test_report_story_visual.py tests/test_outlook.py -q` green for judgment/story expectations that remain in scope.

- [x] 5. Write failing test for R6 (serif on setup only / mono metrics / semantic color / radius ≤2).
  Check: that test fails until CSS matches.

- [x] 6. Implement type-job CSS tweaks in `html_report.py` / `desk_css.py` if needed (no new deps).
  Check: R6 test passes.

- [x] 7. Write R7–R8 regression assertions in `tests/test_report_call_first.py` (escape still via existing helpers; shared tokens; no remote assets).
  Check: `pytest tests/test_report_call_first.py -q` all pass; `pytest tests/test_desk_home.py::test_board_and_detail_escape_markup -q` still passes.

- [x] 8. Record desk-design score draft in plan Notes (mark ≥4); leave feature History finalization for `/ship`.
  Check: Notes has a score line; `ruff check trade_researcher/desk/html_report.py trade_researcher/desk/desk_css.py tests/test_report_call_first.py`.

## Docs to update

`/ship` updates: `docs/features/report-call-first.md` (status built, How it works, Tests, History mark), optionally one line in `docs/architecture.md` Decisions if the card hierarchy decision changes. Not `docs/security.md` unless a new threat row appears (none expected).

## Notes

- Desk-design draft mark **4** (Desk): call-first lead with Related under kill; one story surface (no judgment splash); outline sec-labels gone; dense drawers start collapsed; serif reserved for setup (+ ticker head); mono metrics; semantic color; radius 2px. Remaining tells: sticky chapter buttons still slightly chip-like; second Related may still appear inside chatter — acceptable. Confirm in browser on ship.
