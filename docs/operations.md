# Operations

Local desk runs on this machine — **that is the primary product** (generate reports, expand past runs, read the signal board). Remote produce may still run on GitHub Actions. The Cloudflare Worker **board is parked**: leave `worker/` and its deploy alone; do not build more Worker UI until a later, explicit feature. There is no multi-tenant production host.

## How you run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # then fill in keys locally
trade-researcher --check
```

Optional Telegram brief: set `TELEGRAM_BOT_TOKEN` (BotFather) and `TELEGRAM_CHAT_ID` (your DM or private group), open the **Telegram** tab on the desk, preview a run, then Send. Values are never shown in the UI — only set / not set.

| Command | What it does |
|---|---|
| `trade-researcher NVDA,PLTR` | Full desk on those tickers |
| `trade-researcher` | One scan, then a full desk on the best names (default `--top 5`; `--deep` is an alias) |
| `trade-researcher --watch` | Keep scanning until stopped |
| `trade-researcher --dashboard` or `datalish` | Local desk at http://127.0.0.1:8787/dashboard — tabs **Runs** (`?tab=runs`), **Track record** (`?tab=track`), **Full detail** (`?tab=detail` or http://127.0.0.1:8787/detail), and **Telegram** (`?tab=telegram`); board/workspace from `desk.json`; Track from `track/calls.jsonl` + `track/followed.json`; Full detail is the date → run folder → file tree; Telegram shows config status + brief preview and optional Send. Legacy `/trade-researcher` still opens the desk. |
| `trade-researcher --dashboard` or `datalish` | Local desk at http://127.0.0.1:8787/dashboard — tabs **Runs** (`?tab=runs`), **Track record** (`?tab=track`), and **Full detail** (`?tab=detail` or http://127.0.0.1:8787/detail); board/workspace from `desk.json`; Track from `track/calls.jsonl` + `track/followed.json`; Full detail is the date → run folder → file tree (`summary.md`, `report.html`, ticker files, JSON) with on-disk paths. Open a ticker for the **Ask about this run** strip (`POST /api/report-ask`, needs the same quick-LLM key as desk runs, e.g. `DEEPSEEK_API_KEY`). Legacy `/trade-researcher` still opens the desk. |
| `trade-researcher --install-schedule` | Write a LaunchAgent for one scan at 7:00, 9:00, and 2:15 PM America/Denver, Monday through Friday. A start more than 20 minutes late is recorded as missed and does not scan. |
| `trade-researcher --install-dashboard` | Write a KeepAlive LaunchAgent so `trade-researcher --dashboard` starts at login (no secrets in the plist). |
| `trade-researcher NVDA --temporal` | Start a `DeskRunWorkflow` for each named ticker (needs Temporal server + worker; see below). |
| `trade-researcher --review` | Score saved calls against later prices |
| `pytest` | Offline suite. Network calls are refused. |

### Temporal (local durable desk)

Three processes — the Cursor Temporal **plugin/skill is not part of the runtime**:

1. `temporal server start-dev` — local cluster + Web UI (usually http://localhost:8233)
2. `python -m trade_researcher.temporal.worker` — polls task queue `trade-researcher` (holds API keys from `.env`)
3. CLI client — e.g. `trade-researcher NVDA --temporal`, or watch handoff / Schedule helpers

Finished reports still land under `~/.trade-researcher/reports/`. Closing the dashboard does **not** delete them. Browse past runs at:

- http://127.0.0.1:8787/detail
- http://127.0.0.1:8787/dashboard?tab=detail

Use `--install-dashboard` if you want that viewer up after login without starting it by hand.

Reports, caches, and the call log default to `~/.catalyst-desk/`. Each run folder includes `report.html`, `summary.md`, and one `{TICKER}.html` plus `{TICKER}.md` per name. Override with `CATALYST_RESULTS_DIR` and `CATALYST_CACHE_DIR`. Optional personal watchlist: `~/.catalyst-desk/watchlist.txt` (one ticker per line), or `CATALYST_WATCHLIST_FILE`. Those names are always merged into analyze/scan batches and marked on the signal board. `CATALYST_NO_BROWSER=1` skips opening a browser.
Reports, caches, and the call log default to `~/.trade-researcher/`. If that folder is missing and `~/.catalyst-desk/` is already there, the older folder is used so saved reports stay put. A new run is a folder directly under `reports/`. The page `http://127.0.0.1:8787/dashboard` lists every run there, and any run still under `reports/catalyst/`. Override with `TRADE_RESEARCHER_RESULTS_DIR` and `TRADE_RESEARCHER_CACHE_DIR`. The `CATALYST_` names still work when the new name is unset. Optional personal watchlist: `~/.trade-researcher/watchlist.txt` (one ticker per line), or `TRADE_RESEARCHER_WATCHLIST_FILE` (`CATALYST_WATCHLIST_FILE` still works). Those names are always merged into analyze/scan batches and marked on the signal board. `TRADE_RESEARCHER_NO_BROWSER=1` skips opening a browser (`CATALYST_NO_BROWSER` still works). The command `catalyst` still runs the same program. `trade-researcher --install-schedule` writes LaunchAgent `com.trade.researcher.scan` and deletes `~/Library/LaunchAgents/com.catalystdesk.scan.plist` when that file is there, so login does not start the old job again. It prints `launchctl bootout` for that label when it removed the file. Run that bootout if the old agent is still loaded in this session, then the printed `bootstrap`.

## Environments

| Environment | URL | Deploys when | Secrets live in |
|---|---|---|---|
| local | http://127.0.0.1:8787/dashboard | you run `trade-researcher` or `datalish` | `.env` (gitignored) |
| remote produce | (no URL; writes `state` branch) | weekday crons + `workflow_dispatch` on **Remote desk scan** | GitHub Actions secrets (`MASSIVE_API_KEY` or `POLYGON_API_KEY`, LLM keys) |
| remote board | Cloudflare Worker `/dashboard` | `cd worker && npx wrangler deploy` | Worker secrets: `CATALYST_DASHBOARD_ACCESS_SECRET`, `CATALYST_GITHUB_STATE_TOKEN`; var `GITHUB_REPOSITORY` |

**Remote desk produce:** `.github/workflows/remote-desk.yml` runs `trade-researcher --slot` (never `--watch`) at the Denver weekday slots, then `python -m trade_researcher.desk.remote_publish` writes schedule + scrubbed `desk.json` under `schedule/` and `boards/` on the private `state` branch. Do not put dashboard or vendor secrets in the published JSON.

**Remote desk Worker:** `worker/` serves login + schedule strip + signal board from Contents API `ref=state` only. Open `/dashboard`, enter the access secret once (or `Authorization: Bearer …`). Worker tests: `cd worker && npm test`. Deploy: set Worker secrets, then `npx wrangler deploy` from `worker/`.

**First-time produce smoke:** add Actions secrets (`MASSIVE_API_KEY` / `POLYGON_API_KEY`, `DEEPSEEK_API_KEY` or your LLM key), then `gh workflow run "Remote desk scan"`. Confirm `origin/state` exists with `schedule/` and (on success) `boards/latest.json`. Outside the Denver 20-minute grace the job may skip or record missed/failed without inventing a board.

CI on PRs still runs `pytest` only; Worker vitest is local/`worker` until you add it to CI in a later change. The remote-desk workflow needs repo secrets before it can scan.
There is no hosted multi-tenant production. CI on PRs runs the test job (coverage floor) and a **security** job (gitleaks, bandit, pip-audit). The remote-desk workflow is separate and needs repo secrets before it can scan.

## GitHub Security checklist

What should be true for `hadhwaryu/catalyst-desk` after this feature:

| Check | Expected | How to verify |
|---|---|---|
| CI security job | gitleaks + bandit (`-ll`) + pip-audit on every PR / `main` push | PR checks · `tests/security/test_github_security_gates.py` |
| Dependabot version updates | Weekly PRs for `pip` and `github-actions` | `.github/dependabot.yml` · Dependabot tab |
| Dependabot / vulnerability alerts | Enabled on the repo | GitHub → **Security** → Dependabot alerts · `gh api repos/:owner/:repo/vulnerability-alerts` returns **204** |
| Native secret scanning / push protection | Off on this private personal-repo plan unless GitHub Advanced Security is added | Security → Secret scanning says disabled · **CI gitleaks remains the gate** (pre-commit + `ci.yml`) |
| Repo hygiene | Tracked files must not contain secret-shaped patterns or secret filenames | `tests/security/test_repo_hygiene.py` · pre-commit gitleaks |
| Remote `state` board | No API key values in published JSON | `remote_publish` scrub · `test_publish_writes_board_and_day_schedule_without_secrets` |
| Actions secret injection | Keys only via `${{ secrets.* }}`; never echoed | `remote-desk.yml` · `test_remote_desk_maps_secrets_without_echo` |

**Manual check (once per machine/operator):** open https://github.com/hadhwaryu/catalyst-desk/security — confirm Dependabot alerts are on; confirm Secret scanning is either on or explicitly unavailable; confirm the latest `main` CI security job is green.

To turn vulnerability alerts on if they ever show off:

```bash
gh api -X PUT repos/:owner/:repo/vulnerability-alerts
gh api -X PUT repos/:owner/:repo/automated-security-fixes
```

Secret scanning for private repos usually needs a paid Advanced Security SKU; do not treat a 404/disabled status as a missing CI gate.

## Roll back

There is no deploy to undo. To return to an older desk, check out that commit and run it again. Reports already written under `~/.trade-researcher/reports/` stay on disk until you delete them. `track/calls.jsonl` is append-only.

## Config and data changes

New environment variables go in `.env.example` with an empty value, and in the secrets table in `docs/security.md`, in the same change. There is no database.

## Health and monitoring

No `/health` endpoint and no uptime monitor. The desk is healthy when `trade-researcher --check` says each configured source and model answered, and when `pytest` passes. That check includes **Street / analyst (Yahoo)** and Reddit (API when keyed, keyless hot RSS otherwise).

Logs are the terminal. The dashboard stays quiet unless `CATALYST_DASHBOARD_VERBOSE` or `DATALISH_VERBOSE` is set. Do not log key values.

## When it breaks

1. Re-run `trade-researcher --check` and read the ticker error on the result (`ExceptionType: message` in the run).
2. **Reddit:** public `hot.rss` / search RSS is retired (HTTP 404). Keyless Reddit will fail until you set free script-app keys: `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET` from [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps). No paid Reddit plan is required.
3. If a dependency upgrade caused it, reinstall the previous package versions from git history and run `pytest`.
4. Fix through Plan → Build → /ship with a test that reproduces the failure.
