# Plan: Massive board enrichment

## Goal

Implement [docs/features/massive-board-enrichment.md](../../docs/features/massive-board-enrichment.md): enrich the saved-run signal board and detail pane with more Massive-shaped cues plus a personal watchlist and Massive trigger badges, still offline at serve time.

## Done when

- R1 → `tests/test_desk_home.py::test_board_rel_volume_cue_or_gap`
- R2 → `tests/test_desk_home.py::test_board_return_cues_or_gap`
- R3 → `tests/test_desk_home.py::test_board_earnings_cue_or_gap`
- R4 → `tests/test_desk_home.py::test_board_massive_trigger_badge_or_em_dash`
- R5 → `tests/test_watchlist.py::test_watchlist_merged_and_marked` (+ missing/empty/invalid cases)
- R6 → `tests/test_desk_home.py::test_detail_massive_strip_and_news_since_last_run`
- R7 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive` (still passes with enriched desk.json)
- R8 → `tests/test_desk_home.py::test_enrichment_fields_escape_markup`
- R9 → `tests/test_desk_home.py::test_enrichment_does_not_change_decision_fields`
- R10 → existing `tests/test_dashboard.py::test_home_url`

## Design

Spans collect → `desk.json` → board/detail HTML; new watchlist input.

1. **Board cues from dossier only (prefer existing blocks)** — R1/R2 from `price` (add `volume_vs_prior` in `flow.price_action`; use `ret_5d_pct` / `ret_20d_pct`). R3 from a new Massive calendar fetch when keyed; gap if Massive unavailable (do not invent from Yahoo on that cell). Fewer new rate-limit hits for volume/returns; earnings stays honest to Massive.
2. **Re-fetch Massive snapshot per ticker at collect for volume/returns/earnings** — More “pure Massive,” burns the free-plan limiter, duplicates OHLCV already on the dossier.

**Recommend 1.** Absolute 5D/20D (same rule for every ticker). Trigger badge from `verification.sources` starting with `Massive`. Watchlist via `CATALYST_WATCHLIST_FILE` (default `~/.catalyst-desk/watchlist.txt`), merged in CLI before `run_batch`.

```mermaid
flowchart LR
  WL[watchlist.txt] --> CLI[cli run/scan]
  CLI --> Batch[run_batch]
  Batch --> Collect[collect + Massive calendar]
  Collect --> Desk[desk_home desk.json]
  Prev[prior desk.json] --> Desk
  Desk --> Dash[dashboard file serve]
```

## Security

Covered by the spec. Plan adds: env `CATALYST_WATCHLIST_FILE` (path only, not a secret) in `.env.example` and `docs/operations.md`; tickers through `safe_ticker_component` before path use; escape new HTML fields (categories 2, 5, 8, 9).

## Tasks

- [x] 1. Write failing tests for board cues R1–R4 and R8–R9 (payload + escape + decision unchanged)
  - Check: `pytest tests/test_desk_home.py -k "rel_volume or return_cues or earnings_cue or trigger_badge or enrichment" -q` fails for missing attributes/assertions
- [x] 2. Implement board cue builders in `desk_home` (+ `volume_vs_prior` on price; Massive calendar helper stubbed/used) and wire into `_ticker_payload` / `render_board`
  - Check: those tests pass; ⚠ `html_report` untouched except shared lean helpers if already imported
- [x] 3. Write failing tests for watchlist R5 (merge, mark, missing/empty, invalid skip)
  - Check: `pytest tests/test_watchlist.py -q` fails appropriately
- [x] 4. Implement watchlist load + CLI merge into analyze/scan batches + board `watchlist` mark
  - Check: `pytest tests/test_watchlist.py -q` passes
- [x] 5. Write failing tests for detail strip R6 (range, peers, deals, news-since-last-run empty/non-empty)
  - Check: `pytest tests/test_desk_home.py -k detail_massive_strip -q` fails first
- [x] 6. Implement detail strip fields at write time (incl. prior-run news compare) + `render_detail`
  - Check: detail tests pass
- [x] 7. Confirm dashboard serve still never calls Massive; board/detail HTML shows new columns; R10 host URL unchanged ⚠ `dashboard.py`
  - Check: `pytest tests/test_dashboard.py -q` and `pytest tests/test_desk_home.py -q`
- [x] 8. Add `CATALYST_WATCHLIST_FILE` to `default_config` / `.env.example`; note in operations (ship fills feature How it works)
  - Check: `pytest tests/test_watchlist.py tests/test_desk_home.py tests/test_dashboard.py -q`

## Docs to update

`docs/features/massive-board-enrichment.md`, `docs/architecture.md` (decision: enrichment at write time), `docs/operations.md`, `.env.example`. Security.md only if the watchlist path needs an assets row (path, not secret).

## Notes

Base branch is `feat/desk-home` (PR #10 open); this feature depends on desk-home board/`desk.json`.
