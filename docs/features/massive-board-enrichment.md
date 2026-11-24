# Feature: Massive board enrichment

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/watchlist.py`, `trade_researcher/desk/report.py`, `trade_researcher/cli.py`, `trade_researcher/dataflows/sources/massive.py`, `trade_researcher/dataflows/sources/flow.py`

## Problem and goal

The signal board already shows Massive tone, shorts, and peers, but the desk still underuses Massive for a personal daily workspace: no relative volume or multi-day move on the row, no earnings date cue, no “why this name” from Massive watch triggers, and no fixed watchlist so your names always show up. This feature enriches each run’s `desk.json` board and detail with more Massive-shaped cues and personalization (watchlist + trigger badge), still frozen at run time. Chance, bias, and action stay code-computed; the dashboard still does not call Massive live.

## Requirements

- R1. When a board row is built for a ticker that has Massive (or equivalent session) volume data on the dossier, the row shall show relative volume vs the prior session as a compact cue. When that data is missing, the cell shall be an explicit gap mark, not invent a ratio.
- R2. When a board row is built and Massive (or dossier) return data is available, the row shall show a 5D and a 20D return cue (absolute or vs peers, same rule for every ticker in the run). When either horizon is missing, that horizon shall be a gap mark, not invent a number.
- R3. When Massive returns a next earnings date for the ticker (or the run already has one on the dossier from the Massive path this feature adds), the board row shall show that date as a compact calendar cue. When none is available, the cell shall be a gap mark, not invent a date.
- R4. When the ticker entered the run from a Massive watch trigger (mover, news/wire, or other Massive trigger source already recorded on the run), the board row shall show a compact trigger badge naming that source. When the ticker was not Massive-triggered (e.g. named CLI tickers only), the badge cell shall be an em dash, not invent a reason.
- R5. When a local watchlist file exists at the configured path (default `~/.trade-researcher/watchlist.txt`, override via env), every valid ticker on that list shall be included in the analysis batch for that run (alongside scan picks), and board rows for watchlist names shall be marked as watchlist. When the file is missing or empty, the run shall behave as today (no invented names). Invalid ticker lines shall be skipped and recorded as gaps or logs, not crash the run.
- R6. When the detail pane is open for a ticker, it shall show a richer Massive strip than the board alone: at least session range (or high/low when present), a peer relative-strength strip when peers exist, deal/wire headlines already on the rail, and a “news since last run” count (articles newer than the previous saved run’s timestamp for that ticker, or zero with an explicit empty state). Missing pieces shall be gap marks, not invented.
- R7. When the dashboard serves the desk, it shall still read only the selected saved run. It shall not call Massive, LLMs, or other vendors from the dashboard process. New cues shall be written into `desk.json` at report-write time.
- R8. When model or vendor text (trigger labels, deal titles, watchlist-derived labels) is shown on the board or detail pane, the page shall escape it as HTML text.
- R9. Chance, bias, and action on the board and detail shall remain the values already computed for the run; enrichment shall not recompute or override them from Massive display fields.
- R10. The desk shall remain on loopback only (`127.0.0.1` by default); home URL stays under `/trade-researcher`.

## Out of scope

- Mid-day “refresh tape” or any live Massive fetch from the dashboard (later feature).
- Options / IV snapshot board columns.
- Live WebSockets, streaming quotes, recomputing chance/bias/action in the browser.
- Hosted access, accounts, login, or binding beyond loopback.
- Splitting `html_report.py` (backlog refactor) and allowlisting `javascript:` links (backlog).

## Experience

Open `trade-researcher --dashboard` after a run. Board rows still show decision and chance, plus existing tone/shorts/peers, and now relative volume, 5D/20D, next earnings, and a Massive trigger badge when the name came from movers/news. Watchlist names appear even when the scan did not pick them, marked as yours. Click a row: detail adds session range, peer strip, deals, and how many Massive stories are new since the last run. Empty Massive fields show gap marks. Refresh after a new CLI or scheduled scan to see updates.

## Data and interfaces

- Extend `desk.json` board/detail payloads with the new cue fields (rel volume, 5D/20D, earnings date, trigger badge, watchlist mark, detail strip fields, news-since-last-run count).
- New optional file: watchlist at `~/.trade-researcher/watchlist.txt` (one ticker per line); env `CATALYST_WATCHLIST_FILE`.
- Massive `calendar` (Benzinga earnings) when keyed; `volume_vs_prior` / high/low on the price block; absolute 5D/20D from price.
- No new secrets. Existing `MASSIVE_API_KEY` / `POLYGON_API_KEY` and rate limit env stay as they are.
- Dashboard serve path unchanged: file read only.

## Security

- New input: watchlist file on disk (ticker strings). Threat: path traversal or unsafe ticker components in paths/HTML. Mitigation: tickers through `safe_ticker_component` before use; escape labels in HTML (categories 2, 5).
- New/changed output: enriched `desk.json` and board/detail HTML with Massive vendor text. Threat: injection. Mitigation: escape untrusted strings (category 5).
- Dashboard still loopback-only, no live vendor I/O (categories 3, 9). Keys stay in the environment (categories 1–2).
- Display enrichment must not let Massive fields set chance, bias, or action (category 8).

## Verification

- R1–R4 → board payload/HTML tests: present cues, gap marks when missing, trigger badge vs em dash.
- R5 → watchlist include + mark tests; missing/empty file; invalid line skipped.
- R6 → detail strip tests including news-since-last-run empty and non-empty.
- R7 → dashboard serve does not call Massive (extend existing spy test).
- R8 → markup in trigger/deal text escaped.
- R9 → decision fields unchanged when enrichment fields are added in fixtures.
- R10 → host/URL assertions unchanged.
- Manual: set a watchlist, run `trade-researcher` (or a scan that hits Massive movers), open `--dashboard`, confirm new columns and detail strip, confirm refresh only after a new run.

## Open questions

---

## How it works

`flow.price_action` records `volume_vs_prior`, high, and low. When Massive is keyed, `collect` also fetches `massive.calendar` into `massive_calendar`. At report write, `desk_home.build` writes enrichment fields into `desk.json` (board cues, trigger badge from `verification.sources` starting with `Massive`, watchlist mark, detail `massive_strip` including news-since-last-run vs the prior run’s `desk.json`). CLI `run` / `scan` merge `watchlist.load` into the batch. The dashboard still only reads saved files.

## Tests

- R1 → `tests/test_desk_home.py::test_board_rel_volume_cue_or_gap`
- R2 → `tests/test_desk_home.py::test_board_return_cues_or_gap`
- R3 → `tests/test_desk_home.py::test_board_earnings_cue_or_gap`
- R4 → `tests/test_desk_home.py::test_board_massive_trigger_badge_or_em_dash`
- R5 → `tests/test_watchlist.py::test_watchlist_merged_and_marked`, `test_watchlist_missing_or_empty_returns_nothing`, `test_watchlist_skips_invalid_lines`
- R6 → `tests/test_desk_home.py::test_detail_massive_strip_and_news_since_last_run`
- R7 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R8 → `tests/test_desk_home.py::test_enrichment_fields_escape_markup`
- R9 → `tests/test_desk_home.py::test_enrichment_does_not_change_decision_fields`
- R10 → `tests/test_dashboard.py::test_home_url`

## History

- 2026-11-21 · `.cursor/plans/archive/massive-board-enrichment.md` · https://github.com/hadhwaryu/catalyst-desk/pull/11
