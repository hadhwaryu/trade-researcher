# Plan: temporal-desk-orchestration

## Goal

Implement approved Phase 1 Temporal control plane for desk runs, weekday slots, and watch handoff per `docs/features/temporal-desk-orchestration.md`, keeping replaced try/catch blocks as `HUMAN TEMPORAL:` commented comparisons, and documenting local Temporal + Full detail + dashboard LaunchAgent.

## Done when

- R1 → `tests/temporal/test_desk_run_workflow.py` (activity order; compact workflow args)
- R2 → same module / retry-policy test (transient failure retries)
- R3 → `tests/temporal/test_watch_handoff.py` (client start, not `submit(_desk_run)` on Temporal path)
- R4 → `tests/temporal/test_slot_schedule.py` (Denver slots + grace → missed)
- R5 → `tests/temporal/test_human_temporal_comments.py` (replaced sites keep `HUMAN TEMPORAL:` + commented prior body)
- R6 → ops/docs assert or `tests/temporal/test_ops_docs.py` (`start-dev`, worker, client; plugin not runtime)
- R7 → dashboard/list_runs persistence test (reports remain after serve restart simulation)
- R8 → existing/extended dashboard URL tests for `/detail` and `?tab=detail` + ops doc names them
- R9 → LaunchAgent/plist or install-docs contract for `--dashboard` on login
- R10 → existing decision/graph tests stay green; workflow modules do not call `decision` in workflow sandbox
- R11 → `temporalio` present after this plan; Temporal boundaries mocked; suite still refuses network

## Design

**Options**

1. **In-process Temporal + thin wrappers** — New `trade_researcher/temporal/` with workflows/activities/worker/client; activities call existing `collect` / LangGraph / `write_reports`. Pros: minimal product rewrite, clear interview before/after via `HUMAN TEMPORAL:`. Cons: new runtime processes to run locally.
2. **Replace collect/graph internals with many fine-grained activities** — Pros: max retry granularity. Cons: history/payload risk, fights LangGraph, out of scope.

**Recommendation:** Option 1.

```mermaid
flowchart LR
  CLI[CLI or Schedule] --> Client[Temporal client]
  Client --> Server[temporal server start-dev]
  Server --> Worker[Python worker]
  Worker --> A1[Activity collect]
  Worker --> A2[Activity run_langgraph]
  Worker --> A3[Activity write_reports]
  A3 --> Disk["~/.trade-researcher/reports"]
  Disk --> Dash[dashboard /detail]
```

Task queue: `trade-researcher`. Workflow IDs: `desk-run:{ticker}:{as_of}` and `slot:{date}:{HH:MM}`.

### `HUMAN TEMPORAL:` comparison layout (R5 — every replaced site)

At each call site Temporal replaces, keep the **old code on top as comments**, then the live Temporal path below. Do not delete the old body.

```python
# HUMAN TEMPORAL: replaced by DeskRunWorkflow activity retries — kept for comparison
# try:
#     ... old collect / graph / write or vendor sleep-retry ...
# except Exception as exc:
#     logger.exception(...)
#     ...

# Live path (Temporal client start or activity RetryPolicy)
start_desk_run_workflow(ticker, as_of)
```

Same marker and layout for tasks 3, 5, and 6 (`runner.analyze`, watch `_desk_run`, `schedule.run_due`, and one vendor 429 helper). Marker spelling locked at plan approval (see Notes if still open).

## Security

- Workflow args: ticker / as-of / path ids only — no API keys, dossiers, or LLM prose in history (spec; categories 1–2, 3).
- Worker reads existing env secrets; do not log them.
- Dashboard LaunchAgent must not embed secret values in the plist (same pattern as scan LaunchAgent).
- New dep `temporalio` — already confirmed at specs approved; no new secret names for local `start-dev`.
- ⚠ High-risk adjacency: activities may call into `desk/decision.py` and report writers — decision math stays inside activities, not workflow code (R10).

## Tasks

- [x] 1. ⚠ Add `temporalio` dependency (pyproject / extras as required) and a minimal worker/client stub module that imports cleanly with mocks in tests  
  - Check: `python -c "import temporalio"` in the editable env; a stub test imports `trade_researcher.temporal` without network

- [x] 2. Write failing tests for `DeskRunWorkflow` activity order, compact args, and RetryPolicy on transient failure (R1, R2, R10, R11)  
  - Check: `pytest tests/temporal/test_desk_run_workflow.py` fails for the right reason (missing workflow)

- [x] 3. Implement `DeskRunWorkflow` + collect / run_langgraph / write_reports activities; optional CLI flag or config to start via Temporal; leave prior `runner.analyze` try/except as commented `HUMAN TEMPORAL:` comparison (R1, R2, R5, R10)  
  - Check: `pytest tests/temporal/test_desk_run_workflow.py` passes; `pytest tests/test_catalyst_graph.py` (or existing graph/decision subset) still green

- [x] 4. Write failing tests for watch handoff and slot Schedule/grace (R3, R4)  
  - Check: `pytest tests/temporal/test_watch_handoff.py tests/temporal/test_slot_schedule.py` fail for the right reason

- [x] 5. Implement watch → start `DeskRunWorkflow` (Temporal path) and `SlotScanWorkflow` + Schedule registration helper; `HUMAN TEMPORAL:` on `_desk_run` and `schedule.run_due` failure path (R3, R4, R5)  
  - Check: `pytest tests/temporal/test_watch_handoff.py tests/temporal/test_slot_schedule.py` pass; existing `tests/test_schedule.py` still pass

- [x] 6. Vendor 429 example (simplest Activity retry demo): comment out the old hand-rolled sleep-retry body **above** the new call using the R5 layout (`HUMAN TEMPORAL:` / agreed marker on top, old `yf_retry` or Massive `get` 429 loop fully commented, then live activity/RetryPolicy path); extend the R5 file-contract test so this site is asserted too  
  - Check: `pytest tests/temporal/test_human_temporal_comments.py` passes and the vendor file shows commented-old-above / Temporal-below

- [x] 7. [parallel] Docs + viewer always-on: update `docs/operations.md` for three-process Temporal, Full detail URLs (`/detail`, `?tab=detail`), and dashboard LaunchAgent install; implement install helper or plist writer if missing (R6, R8, R9); extend list_runs/persistence coverage if needed (R7)  
  - Check: `pytest tests/temporal/test_ops_docs.py tests/test_dashboard.py -k 'detail or list_runs or home'` (adjust names to what exists) green

- [x] 8. Update `docs/security.md` / `docs/architecture.md` decision row for Temporal control plane; final offline suite slice for temporal tests with network refused (R6, R11)  
  - Check: `pytest tests/temporal tests/security -q` green; `ruff check` on touched paths

## Docs to update

`docs/features/temporal-desk-orchestration.md`, `docs/architecture.md`, `docs/security.md`, `docs/operations.md`, `.env.example` if any new optional Temporal host setting is introduced (local default only).

## Notes

Dependency add confirmed by specs approved. Build only after `plan approved` / `let's build`.

Locked at plan approved (2026-11-24): marker `HUMAN TEMPORAL:`; task 6 vendor target Yahoo `yf_retry`.
