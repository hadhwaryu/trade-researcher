# Feature: Drop the Catalyst Desk name

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/report.py`, `trade_researcher/desk/dashboard.py`, `trade_researcher/default_config.py`, `worker/src/dashboard.ts`

## Problem and goal

The command, the dashboard URL, and a fresh data folder already say Trade Researcher. The program the operator installs is still the `catalyst_desk` package, settings are still `CATALYST_*`, and a new run is still saved under `reports/catalyst/`. This feature makes the product name, the import name, the settings names, and the place reports are written and found say Trade Researcher, while old folders, old settings, and the market-event word "catalyst" keep working.

## Requirements

- R1. When the package is installed, the import name shall be `trade_researcher`. The commands `trade-researcher`, `catalyst`, and `datalish` shall start that package. There shall be no installed `catalyst_desk` package. CI coverage shall measure `trade_researcher` and shall keep the same fail-under number.
- R2. When a run is saved, the app shall write the run folder directly under the reports directory: `<results_dir>/<Month D, YYYY TICKERS H.MM.SS AM>`. The folder-name rules and the files inside (`report.html`, `summary.md`, `{TICKER}.html`, `{TICKER}.md`, `run.json`) shall stay as they are. The app shall not create a new `catalyst` directory for that run.
- R3. When the dashboard, review, or prior-run lookup lists runs, it shall include run folders directly under `reports/` and run folders under `reports/catalyst/`. The directory named `catalyst` shall not itself count as a run. Listing shall stay inside the configured results directory.
- R4. When `~/.trade-researcher` is missing and `~/.catalyst-desk` exists, the data home shall be `~/.catalyst-desk`. When `~/.trade-researcher` exists, it shall win. A fresh machine with neither folder shall use `~/.trade-researcher`.
- R5. When both `TRADE_RESEARCHER_<NAME>` and `CATALYST_<NAME>` are set for a setting the app already reads, the app shall use `TRADE_RESEARCHER_<NAME>`. When only `CATALYST_<NAME>` is set, the app shall use that. This covers results dir, cache dir, brands file, watchlist file, the LLM settings in the default config, `NO_BROWSER`, `DASHBOARD_VERBOSE`, and `DASHBOARD_ACCESS_SECRET`.
- R6. When the localhost dashboard receives `GET /catalyst-desk` or `GET /catalyst-desk/`, it shall serve the same page as `GET /trade-researcher`.
- R7. When a report names the kind of market event, it shall keep the word catalyst (a filing, a news story, or social buzz). Titles, banners, empty-state commands, and the worker page brand shall say Trade Researcher.
- R8. Living docs (`AGENTS.md`, architecture, operations, security, feature docs that name the package or the report path, and the pull-request template) shall name `trade_researcher` and the report path in R2. `docs/archive/` and `.cursor/plans/archive/` shall keep their existing wording. `wrangler.toml` worker name, `GITHUB_REPOSITORY` `hadhwaryu/catalyst-desk`, and the session cookie `catalyst_desk` shall stay as they are.

## Out of scope

- Renaming the GitHub repository, the Cloudflare worker, or the session cookie, and rotating deployed secrets.
- Changing run-folder spelling, report filenames, chance, bias, action, or the meaning of "catalyst" as a market event.
- Deleting or moving reports already saved under `reports/catalyst/` or `~/.catalyst-desk`.

## Experience

`trade-researcher NVDA` still prints Trade Researcher and still opens `http://127.0.0.1:8787/trade-researcher`. The new folder is `~/.trade-researcher/reports/November 24, 2026 NVDA 8.03.00 AM/`, with the same files as today. An older run under `reports/catalyst/` still appears on the board. A shell that only has `CATALYST_RESULTS_DIR` set still writes there. A bookmark to `/catalyst-desk` still opens the board. `catalyst NVDA` still starts the same program.

## Data and interfaces

The Python package directory moves from `catalyst_desk/` to `trade_researcher/`. New runs are siblings of the old `catalyst` directory, not children of it. Each existing `CATALYST_*` setting gains a `TRADE_RESEARCHER_*` name with the same meaning; the old name remains a fallback. No new secret is required. The worker keeps reading `CATALYST_DASHBOARD_ACCESS_SECRET` and `CATALYST_GITHUB_STATE_TOKEN`, and also accepts the `TRADE_RESEARCHER_` names for those two.

## Security

- Report discovery reads two directories inside the configured results dir. Threat: a crafted folder name escapes that dir. Mitigation: keep using `parse_run_stamp` (one path segment, no traversal) and do not follow `..` (`docs/security.md` category 3).
- A second env prefix can override where reports go and which dashboard secret is used. Threat: an unexpected `TRADE_RESEARCHER_*` value silently wins. Mitigation: read the new name only as the same setting, never log the value, and leave the secret in the environment (category 2). Unset stays fail-closed for the remote board (category 4).
- `/catalyst-desk` stays a fixed route on `127.0.0.1`, not a file path from the request (categories 5 and 9).
- The rename does not let model prose set chance, bias, or action (category 8). No new network call and no new secret written to disk (categories 1 and 2).

## Verification

Unit tests for R1–R8: import and script targets, a saved run with no `catalyst` segment, discovery of both a new folder and an old `reports/catalyst/` folder, env precedence both ways, the legacy dashboard route, the market-event word still present on a card, and the worker name plus cookie left unchanged. One manual check: `trade-researcher NVDA` with `TRADE_RESEARCHER_NO_BROWSER=1`, confirm the new folder sits directly under `reports/`, then confirm an older `reports/catalyst/` run still shows on the board.

## Open questions

---

## How it works

`setting(suffix)` reads `TRADE_RESEARCHER_<suffix>` when it is non-empty, otherwise `CATALYST_<suffix>`. Config paths, LLM settings, `NO_BROWSER`, and `DASHBOARD_VERBOSE` go through it. The worker uses the same rule for the board secret and the GitHub token.

`allocate_run_folder` writes the run directory directly under the reports directory. `iter_saved_runs` lists that directory and `reports/catalyst/`. The same folder name in both places counts once, and the direct child wins. The dashboard root is the reports directory. `run_folder` opens the direct child or the legacy folder, and both the file server and the command board use it. The schedule file stays at `reports/schedule/slots.jsonl`.

## Tests

- R1 → `tests/test_product_name.py::test_package_import_is_trade_researcher`, `test_installable_command_points_at_trade_researcher`
- R2 → `tests/test_run_folder_name.py::test_write_reports_sits_directly_under_the_reports_dir`
- R3 → `tests/test_run_folder_name.py::test_saved_runs_include_new_and_legacy_folders`, `tests/test_dashboard.py::test_dashboard_serves_a_legacy_run_and_a_new_run`, `test_legacy_run_opens_its_command_board`, `tests/security/test_boundaries.py::test_dashboard_path_cannot_leave_the_reports_root`
- R4 → `tests/test_product_name.py::test_fresh_home_is_trade_researcher`, `test_existing_catalyst_desk_folder_is_kept`, `test_new_home_wins_when_both_folders_exist`
- R5 → `tests/test_env_overrides.py::test_trade_researcher_env_wins_over_catalyst_env`, `test_catalyst_env_still_applies_when_the_new_name_is_unset`, `worker/test/dashboard-auth.test.ts` (prefers the new secret), `worker/test/dashboard-fetch.test.ts` (prefers the new token)
- R6 → `tests/security/test_boundaries.py::test_old_dashboard_path_still_opens_the_desk`
- R7 → `tests/test_run_folder_name.py::test_market_event_is_still_called_a_catalyst`
- R8 → `worker/test/dashboard-auth.test.ts` (worker name, repository, and cookie stay)

## History

- 2026-11-24 · `.cursor/plans/archive/drop-catalyst-desk-name.md`
