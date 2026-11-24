# Plan: Hallmark desk polish + board meta

## Goal

Apply the Hallmark audit fixes to the localhost shell and HTML reports: focus/overflow/tokens, kill dotted call meta, denser board mosaic, align worker board chrome. Presentation only — chance/bias/action formulas untouched. Spec: Hallmark audit 2026-11-24 (app scope).

## Done when

- Focus + overflow-x clip + tip shadow token → `tests/test_desk_visual.py` (or new `tests/test_hallmark_desk.py`) asserts `:focus-visible`, `overflow-x: clip`, `--shadow-tip`
- Call metrics without middle-dot joins → assert `chance` / `bias` / `action` cells or stacked spans, no `chance % · bias`
- Mosaic under ticker is labeled or deferred → board HTML readable at narrow width
- Worker board drops tracked-caps labels → `cd worker && npm test`
- Existing outlook/dashboard/honest-card/security tests still pass
- Coverage floor stays 75

## Design

Shared tokens stay in `desk_css.py`. Shell CSS in `dashboard.py`; report CSS in `html_report.py`. Stamp check form at top of shared CSS. Waive gate 65 (cream + call serif) as desk-design lock.

## Security

No new inputs/secrets. Escape unchanged. High-risk paths `dashboard.py` / `html_report.py` — presentation only.

## Tasks

- [x] T1. Failing tests for focus-visible, overflow-x clip, tip token, no middle-dot call-metrics
  - Check: pytest fails for right reason
- [x] T2. desk_css + shell/report CSS: focus, active, overflow-x clip, --shadow-tip, check stamp + 65 waive
  - Check: T1 chrome asserts green
- [x] T3. Replace dotted chance/bias/action and run/header meta joins with cells/lines
  - Check: call-metrics assert green; update outlook/dashboard string asserts
- [x] T4. Mosaic: labeled chips or move under detail; narrow pin ticker+decision
  - Check: mosaic/narrow test green
- [x] T5. Worker dashboard-render: sentence-case labels, shared-ish tokens, no cream washes
  - Check: `cd worker && npm test` (24 passed)
- [x] T6. Re-render existing report HTML style blocks from current CSS; manual dashboard check
  - Check: open localhost board + one card; sloplint chrome Floor gates cleaner

## Docs to update

`docs/features/desk-visual.md` History (or backlog note). Architecture unchanged unless stamp noted.

## Notes

Stacked on `feat/honest-card` tip so honest-card UI is present while reviewing. Split PR after merge if needed.
