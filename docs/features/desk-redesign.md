# Feature: Desk redesign

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_css.py`, `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/html_report.py`, `tests/test_desk_visual.py`

## Problem and goal

The localhost desk (command board, ticker workspace, and full card) still feels unclear: hierarchy is weak, labels and chart chrome are hard to scan, and important facts are not highlighted. You want a full visual and copy redesign of those surfaces so the call, evidence, and price story read in one second — without changing decision math, dropping fields, or adding UI dependencies. Done means Impeccable finish review plus desk-design mark **4 or higher**.

## Requirements

- R1. When the dashboard shell, command board, ticker workspace, and full card (`report.html` / `{TICKER}.html`) are rendered after this change, they shall share one named token system (ink, muted ink, line, up, down, pass/gap, type for words vs numbers) so they read as one desk, not two themes.
- R2. When a board row or ticker workspace is shown, the first viewport read shall be ticker, then bias/action (or setup), then usable chance / bias / action as distinct highlighted metrics, then the kill/invalidation line when present — before mosaic, scenarios, suggestions, or appendix chrome.
- R3. When section labels, legends, empty states, and chart captions are shown on the board, workspace, or card, they shall use plain sentence-case names for the thing (no welcome copy, no tracked micro-label wallpaper, no “overview” filler); empty and no-report states shall still tell the operator to run `trade-researcher` and refresh.
- R4. When a price chart is rendered with enough history, it shall show a clear closing-price path, readable axis labels, volume underneath, and event marks with an accessible name; when history is missing, it shall show an explicit gap message (not a blank box).
- R5. When up/down/pass/gap state is shown, color shall be semantic only; ticker symbols shall not use brand red; brand red appears at most once on the shell product name.
- R6. When data blocks are styled, they shall use hairline structure and radius at most 2px; no pill/chip hero chrome and no equal metric-tile hero.
- R7. When the redesigned surfaces render, every field already shown today on board, workspace, and card shall still appear (including mosaic cues/gaps, gates, scenarios, suggestions, Street/evidence/chatter/price, provenance); missing sources remain explicit gaps; chance, bias, and action remain the run’s code-computed values.
- R8. When model or vendor text is shown after redesign, the page shall still escape it as HTML text; the desk shall remain stdlib HTML/CSS/JS on loopback only, with no new dependency, icon font, CSS framework, or remote stylesheet.
- R9. When a redesign is claimed done, a desk-design score note (mark and remaining tells, if any) shall live in this feature’s History at mark **4+** with fewer than two reject-list tells, and Impeccable finish review shall have recorded a ship disposition for the desk surfaces in scope.

## Out of scope

- Recomputing chance, bias, or action; new scores, sources, or LLM-authored marketing copy.
- Track record tab restyle (shell tabs stay; Track page visual pass is a later feature).
- React/SPA, chart libraries, live Massive from the dashboard, public host, login.
- Splitting `html_report.py` (backlog refactor).
- Cloudflare Worker board.

## Experience

Open `trade-researcher --dashboard` after a run. The run list is quiet. The board highlights the call first. Click a ticker: workspace leads with judgment and kill line, then evidence paths. Open the full card: wording is plain, the price chart and volume read clearly, event marks are understandable on hover. Empty folder still says to run `trade-researcher` and refresh. Light/dark tokens extend; no third theme.

## Data and interfaces

No new env vars or secrets. Presentation and copy changes in `dashboard.py`, `desk_home.py`, `html_report.py`, and shared tokens (`desk_css.py`). `desk.json` field shapes unchanged. Impeccable: `PRODUCT.md`, surface brief, `DESIGN.md` / `.impeccable/design.json`.

## Security

- Changed output: restyled HTML for board/workspace/card including escaped model/vendor strings and chart tooltips. Threat: XSS via markup in labels or tip text. Mitigation: keep `html.escape` paths; do not weaken escape tests (`docs/security.md` category 5).
- No new secrets or vendor I/O from the dashboard (categories 1–2, 9 unchanged).
- Layout must not imply the model chose chance/bias/action (category 8).

## Verification

- R1–R6 → `tests/test_desk_visual.py`
- R4 → chart tests in `tests/test_desk_visual.py`
- R7 → `tests/test_desk_home.py`, `tests/test_outlook.py`
- R8 → escape + dashboard empty/loopback; tip escape test
- R9 → History mark + Impeccable finish ship
- Manual: `trade-researcher --dashboard`

## Open questions

---

## How it works

Shared tokens and call-highlight styles live in `desk_css.py` (`TYPE_BASE`), embedded by the shell and `html_report._CSS`. Workspace call stack in `desk_home.render_detail` leads with an `h2.ticker-call`, setup, `.call-metrics.call-highlight`, then **Invalidated if** kill. `html_report.price_chart` emits `.price-chart` / `.volume-chart` / `.story-mark`, sentence-case legend, and `.chart-gap` when history is thin; tip event text stays HTML-escaped via `escape(json.dumps(...))`.

## Tests

- R1 → `tests/test_desk_visual.py::test_shell_and_report_share_token_names`
- R2 → `tests/test_desk_visual.py::test_workspace_leads_with_call_then_kill`, `test_call_metrics_are_highlighted`
- R3 → `tests/test_desk_visual.py::test_type_is_readable_and_labels_are_sentence_case`, `test_chart_labels_are_plain_sentence_case`
- R4 → `tests/test_desk_visual.py::test_price_chart_has_path_axes_volume_and_gap`
- R5 → `tests/test_desk_visual.py::test_semantic_color_not_brand_red_tickers`
- R6 → `tests/test_desk_visual.py::test_hairline_low_radius_no_pill_hero`
- R7 → `tests/test_desk_home.py`, `tests/test_outlook.py` (existing field coverage)
- R8 → `tests/test_desk_visual.py::test_price_chart_tip_events_are_escaped`, `tests/test_dashboard.py`, escape tests in desk-home/outlook
- R9 → History mark below; Impeccable finish disposition ship

## History

- 2026-11-28 · Critique follow-up (call sheet): board columns distilled (no Bias/Action; mosaic off board); ticker click opens lean workspace first; chance labels `usable N%` / `raw N%` on board, workspace, and card; keyboard desk-pick + visible Ask label. Plan: `.cursor/plans/archive/desk-call-sheet.md`.
- 2026-11-27 · desk-design mark **4** (Desk): call-first ticker heading, highlighted mono chance/bias/action, Invalidated-if kill, plain chart caption (Closing price / Story day / Volume), shared tokens; Impeccable finish disposition **ship**. Remaining tell (under two): board mosaic still dense under the ticker on narrow widths. Plan: `.cursor/plans/archive/desk-redesign.md`.
