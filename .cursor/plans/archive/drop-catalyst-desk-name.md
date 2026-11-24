# Drop the Catalyst Desk name

## Goal
Make the import name, the settings names, and the folder where runs are written and found say Trade Researcher, while old reports and old `CATALYST_*` settings still open. Spec: `docs/features/drop-catalyst-desk-name.md`.

## Done when
- R1 → `test_package_import_is_trade_researcher`, `test_installable_command_points_at_trade_researcher`. CI `--cov` target is `trade_researcher`. `COV_MIN` stays 72.
- R2 → `test_write_reports_sits_directly_under_the_reports_dir`.
- R3 → `test_saved_runs_include_new_and_legacy_folders`, `test_dashboard_serves_a_legacy_run_and_a_new_run`, existing `test_dashboard_path_cannot_leave_the_reports_root`.
- R4 → existing `test_fresh_home_is_trade_researcher`, `test_existing_catalyst_desk_folder_is_kept`, `test_new_home_wins_when_both_folders_exist`.
- R5 → `test_trade_researcher_env_wins_over_catalyst_env`, `test_catalyst_env_still_applies_when_the_new_name_is_unset`, `test_worker_prefers_trade_researcher_secret`.
- R6 → existing `test_old_dashboard_path_still_opens_the_desk`.
- R7 → `test_market_event_is_still_called_a_catalyst`.
- R8 → `test_worker_name_cookie_and_repo_stay`. Living docs named in the spec use `trade_researcher` and the R2 path. `pytest`, `ruff check .`, and `cd worker && npm test` pass.

## Design
The dashboard's serve root is `results_dir/catalyst` today. `list_runs` and `_serve_run` only see children of that root, and a path must stay inside it. Schedule rows are loaded from `root.parent`, which is `results_dir`.

Two ways to see both a new run and an old one:

1. **Widen the serve root to `results_dir`.** New runs are direct children. Lookup also opens `results_dir/catalyst/<run>` when the direct child is missing. Both paths stay inside `results_dir`, so the existing `relative_to` check still applies. `load_slots` is called with `results_dir` itself, because `root.parent` would become the home folder.
2. **Keep the serve root on `reports/catalyst` and also scan the parent.** A new run lives outside that root, so `_serve_run` would 403 it.

Recommendation: option 1. `reports_root()` returns `results_dir`, creates that directory, and does not create `catalyst/`. `resolve_run_dir(root, run_id)` accepts one path segment that `parse_run_stamp` accepts, prefers `root / run_id`, then `root / "catalyst" / run_id`, and still requires the resolved path to sit inside `root`.

Settings use one helper, `setting(suffix)`, which returns `TRADE_RESEARCHER_<suffix>` when it is non-empty and otherwise `CATALYST_<suffix>`. An empty string counts as unset. The worker uses the same rule for `DASHBOARD_ACCESS_SECRET` and `GITHUB_STATE_TOKEN`. The publish denylist gains the new secret name so a value set only under `TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET` is still scrubbed.

```mermaid
flowchart TD
  save[write_reports] --> direct["results_dir / run folder"]
  list[list and prior-run lookup] --> direct
  list --> legacy["results_dir / catalyst / run folder"]
  serve[_serve_run] --> direct
  serve --> legacy
  setting[setting suffix] --> neu["TRADE_RESEARCHER_suffix"]
  neu -->|empty or unset| old["CATALYST_suffix"]
```

The package directory stays `catalyst_desk` until the last task. Behavior tests import the current package. The last task moves the tree and rewrites imports in one step so the suite is never half-renamed.

## Security
None beyond the spec. The path check stays `parse_run_stamp` plus `relative_to(results_dir)`. `setting()` does not log values. The remote board still fails closed when both secret names are empty. Chance, bias, and action code is not edited.

## Tasks
- [x] Write failing tests for the new run parent and for finding both parents, plus a characterization test that a market-event line still says catalyst (R2, R3, R7). Files: `tests/test_run_folder_name.py`, `tests/test_dashboard.py`. Move the existing "name taken" collision from `tmp_path/catalyst/` to `tmp_path/` so it still tests a same-second suffix. **Done when:** `pytest tests/test_run_folder_name.py::test_write_reports_sits_directly_under_the_reports_dir tests/test_run_folder_name.py::test_saved_runs_include_new_and_legacy_folders tests/test_dashboard.py::test_dashboard_serves_a_legacy_run_and_a_new_run -q` fails because writes still go under `catalyst/` or lookup misses one tree, and `pytest tests/test_run_folder_name.py::test_market_event_is_still_called_a_catalyst -q` passes.
- [x] Save new runs directly under `results_dir`, and teach prior-desk and remote publish to read `results_dir` and `results_dir/catalyst` (R2, R3). Files: `catalyst_desk/desk/report.py`, `catalyst_desk/desk/desk_home.py`, `catalyst_desk/desk/remote_publish.py`. **Done when:** the two `test_run_folder_name.py` tests from the previous task pass, and `test_run_dirs_order_by_the_clock_not_the_month_name` still passes.
- [x] ⚠ Widen the localhost dashboard root to `results_dir`, serve a legacy run under `catalyst/`, and load the schedule from `results_dir` rather than `root.parent` (R3, R6). File: `catalyst_desk/desk/dashboard.py`. **Done when:** `pytest tests/test_dashboard.py::test_dashboard_serves_a_legacy_run_and_a_new_run tests/security/test_boundaries.py::test_dashboard_path_cannot_leave_the_reports_root tests/security/test_boundaries.py::test_old_dashboard_path_still_opens_the_desk -q` passes.
- [x] Write failing tests for settings precedence (R5). File: `tests/test_env_overrides.py`. Cover results dir, one LLM setting, `NO_BROWSER`, an empty new name, and scrubbing `TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET`. **Done when:** `pytest tests/test_env_overrides.py::test_trade_researcher_env_wins_over_catalyst_env tests/test_env_overrides.py::test_catalyst_env_still_applies_when_the_new_name_is_unset -q` fails.
- [x] Read settings through `setting(suffix)` (R5). Files: `catalyst_desk/default_config.py`, `catalyst_desk/cli.py`, `catalyst_desk/desk/dashboard.py`, `catalyst_desk/desk/remote_publish.py`. The fourth file is the publish denylist: the new secret name has to be scrubbed in the same change. **Done when:** the two tests from the previous task pass, and `pytest tests/test_env_overrides.py tests/test_product_name.py -q` passes.
- [x] [parallel] Write failing worker tests for the two secret names, and lock the names that stay (R5, R8). Files: `worker/test/dashboard-auth.test.ts`, `worker/test/dashboard-fetch.test.ts`. New name wins, old name still works, both empty fails closed, cookie stays `catalyst_desk`, `wrangler.toml` name stays `catalyst-desk-worker`, repository stays `hadhwaryu/catalyst-desk`. **Done when:** `cd worker && npm test` fails on the new-name cases.
- [x] [parallel] Teach the worker to read `TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET` and `TRADE_RESEARCHER_GITHUB_STATE_TOKEN` with the `CATALYST_` names as fallback (R5). Files: `worker/src/dashboard.ts`, `worker/src/dashboard-fetch.ts`. **Done when:** `cd worker && npm test` passes.
- [x] Move the package from `catalyst_desk` to `trade_researcher` and point living docs, coverage, and `remote-desk.yml` at it (R1, R7, R8). This task rewrites imports across the tree in one step; splitting the move would leave the package unimportable. `COV_MIN` stays 72. Do not edit `docs/archive/`, `.cursor/plans/archive/`, `wrangler.toml` `name`, or the cookie. **Done when:** `pytest -q`, `ruff check .`, and `cd worker && npm test` pass, and `test_package_import_is_trade_researcher` passes.

## Docs to update
`docs/features/drop-catalyst-desk-name.md`, `docs/architecture.md`, `docs/security.md`, `docs/operations.md`, `AGENTS.md`, feature docs that still tell the operator to look under `reports/catalyst/` or to set only `CATALYST_*`, `.github/workflows/ci.yml` coverage path, `.github/workflows/remote-desk.yml` module path, `.github/pull_request_template.md`.

## Notes
`docs/architecture.md` has two copies of step 5 (an older `~/.catalyst-desk` paragraph and the current one). Leave that duplicate for a docs cleanup; this plan only replaces the package and path names.

2026-11-24: Operator asked to delete saved reports on disk and use `http://127.0.0.1:8787/trade-researcher` as the page that lists every run. Deleted the five run folders under `~/.catalyst-desk/reports/catalyst/`. Left `schedule/`, `track/`, and `watch/`. The code still reads a leftover `reports/catalyst/` folder.

Doubt: widening the serve root could make `load_slots(root.parent)` read the home directory. `serve()` now passes the reports directory itself, and the path check still requires `parse_run_stamp` plus `relative_to` that directory. `decision.py` changed only its import lines.
