# Rename Catalyst Desk to Trade Researcher

## Goal
The product the operator sees is Trade Researcher, and the command is `trade-researcher` followed by the ticker (`trade-researcher NVDA`). Saved reports and `CATALYST_*` settings keep working.

## Done when
- `trade-researcher` is the installable command and the Typer name (`test_cli_is_named_trade_researcher`, `test_installable_command_is_trade_researcher`).
- Banners, report titles, the dashboard brand, the empty-state commands, and the worker brand say Trade Researcher (`test_dashboard_without_reports_says_to_run_trade_researcher`, `test_the_report_page_tells_the_story_card_by_card`, `test_summary_is_the_table_and_one_line_per_ticker`).
- The dashboard home URL is `http://127.0.0.1:8787/trade-researcher`. `/catalyst-desk` still opens the same page (`test_home_url`, `test_legacy_catalyst_desk_path_still_opens`).
- A new install uses `~/.trade-researcher`. An existing `~/.catalyst-desk` is kept when the new folder is absent (`test_fresh_home_is_trade_researcher`, `test_existing_catalyst_desk_folder_is_kept`, `test_new_home_wins_when_both_folders_exist`).
- README, AGENTS.md, operations, architecture, and security name the new command and home. `pytest` and `ruff check .` pass.

## Design
None: one product rename. The Python package stays `catalyst_desk`. Env vars stay `CATALYST_*`. Run folders stay under `reports/catalyst/`. The GitHub repo and the deployed worker name stay `catalyst-desk`.

`catalyst` remains an installable alias of the same Typer app so an already-loaded LaunchAgent keeps running. Docs and the weekday workflow use `trade-researcher`.

## Security
- Dashboard path is still a fixed string on `127.0.0.1`. The old path is accepted as the same shell, not as a file path. Category 5 and 9, `tests/security/test_boundaries.py`.
- No new secrets. `CATALYST_*` names are unchanged so existing `.env` values and Actions secrets stay valid. Category 2.
- Data home choice only reads whether two directories exist. It does not follow ticker input. Category 3.

## Tasks
- [x] Write failing tests for the command name, dashboard URL, empty-state copy, report title, and data-home choice.
- [x] Implement the command, banners, dashboard path, report headings, and data-home fallback.
- [x] Update living docs, README, AGENTS.md, the worker brand, and the weekday workflow command.
- [x] Check: `pytest` and `ruff check .`

## Docs to update
docs/features (command and URL lines), docs/architecture.md, docs/security.md, docs/operations.md, AGENTS.md, README.md.

## Notes
Left unchanged on purpose: import package `catalyst_desk`, `CATALYST_*` env vars, on-disk `reports/catalyst/` folder, GitHub repo `hadhwaryu/catalyst-desk`, Cloudflare worker name `catalyst-desk-worker`, and the session cookie name. The word catalyst still means the market event in prompts and evidence copy.

Bugbot: `--install-schedule` now deletes `com.catalystdesk.scan.plist` and prints `launchctl bootout` for that label. Test: `test_install_deletes_the_previous_launch_agent`.
