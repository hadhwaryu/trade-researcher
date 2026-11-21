# Operations

Not deployed. Catalyst Desk runs on this machine. Nothing is shipped to a host, and there is no staging or production environment.

## How you run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # then fill in keys locally
catalyst --check
```

| Command | What it does |
|---|---|
| `catalyst NVDA,PLTR` | Full desk on those tickers |
| `catalyst` | One scan, then a full desk on the best names |
| `catalyst --watch` | Keep scanning until stopped |
| `catalyst --dashboard` or `datalish` | Local desk at http://127.0.0.1:8787/catalyst-desk (signal board from `desk.json`; full card in `report.html`) |
| `catalyst --install-schedule` | Write a LaunchAgent for one scan at 7:00, 9:00, and 2:15 PM America/Denver, Monday through Friday. A start more than 20 minutes late is recorded as missed and does not scan. |
| `catalyst --review` | Score saved calls against later prices |
| `pytest` | Offline suite. Network calls are refused. |

Reports, caches, and the call log default to `~/.catalyst-desk/`. Override with `CATALYST_RESULTS_DIR` and `CATALYST_CACHE_DIR`. Optional personal watchlist: `~/.catalyst-desk/watchlist.txt` (one ticker per line), or `CATALYST_WATCHLIST_FILE`. Those names are always merged into analyze/scan batches and marked on the signal board. `CATALYST_NO_BROWSER=1` skips opening a browser.

## Environments

| Environment | URL | Deploys when | Secrets live in |
|---|---|---|---|
| local | http://127.0.0.1:8787/catalyst-desk | you run `catalyst` or `datalish` | `.env` (gitignored) |
| remote produce | GitHub Actions `remote-desk.yml` | weekday crons + `workflow_dispatch` | GitHub Actions secrets (`MASSIVE_API_KEY`, LLM keys) |

**Remote desk publish (slice 1):** `.github/workflows/remote-desk.yml` runs `catalyst --slot` (never `--watch`) at the Denver weekday slots, then `python -m catalyst_desk.desk.remote_publish` writes schedule + `desk.json` under a staging tree and commits them to the private `state` branch. The Cloudflare Worker dashboard (auth + HTML) is a follow-up feature slice. Do not put dashboard or vendor secrets in the published JSON.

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

There is no deploy to undo. To return to an older desk, check out that commit and run it again. Reports already written under `~/.catalyst-desk/reports/` stay on disk until you delete them. `track/calls.jsonl` is append-only.

## Config and data changes

New environment variables go in `.env.example` with an empty value, and in the secrets table in `docs/security.md`, in the same change. There is no database.

## Health and monitoring

No `/health` endpoint and no uptime monitor. The desk is healthy when `catalyst --check` says each configured source and model answered, and when `pytest` passes.

Logs are the terminal. The dashboard stays quiet unless `CATALYST_DASHBOARD_VERBOSE` or `DATALISH_VERBOSE` is set. Do not log key values.

## When it breaks

1. Re-run `catalyst --check` and read the ticker error on the result (`ExceptionType: message` in the run).
2. If a dependency upgrade caused it, reinstall the previous package versions from git history and run `pytest`.
3. Fix through Plan → Build → /ship with a test that reproduces the failure.
