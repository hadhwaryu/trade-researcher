# Feature: Auto-scan top-N

- Status: built
- Risk: medium
- Key files: `trade_researcher/cli.py`, `trade_researcher/watch/loop.py`, `trade_researcher/desk/html_report.py`, `tests/test_auto_scan_top_n.py`

## Problem and goal

You should not have to type tickers to get today's desk. A no-ticker run (and each weekday slot) already scans multi-source "what's in play," but the deep-run cap defaults to 15 and the day-one contract is unclear. This feature makes auto-scan the obvious path: triage stays multi-source, day-one deep runs cap at 5 (overridable), scheduled slots reuse that same path, and empty/short results never invent names.

## Requirements

- R1. When `trade-researcher` is run with no tickers, the app shall detect and triage finds from the existing multi-source scan (not Massive-only), then start full desk runs on at most the configured top-N names (day-one default **N = 5**).
- R2. When the operator passes `--top N` (N ≥ 1), the app shall use N as that deep-run cap for the no-ticker scan path (including when a due `--slot` starts a scan).
- R3. When `trade-researcher --slot` runs a due weekday slot, it shall start one scan (not watch mode) using the same top-N deep-run cap as R1/R2.
- R4. When fewer than N names qualify after triage, the app shall deep-run only those qualifiers and shall not invent tickers to pad to N.
- R5. When no name qualifies for a deep run, the app shall say so clearly and shall not invent a board or reports of fake tickers.
- R6. When a deep-run ticker string is used in a path or report name, the app shall pass it through `safe_ticker_component` (existing rule); invalid names shall not escape the results directory.

## Out of scope

- New detectors, Massive-only ranking, or changing how triage labels EARLY / CONFIRMED / etc. (that remains `docs/features/scan-and-watch.md`).
- Changing the three Denver weekday slot times, catch-up after missed slots, or weekend scans (`docs/features/scheduled-scans.md`).
- Changing chance, bias, or action math (`docs/features/decision.md`).
- Changing continuous `--watch` interval or its hourly max-runs behavior beyond sharing the same deep-cap flag if already wired.

## Experience

Day one: run `trade-researcher` or leave the weekday schedule / `--slot` path alone. No ticker args. You get up to five full reports from the best triaged finds, then the existing board/dashboard for that run. `trade-researcher --top 3` (or another N) tightens or widens the cap. If nothing qualifies: a clear "nothing worth a deep run" style message, empty or unchanged board—no fake names. Manual `trade-researcher NVDA` still analyzes named tickers and is unchanged by this feature's default N.

## Data and interfaces

- CLI: no-ticker path and `--slot` honor `--top N` (alias `--deep`); day-one default N = 5 for that deep-run cap.
- No new secrets or env vars required for day one.
- Reports and `desk.json` stay under the existing results directory (`~/.trade-researcher/` / `CATALYST_RESULTS_DIR`).

## Security

- New/changed input: `--top N` (integer ≥ 1). Threat: absurd N burns API quota or hangs the machine. Mitigation: minimum 1; existing per-ticker failure isolation and timeouts still apply. Category 3 (input validation).
- Untrusted vendor text and tickers from detectors: unchanged trust boundary; tickers in paths still go through `safe_ticker_component` (R6). Categories 3 and 5.
- No new secrets. No new external write beyond existing report/board artifacts.

## Verification

- R1 → test that a no-ticker scan deep-runs at most 5 names by default (mocked detect/triage).
- R2 → test that `--top N` (e.g. 3) caps deep runs at N.
- R3 → test that a due `--slot` invokes one scan with the same top-N cap, not watch mode.
- R4 → test that 2 qualifiers with N=5 deep-runs exactly those 2.
- R5 → test that 0 qualifiers produces the empty/no-deep message and starts no invented tickers.
- R6 → security/path test: unsafe ticker component still rejected (existing or extended).
- Manual: `trade-researcher --top 5` (or bare `trade-researcher` after default change) with mocked or live keys → ≤5 reports + board; `trade-researcher --slot` near a slot behaves the same.

## Open questions

---

## How it works

`trade-researcher` with no tickers (and a due `trade-researcher --slot`) still runs the existing multi-source `Watch.scan` → triage → `run_batch` path. The deep-run cap defaults to **5** and is set with `--top N` (`--deep` remains an alias). Triage skip copy and scan help text refer to `--top`. Fewer or zero qualifiers do not invent tickers; report filenames still go through `safe_ticker_component`.

## Tests

- R1 → `tests/test_auto_scan_top_n.py::test_no_ticker_scan_defaults_to_top_5`
- R2 → `tests/test_auto_scan_top_n.py::test_top_flag_caps_deep_runs`
- R3 → `tests/test_auto_scan_top_n.py::test_due_slot_runs_scan_with_same_top_cap`
- R4 → `tests/test_auto_scan_top_n.py::test_fewer_qualifiers_than_top_does_not_pad`
- R5 → `tests/test_auto_scan_top_n.py::test_zero_qualifiers_says_so_and_runs_no_tickers`
- R6 → `tests/test_safe_ticker_component.py` (existing)

## History

- 2026-11-21 · `.cursor/plans/archive/auto-scan-top-n.md` · default deep cap 5; `--top` / `--deep` alias
