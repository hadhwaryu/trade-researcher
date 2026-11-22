# Auto-scan top-N

Spec: [docs/features/auto-scan-top-n.md](../../docs/features/auto-scan-top-n.md) (approved).

## Goal

Make the no-ticker / weekday-slot path a clear day-one auto-scan: multi-source triage unchanged, deep-run cap default **5**, exposed as `--top N` (R1–R6).

## Done when

- R1 → `tests/test_auto_scan_top_n.py::test_no_ticker_scan_defaults_to_top_5`
- R2 → `tests/test_auto_scan_top_n.py::test_top_flag_caps_deep_runs`
- R3 → `tests/test_auto_scan_top_n.py::test_due_slot_runs_scan_with_same_top_cap`
- R4 → `tests/test_auto_scan_top_n.py::test_fewer_qualifiers_than_top_does_not_pad`
- R5 → `tests/test_auto_scan_top_n.py::test_zero_qualifiers_says_so_and_runs_no_tickers`
- R6 → `tests/test_safe_ticker_component.py` (existing) still passes; no new path that bypasses `safe_ticker_component`

## Design

Two options for the CLI surface (existing flag is `--deep`, default 15):

| | A. Rename to `--top`, drop `--deep` | B. One option, two names: `--top` / `--deep`, default 5 |
|---|---|---|
| Pros | Matches the spec wording only | Keeps old scripts; one integer; Typer `Option(5, "--top", "--deep")` |
| Cons | Breaks anyone using `--deep` | Help text must lead with `--top` |
| Security | Same | Same (min=1) |

**Recommend B.** Internally keep passing one `deep`/`top` int into `Watch.scan` / `scan()` / `_run_slot`. Update user-facing strings that say `--deep` to prefer `--top` where triage explains skips.

```mermaid
flowchart LR
  CLI["catalyst / --slot"] --> Cap["top-N default 5"]
  Cap --> Detect["watch detect + verify"]
  Detect --> Triage["triage up to N deep"]
  Triage --> Batch["run_batch qualifiers only"]
  Batch --> Out["reports + desk.json"]
```

## Security

None beyond the spec: `--top N` with `min=1` (category 3). No new secrets or external writes. R6 stays on existing `safe_ticker_component` tests.

## Tasks

- [x] 1. Write failing tests for R1, R2, R4, R5 in `tests/test_auto_scan_top_n.py` (mock detect/triage/`run_batch`; assert default cap 5, `--top 3`, 2-of-5 no padding, 0 qualifiers → no invented tickers + clear message).
  - **Done when:** `pytest tests/test_auto_scan_top_n.py -q` fails for the right assertions (import/CLI wiring or wrong default), not collection errors.
- [x] 2. Write failing test for R3: due `--slot` invokes one scan with the same top-N cap, not watch mode (`tests/test_auto_scan_top_n.py::test_due_slot_runs_scan_with_same_top_cap`).
  - **Done when:** that test fails until `_run_slot` / CLI pass the cap through.
- [x] 3. [parallel] Confirm R6: run `pytest tests/test_safe_ticker_component.py -q` (must pass); grep that scan/report path building still uses `safe_ticker_component` — if a gap appears, extend the security test in the same file.
  - **Done when:** safe-ticker suite green; note in Notes if an extension was required.
- [x] 4. Implement CLI: default deep-run cap **5**; expose `--top` (keep `--deep` as alias); wire `scan` and `_run_slot` with that int; update triage/skip copy that mentions `--deep` to mention `--top` where user-facing.
  - **Done when:** `pytest tests/test_auto_scan_top_n.py -q` passes for R1–R5.
- [x] 5. Re-run R3 + schedule smoke: `pytest tests/test_auto_scan_top_n.py tests/test_schedule.py -q` and `ruff check catalyst_desk/cli.py catalyst_desk/watch/loop.py tests/test_auto_scan_top_n.py`.
  - **Done when:** all those pass; ruff clean on touched files.

## Docs to update

On `/ship`: mark `docs/features/auto-scan-top-n.md` built (How it works / Tests / History); touch `docs/features/scan-and-watch.md` and `docs/operations.md` for default 5 / `--top`; one line in `docs/architecture.md` Decisions if the default cap change is worth recording; `docs/security.md` only if a new input row is missing for `--top`.

## Notes

Worktree: `/Users/hadhwaryu/Desktop/Heman_Projects/Trading/catalyst-desk-local-desk` (primary checkout left on dirty `feat/local-desk-first`).
R6: no extension needed — `desk/report.py` and `desk/watchlist.py` already use `safe_ticker_component`; suite green.
