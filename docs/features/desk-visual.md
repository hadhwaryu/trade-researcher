# Feature: Desk visual

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_css.py`, `trade_researcher/desk/dashboard.py`, `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/html_report.py`

## Problem and goal

The interactive desk already packs judgment, Massive mosaic, scenarios, gates, and suggestions into the board and workspace, but the shell and HTML card still read like a generated report (system fonts, pill chrome, soft radii, brand-red tickers). You want a modern research desk: dense information that scans in seconds, with clear hierarchy so the call and the checks land first — without dropping data or inventing new scores. Done means the heman-design skill (formerly desk-design) scores the surface at **4 or higher**.

## Requirements

- R1. When the dashboard shell and the report card are rendered, they shall share one named token block (ink, muted ink, line, up, down, good/gap, type stacks for words vs numbers) so the board, workspace, and full card do not look like two products.
- R2. When a board row or ticker workspace is shown, the first read shall be ticker, decision/setup (`Bias / Action`), usable chance / bias / action as separate metrics (not middle-dot joins), then the kill/invalidation line when present — before mosaic chips, scenario bars, or suggestions.
- R3. When prices, chances, ranks, or other numeric fields are shown on the board, workspace, or card, they shall use a monospace / tabular-nums face distinct from body copy; the setup sentence shall use a local serif stack (no font CDN).
- R4. When up/down/gap/pass state is shown, color shall be semantic only (up blue, down red, pass green, gap muted). Ticker symbols shall not use brand red; brand red appears at most once on the shell product name.
- R5. When data blocks (board table, workspace regions, report cards) are styled, they shall use hairline borders and radius at most 2px, with no card-grid of equal metric tiles as the hero and no pill/chip styling as the primary chrome.
- R6. When the board, workspace, and full card are rendered after this change, every field already shown today (overview tallies, mosaic cues/gaps, gates, scenarios, suggestions, Street/evidence/chatter/price on the card) shall still appear; missing sources remain explicit gaps.
- R7. When model or vendor text is shown after restyle, the page shall still escape it as HTML text; chance, bias, and action shall remain the run’s code-computed values and shall not be recomputed in CSS or copy.
- R8. When the desk is served, it shall remain stdlib HTML/CSS/JS on loopback only, with no new dependency, icon font, CSS framework, or remote stylesheet; empty and no-report states shall still tell the user to run `trade-researcher` and refresh.
- R9. When a visual pass is claimed done, a short desk-design score note (mark and remaining tells, if any) shall live in the feature History; the ship bar is mark **4+** with fewer than two reject-list tells.

## Out of scope

- New scores, sources, LLM-authored copy, or recomputing chance/bias/action.
- React/SPA, chart libraries, live Massive from the dashboard, hosted deploy.
- Splitting `html_report.py` (backlog refactor); dark theme as a separate product goal (extend existing light/dark tokens only).
- Deleting or rewriting `desk.json` field shapes beyond what presentation needs.

## Experience

Open `trade-researcher --dashboard` after a fresh run. The run list is quiet chrome. The command board scans as a strict table: call first, then Massive checks as secondary marks. Click a ticker → workspace leads with judgment + kill line, then mosaic and paths, then suggestions. “Open full card” still reaches the deep read with the same visual system. Empty folder still says to run `trade-researcher` and refresh. Dense information stays; hierarchy makes it usable.

## Data and interfaces

No new env vars or secrets. Presentation-only changes to CSS (and minimal HTML structure for hierarchy) in `dashboard.py`, `desk_home.py`, and `html_report.py`. Shared tokens live in `desk_css.py`; `desk.json` payloads stay as today.

## Security

- Changed output: restyled HTML for board/workspace/card including escaped model/vendor strings. Threat: injection via CSS/HTML edits. Mitigation: keep existing `html.escape` paths; do not weaken escape tests (category 5).
- No new secrets or vendor I/O from the dashboard (categories 1–2, 9 unchanged).
- Layout must not imply the model chose chance/bias/action (category 8).

## Verification

- R1–R5 → `tests/test_desk_visual.py`
- R6 → existing desk-home / outlook page tests
- R7 → escape + decision-field tests
- R8 → dashboard empty/loopback tests; no new package dependency
- R9 → History mark below
- Manual: after a new `trade-researcher` run, confirm dense checks still visible and the call is the first read.

## Open questions

---

## How it works

`desk_css.py` defines `SHARED_ROOT`, `SHARED_DARK`, and `TYPE_BASE` (serif call / UI chrome / mono numbers, semantic `--up`/`--down`/`--good`/`--gap`, `--radius: 2px`). The dashboard shell and `html_report._CSS` both embed those tokens. Workspace judgment in `desk_home.render_detail` leads with ticker, setup, `call-metrics`, and `kill-line` before mosaic/scenarios/suggestions. Ticker symbols use ink, not brand red; brand red stays on the shell name.

## Tests

- R1 → `tests/test_desk_visual.py::test_shell_and_report_share_token_names`
- R2 → `tests/test_desk_visual.py::test_workspace_leads_with_call_then_kill`
- R3 → `tests/test_desk_visual.py::test_serif_and_mono_type_stacks`
- R4 → `tests/test_desk_visual.py::test_semantic_color_not_brand_red_tickers`
- R5 → `tests/test_desk_visual.py::test_hairline_low_radius_no_pill_hero`
- Readable type → `tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case`
- R6 → `tests/test_desk_home.py`, `tests/test_outlook.py` (existing field coverage)
- R7 → `tests/test_desk_home.py::test_workspace_escapes_scenario_and_suggestion_markup`, `test_interactive_fields_do_not_change_decision_fields`
- R8 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`, `test_home_url`
- R9 → History mark (desk-design **4**)

## History

- 2026-11-24 · `.cursor/plans/archive/hallmark-desk.md` · Hallmark app polish: focus-visible, overflow-x clip, tip shadow token, `Bias / Action` slash labels, call-metrics spans + comma meta (no middle-dot joins), meta description / text-wrap balance; existing report HTML re-stamped.
- 2026-11-21 · `.cursor/plans/archive/desk-visual.md` · desk-design mark **4** (Desk): shared tokens, call-then-kill hierarchy, semantic color, radius 2px; fewer than two reject-list tells. Confirm in browser after a fresh `trade-researcher` run.
- 2026-11-21 · [.cursor/plans/desk-readability.md](../../.cursor/plans/desk-readability.md) · desk-design mark **4**: sentence-case labels, 16px body, serif setup, mono only on figures, wrapping why on the signal board, session move in up/down ink, paper ground and hairline sections. Flat scenario bars stay muted. Tradability gates stack as rows. The board is still wide, so the tape columns scroll while rank and ticker stay put.
