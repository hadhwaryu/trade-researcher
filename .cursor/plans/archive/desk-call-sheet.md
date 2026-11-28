# Plan: Desk call sheet (critique top 3)

## Goal

Close the Impeccable critique top 3 for the localhost desk (hard Call Sheet: board = product): distill the command board, open lean workspace on ticker click instead of iframe-by-default, and label chance as one consistent usable/raw pair. Then polish against the critique snapshot.

Critique: `.impeccable/critique/2026-11-28T04-33-18Z__trade-researcher-desk-dashboard-py.md` (18/40). Scope excludes Track Follow wallpaper and equal-tile card restyle beyond chance labeling.

## Done when

- Board HTML has columns `# · Ticker · Price · Today · Decision · Chance · Gaps · Why` (no Bias/Action columns; mosaic not under every ticker cell).
- Ticker click with `desk.json` present renders `desk_home.render_detail` workspace first; full card is an explicit link (iframe only if no desk/workspace path).
- Chance on board, workspace, and card uses the same labels: `usable N%` and `raw N%` when both exist (no bare conflicting percents).
- Tests prove the three behaviors; `pytest` for touched modules passes; security escape tests still pass.
- Polish: critique Priority Issues for those three are addressed; snapshot closed or noted if fingerprint moved.

## Design

Two options for ticker click (P0 layout):

| | A. Workspace-first | B. Keep iframe, slim card |
|---|---|---|
| Behavior | Prefer `render_detail`; link “Full card” | Keep embed; strip card chrome |
| Pros | Matches Call Sheet; one scroll; Ask stays with content | Less churn to saved HTML |
| Cons | Full card one click away | Dual IA remains; Ask still outside iframe |
| Security | Same escape paths; no new inputs | Same |

**Recommendation: A.** Critique + DESIGN.md North Star (“board = product”).

Board distill and chance clarify are single-surface presentation changes inside existing HTML builders (no new data shapes).

```mermaid
flowchart LR
  Board[Command board] -->|ticker click| Workspace[Lean workspace]
  Workspace -->|Full card link| Card[Ticker HTML]
  Board -.->|no desk.json| Card
```

## Security

- Changed output: restyled board/workspace HTML and chance labels (still escaped ticker/model/vendor text). Threat: XSS via labels. Mitigation: keep `html.escape` / existing helpers; do not weaken `tests/security` (docs/security.md category 5).
- No new secrets, routes, or vendor I/O. Dashboard stays loopback-only.
- Layout must not imply the model chose chance/bias/action (category 8): bias/action remain in Decision cell / workspace metrics, not dropped from the product—only removed as redundant board columns.

## Tasks

- [x] 1. Write failing tests: board columns omit Bias/Action; mosaic not required under ticker; Why one-line/ellipsis OK; Decision still shows setup.
  - Check: `pytest tests/test_outlook.py tests/test_desk_visual.py -k board -q` fails on new assertions (or new test file fails).

- [x] 2. Implement board distill in `desk_home.render_board` (+ CSS in `dashboard.py` if mosaic-under removed).
  - Check: new board tests pass. ⚠ `dashboard.py` if CSS touched.

- [x] 3. Write failing tests: with desk.json + ticker card file present, `_main_pane` / dashboard ticker view contains workspace markers (e.g. `workspace-judgment` / `desk-detail`) and does **not** default to embed iframe; includes a Full card link.
  - Check: targeted pytest fails.

- [x] 4. Implement workspace-first in `dashboard.py` `_main_pane` (prefer `render_detail`; Full card link to card/`?embed` or `/run/.../TICKER.html`). ⚠ high-risk.
  - Check: workspace-first tests pass; existing embed security tests still pass.

- [x] 5. Write failing tests: board Chance cell and workspace call metrics show `usable` / `raw` labels consistently (same strings as card call line where applicable).
  - Check: targeted pytest fails.

- [x] 6. Implement chance clarify in `desk_home` (+ `html_report` call metrics only if needed for label parity). ⚠ `html_report.py` if touched.
  - Check: chance label tests pass.

- [x] 7. Polish pass: keyboard-activate `desk-pick` rows (Enter/Space) or real links; fix clipped Ask label if still broken; run `impeccable detect` on touched files; close critique snapshot if Priority Issues in scope are done.
  - Check: `pytest tests/security tests/test_outlook.py tests/test_desk_visual.py tests/test_report_ask.py -q` green; detect notes in plan Notes.

## Docs to update

- `DESIGN.md` — board column list / workspace-first if prose drifts (ship).
- `docs/features/desk-redesign.md` History — note critique follow-up (optional one line).
- Not: architecture, security (no new categories), AGENTS.md, operations.

## Notes

- Built on `origin/main` tip after sync (includes #51 / #52).
- Detect after polish: advisory `design-system-font-size` only (pre-existing ramp vs denser desk); no new blocking rules.
- Critique snapshot close: target file fingerprint changed during build; close may report stale — re-run `/impeccable critique` after ship for a fresh score.
- Out of scope this PR: Track Follow wallpaper; full equal-tile card quieter pass.
