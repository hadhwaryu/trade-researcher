# Feature: Desk researcher UX

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/dashboard.py`, `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/track.py`, `trade_researcher/desk/html_report.py`

## Problem and goal

The localhost desk still feels scattered: the command board distorts or under-informs, the ticker workspace does not read as a short research brief, past calls sit behind `--review` / a blurb instead of a first-class place, and the full card is hard to scan as points. Day one makes the desk feel like a researcher notebook — top tabs for **Runs** vs **Track record**, a readable board with bias/action/gaps, a bullet workspace, a follow mark on calls you act on, and a clearer point-form full card — without changing chance, bias, or action math and without live vendor calls from the dashboard.

## Requirements

- R1. When the dashboard has at least one report, the shell shall show top-level tabs **Runs** and **Track record**; the default tab shall be **Runs**.
- R2. When the **Runs** tab is selected, the desk shall keep today’s flow: dated run list, command board for the selected run (or empty-folder copy), and ticker workspace on row click with a control to open the full card.
- R3. When the command board is rendered at a typical laptop width (~1280px content), primary decision columns shall be readable without horizontal scrolling and without clipping adjacent cells; long why/headline text shall wrap or clamp.
- R4. When a board row is rendered, it shall show at least: rank, ticker, price, today’s move, decision (`display_setup`), usable chance, **bias**, **action**, a **gap count** (or explicit zero/none mark), and a one-line why. Missing price or move shall be an em dash, not zero. Massive mosaic cues may remain secondary under the ticker (or equivalent non-clipping layout).
- R5. When the ticker workspace is open, it shall present these sections in order as short bullet lists (not a long prose dump): **Call** (decision, usable chance, bias, action), **Why** (headline / gates summary), **Watch / kill** (invalidation when present), **Gaps**, **Massive cues**, **Scenarios**. Missing scenario data shall keep today’s explicit empty state. Suggestions shall still come only from existing run fields.
- R6. When the **Track record** tab is selected, the desk shall show a scorecard built from existing local call data (`track/calls.jsonl` and the same scoring notions as `--review`): ticker, suggested lean/decision, horizons scored when prices exist, and hit/miss (or unscored) — without inventing outcomes.
- R7. When the Track record tab has no saved calls, it shall say so clearly and shall not invent rows.
- R8. When the operator marks a call as **followed** on the Track record tab (or equivalent control on a scored row), the desk shall persist that mark locally under the results root and show followed calls in a distinct section or filter on that tab. Clearing the mark shall remove it from the followed set.
- R9. When the full ticker card is rendered (`report.html` / `{TICKER}.html`), presentation shall reorganize content into clearer point-form hierarchy aligned with the workspace sections (call → why → watch/kill → evidence/gaps → chatter/Massive → price/scenarios as already present), without dropping fields already shown today and without recomputing chance, bias, or action.
- R10. When model or vendor text (headlines, gaps, scenarios, suggestions, track labels) is shown after this change, the page shall escape it as HTML text.
- R11. When the dashboard serves the desk, it shall remain loopback-only stdlib HTML/CSS/JS under `/dashboard` (legacy `/trade-researcher` still opens the desk), read only saved runs and track files under the reports root, and shall not call Massive, LLMs, or other vendors. Chance, bias, and action remain the run’s code-computed values.
- R12. When a followed mark is written, the write shall stay under the results/track path, reject path-escaping identifiers, and shall not store secrets.

## Out of scope

- React/SPA, WebSockets, live Massive or mid-day tape refresh, remote Worker board UI, accounts/login, or binding on `0.0.0.0`.
- Recomputing or changing chance, bias, action, gates, or decision formulas.
- Automatic brokerage “followed = filled order”; followed is an explicit local mark only.
- Splitting `html_report.py` as a refactor (backlog); this feature may touch presentation in place only.

## Experience

Open `trade-researcher --dashboard`. Top tabs: **Runs** | **Track record**. On **Runs**, the board fits the width with bias, action, and gaps visible; click a row → bullet workspace in the section order above → open full card when needed; the full card reads as the same story in clearer points. On **Track record**, see past suggestions and outcomes; mark the ones you followed; filter or section those. Empty runs folder and empty track file each say what to do next. Refresh after a new CLI run; nothing live-fetches.

## Data and interfaces

- Shell navigation in `desk/dashboard.py` (and CSS); board/workspace HTML in `desk/desk_home.py`; full-card presentation in `desk/html_report.py` as needed.
- Track tab reads `track/calls.jsonl` (and existing review/scoring helpers in `desk/track.py`); may add a small local followed store (e.g. flag on call rows or a sibling file under `track/`) — no new env vars or secrets.
- No live vendor I/O from the dashboard. `desk.json` may gain only fields derived at report-write time if the board/workspace needs them for R4–R5; older runs without new fields degrade gracefully (em dash / empty / omit chip).

## Security

- New/changed HTML output (tabs, board cells, bullet workspace, track scorecard, full-card reflow): injection → escape untrusted strings (`docs/security.md` category 5).
- New local write: followed mark → path confined under results/track; validate identifiers; no secrets in the file (categories 3, 1).
- Dashboard remains loopback file-serve only (categories 4, 9). Numbers stay code-computed (category 8).

## Verification

- R1–R2 → dashboard shell tests: tabs present; default Runs; run board still loads.
- R3–R4 → board tests: columns include bias/action/gap; layout assertions or CSS contract that primary columns are not `overflow:hidden`-clipped off; em dashes for missing price/move.
- R5 → workspace tests: section headings/order and bullet structure; empty scenarios; suggestions from existing fields only.
- R6–R8 → track-tab tests: scorecard from fixture calls; empty track copy; followed mark persist + clear + filter/section.
- R9 → outlook/full-card tests: section hierarchy present; existing fields still on the card; chance/bias/action unchanged in fixtures.
- R10 → escape tests for board/workspace/track/card text with markup.
- R11–R12 → serving desk does not call Massive; followed write path confinement / unsafe id rejected.
- Manual: `trade-researcher --dashboard` — scan board, open workspace, open full card, switch to Track record, mark followed, refresh.

## Open questions

---

## How it works

The shell in `dashboard.py` renders top tabs (`?tab=runs` / `?tab=track`). **Runs** keeps the command board and ticker workspace from `desk.json`. The board promotes bias, action, and gap count into primary columns; mosaic chips stay under the ticker. The workspace is reflowed into bullet sections (Call → Why → Watch/kill → Gaps → Massive cues → Scenarios). **Track record** loads `track/calls.jsonl` into a scorecard; the desk does not fetch prices (R11), so outcomes show **Waiting** unless a prices callback is supplied (tests / CLI `--review`). Follow/unfollow query params write `track/followed.json` with keys `YYYY-MM-DD|TICKER`. Full cards in `html_report.py` use the same researcher section order (`data-sec`) without changing chance, bias, or action.

## Tests

- R1 → `tests/test_dashboard.py::test_shell_has_runs_and_track_tabs`
- R2 → `tests/test_dashboard.py::test_runs_tab_keeps_board_and_workspace_flow`
- R3 → `tests/test_desk_home.py::test_board_primary_columns_do_not_force_sideways_clip`
- R4 → `tests/test_desk_home.py::test_board_row_shows_bias_action_and_gap_count`
- R5 → `tests/test_desk_home.py::test_workspace_uses_bullet_researcher_sections`
- R6 → `tests/test_dashboard.py::test_track_tab_shows_scorecard_from_calls`
- R7 → `tests/test_dashboard.py::test_track_tab_empty_says_so`
- R8 → `tests/test_dashboard.py::test_followed_mark_persists_and_filters`
- R9 → `tests/test_report_story_visual.py::test_full_card_point_form_section_hierarchy`
- R10 → `tests/test_desk_home.py::test_board_and_detail_escape_markup`, `test_workspace_uses_bullet_researcher_sections`, board bias escape in `test_board_row_shows_bias_action_and_gap_count`
- R11 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R12 → `tests/security/test_boundaries.py::test_followed_write_stays_under_track`

## History

- 2026-11-24 · Desk home URL is `/dashboard` (legacy `/trade-researcher` kept). Full detail tab / `/detail` shows the full date → run folder → file tree with on-disk paths.
- 2026-11-24 · `.cursor/plans/archive/desk-researcher-ux.md` · desk-researcher-ux
