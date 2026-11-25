# Feature: Temporal desk orchestration

- Status: built
- Risk: high
- Key files: `trade_researcher/temporal/`, `trade_researcher/desk/runner.py`, `trade_researcher/watch/loop.py`, `trade_researcher/desk/schedule.py`, `trade_researcher/cli.py`, `trade_researcher/dataflows/vendors/yahoo/common.py`

## Problem and goal

Trade Researcher already survives finished runs on disk, but mid-flight desk work dies with the process: a giant `try/except` in `runner.analyze`, watch desk runs on an in-memory thread pool, and schedule slots that mark `failed` once with no retry. Vendor helpers hand-roll `sleep` retries. For a Solutions-Architect-ready Phase 1, Temporal becomes the durable control plane around the desk run and the weekday slot, while LangGraph and chance/bias/action stay as they are. Closing the dashboard must not be confused with losing reports; past boards stay on disk and remain easy to open (Full detail link + simplest always-on viewer path).

## Requirements

- R1. When a single-ticker desk run is started through the Temporal path, the app shall execute a `DeskRunWorkflow` whose activities are, in order, collect dossier, run LangGraph analyze, and write reports — and shall not put dossier or LLM prose payloads into workflow history (ticker, as-of, and path/ids only).
- R2. When a collect or LangGraph activity fails with a transient vendor/LLM/network error, the app shall retry that activity per a RetryPolicy and shall not require the operator to re-run the whole CLI by hand for that transient failure.
- R3. When a watch alert would start a deep desk run, the Temporal path shall start a `DeskRunWorkflow` (or child workflow) instead of `ThreadPoolExecutor.submit(_desk_run)`, so the job survives worker restart.
- R4. When a weekday Denver slot is due on the Temporal path, the app shall run a `SlotScanWorkflow` (triggered by a Temporal Schedule for 7:00, 9:00, and 14:15 America/Denver, Mon–Fri) that respects the existing 20-minute grace (late → missed, no scan) and records ran/missed/failed without inventing board rows.
- R5. When Temporal code replaces a critical catch-and-drop or hand-rolled retry block (`runner.analyze`, watch `_desk_run`, `schedule.run_due` scan failure, and at least one vendor 429 helper such as Yahoo `yf_retry` or Massive `get`), the app shall leave the previous implementation in the source as commented-out comparison code, introduced by a `HUMAN TEMPORAL:` comment naming what replaced it — and shall not silently delete that block.
- R6. When the operator runs the local Temporal stack for this feature, the app docs shall state three processes: `temporal server start-dev` (cluster + Web UI), a Python worker process registering the workflows/activities, and the CLI (or Schedule) as the client — and shall state that the Temporal Cursor plugin/skill is not part of the runtime.
- R7. When a desk run has already written reports under the results directory, closing the CLI or dashboard process shall not delete those report files; restarting `trade-researcher --dashboard` shall still list those runs.
- R8. When the operator opens Full detail, the dashboard shall keep a direct URL to the reports tree at `http://127.0.0.1:8787/detail` (and `http://127.0.0.1:8787/dashboard?tab=detail`) showing date → run folder → allowlisted files; the feature shall document that link in `docs/operations.md` and shall not create empty placeholder report files.
- R9. When the operator wants the desk viewer available without remembering to start it, the app shall provide the simplest local always-on path: a documented LaunchAgent (or extend install-schedule docs) that starts `trade-researcher --dashboard` on login — not a new GitHub-hosted UI in this feature.
- R10. When chance, bias, or action are computed on the Temporal path, the app shall still compute them in `desk/decision.py` (and related code) inside activities, not in workflow code and not by asking the model for the final percent.
- R11. When Temporal is introduced, the new Python dependency (`temporalio` or the agreed SDK package) shall be added only after explicit operator confirmation (AGENTS.md dependency ask), and tests shall mock the Temporal client/worker boundary so the default suite still refuses the network.

## Out of scope

- Replacing LangGraph node-by-node with Temporal activities; human-approval signals; track-record delayed timers; Temporal Cloud / self-hosted production cluster; replacing GitHub Actions remote produce; un-parking the Cloudflare Worker board; deleting or rewriting dashboard parse/display `try/except` guards; inventing empty report files; running the localhost dashboard on GitHub Actions.

## Experience

Day one: start Temporal dev server, start the Trade Researcher worker, run a ticker (or wait for a Schedule slot). Temporal UI shows the workflow and activity retries. Reports still land under `~/.trade-researcher/reports/`. Open `http://127.0.0.1:8787/detail` (or start dashboard via the always-on LaunchAgent) to browse date → run → files. If the dashboard process is stopped, files remain on disk; restart dashboard or open the reports folder in Finder. Source at replaced sites shows commented pre-Temporal `try/except` under `HUMAN TEMPORAL:` for before/after comparison (interview demos).

## Data and interfaces

- New package area for workflows, activities, worker entrypoint, and client start helpers (exact module path chosen in plan).
- Temporal task queue name documented (e.g. `trade-researcher`).
- Env: existing vendor/LLM keys on the **worker** process only; no new secret names required for local `start-dev`. Optional later Cloud API key is out of scope.
- Reports layout unchanged: run folders with `report.html`, `desk.json`, `run.json`, per-ticker files.
- Schedule semantics unchanged: Denver slots, 20-minute grace, `slots.jsonl` statuses.
- Docs: `docs/operations.md` updated for Temporal three-process local run, Full detail URLs, and dashboard LaunchAgent.

## Security

- Worker holds the same env secrets as today’s CLI; do not log keys or put them in workflow payloads (categories 1–2).
- Workflow arguments limited to ticker / as-of / path ids — untrusted ticker strings still go through existing safe path helpers before any filesystem write (categories 3, 5).
- Local Temporal UI and dashboard remain loopback / operator machine; do not bind dashboard on `0.0.0.0` (category 9).
- No new remote input surface in this feature; GitHub Actions remote produce unchanged.
- Dependency add is gated by operator yes (supply-chain); security tests stay offline with mocks (category 8 for frozen numbers inside activities).

## Verification

- R1 → unit/contract tests: workflow definition registers three activities in order; history payload fixtures exclude dossier/LLM blobs.
- R2 → activity retry policy test (or Temporal test environment): transient failure retries; permanent failure surfaces without hanging forever.
- R3 → watch handoff test: starting a deep run uses the Temporal client start API (mocked), not `ThreadPoolExecutor.submit` for `_desk_run` on the Temporal path.
- R4 → schedule contract tests: three Denver weekday times; late >20 minutes → missed and no scan activity.
- R5 → characterization/lint-style test or file contract: replaced sites retain `HUMAN TEMPORAL:` and commented prior `try`/`except` (or prior retry helper body).
- R6 → docs test or ops doc assert for `start-dev`, worker, client, and “plugin is not runtime”.
- R7 → existing/extended dashboard list_runs test: reports on disk still listed after “server” restart simulation.
- R8 → dashboard URL tests for `/detail` and `?tab=detail`; ops doc names those URLs; no test expects empty placeholder files.
- R9 → docs/plist contract for dashboard LaunchAgent (or documented install command).
- R10 → existing decision/graph tests remain green; no workflow code imports `decision.decide` as workflow-sandbox logic.
- R11 → dependency only after ask; suite mocks Temporal; network still refused.
- Manual: `temporal server start-dev` + worker + one `NVDA` desk workflow; confirm UI retries; confirm `~/.trade-researcher/reports/…` and Full detail tree; stop dashboard, confirm files remain, restart dashboard and open `/detail`.

## Open questions

None — decided at `specs approved` (2026-11-24): add `temporalio`; LaunchAgent for `--dashboard` on login; one feature with plan slices DeskRun → Schedule → watch handoff.

---
<!-- Filled by /ship once built. -->

## How it works

Local Temporal: `temporal server start-dev` + `python -m trade_researcher.temporal.worker` + CLI. `DeskRunWorkflow` runs activities `collect_dossier` → `run_langgraph` → `write_reports` (path refs only; dossiers staged under `results_dir/.temporal/`). `--temporal` starts one workflow per named ticker. Watch `_desk_run` calls `watch_handoff.start_from_verification`. `SlotScanWorkflow` / `denver_slot_specs` cover Denver slots; `run_due` grace unchanged. `--install-dashboard` writes a KeepAlive LaunchAgent. Replaced try/catch sites keep `HUMAN TEMPORAL:` commented comparisons above the live path. Chance/bias/action stay in `decision.py` inside activities.

## Tests

- R1 → `tests/temporal/test_desk_run_workflow.py::test_desk_run_input_is_compact_no_dossier_or_llm_blob`, `test_desk_run_workflow_runs_activities_in_order`
- R2 → `tests/temporal/test_desk_run_workflow.py::test_desk_activity_retry_policy_configured`
- R3 → `tests/temporal/test_watch_handoff.py`
- R4 → `tests/temporal/test_slot_schedule.py`
- R5 → `tests/temporal/test_human_temporal_comments.py`
- R6 → `tests/temporal/test_ops_docs.py::test_operations_doc_covers_temporal_three_process_and_detail_urls`
- R7 → `tests/test_dashboard.py::test_list_runs_newest_first` (reports on disk; dashboard re-lists)
- R8 → `tests/temporal/test_ops_docs.py` + existing `/detail` dashboard coverage
- R9 → `tests/temporal/test_ops_docs.py::test_dashboard_launch_agent_plist_has_no_secrets`, `tests/test_schedule.py::test_dashboard_keepalive_plist_runs_dashboard`
- R10 → `tests/temporal/test_desk_run_workflow.py::test_workflow_modules_do_not_import_decision_math`, `tests/test_catalyst_graph.py`
- R11 → `tests/temporal/test_stub_import.py`; offline suite (no Temporal download in default tests)
- Stage path → `tests/temporal/test_stage_path_boundary.py`

## History

- 2026-11-24 · `.cursor/plans/archive/temporal-desk-orchestration.md` · feat/temporal-desk-orchestration
