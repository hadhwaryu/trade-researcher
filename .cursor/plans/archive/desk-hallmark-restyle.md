# Plan: Desk Hallmark restyle

## Goal
Restyle the localhost desk report and shell (Hallmark app-screen, Cobalt on desk brand) for clearer scanning and keyboard interaction, without changing chance/bias/action or adding deps. Spec: `docs/features/desk-visual.md` (built; R1–R9 preserved).

## Done when
- R1–R9 still map to passing `tests/test_desk_visual.py` (and related escape/dashboard tests).
- New: focus-visible + sentence-case labels + tip shadow token (`test_report_focus_and_sentence_labels`).
- New: board rows keyboard-reachable (`test_board_rows_are_keyboard_reachable`).
- No new dependencies; high-risk HTML escaping unchanged.

## Design
None: single-component visual restyle of shared tokens + report/shell CSS/JS.

## Security
No new secrets or inputs. Escaping paths unchanged (category 5). Layout still must not imply the model chose chance/bias/action (category 8).

## Tasks
- [x] Deal Cobalt; stamp shared tokens in `desk_css.py` (cool paper, `--wash`/`--focus`/`--shadow-tip`, local fonts, radius 2px)
- [x] Restyle report CSS/JS: sentence-case labels, focus rings, judgment primary action, board keyboard + Escape/arrows
- [x] Align shell CSS in `dashboard.py` with shared tokens and sentence-case chrome
- [x] Soften middle-dot meta joins in report generators where Floor 63 fails
- [x] Tests for focus/labels and keyboard board; keep R1–R5 green
- [x] Refresh sample report under `~/.catalyst-desk/.../report.html` for visual check

## Docs to update
- docs/features/desk-visual.md (History)
- None required for architecture/security/operations/AGENTS (presentation-only)

## Notes
- Waive Hallmark 19 (em dash = desk gap glyph); waive 63 for product `Bias · Action` / `Up · Setup` vocabulary; waive Cobalt CDN fonts and 8px radius (desk R8 + desk-design).
- Unrelated WIP stashed on main as `wip-unrelated-before-hallmark-ship` and `wip-remaining-before-hallmark-branch`.
