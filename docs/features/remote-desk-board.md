# Feature: Remote desk board

- Status: built
- Risk: high
- Key files: `worker/`, `.github/workflows/remote-desk.yml`, `trade_researcher/desk/remote_publish.py`

**Parked (2026-11-21):** Worker board UI is not the active product path. Code and Actions produce stay in the repo; do not delete. Primary desk is localhost — see `docs/features/local-desk-first.md`.

## Problem and goal

The localhost desk only works while this Mac is awake and on loopback. You want Catalyst (and the same pattern for other He-Man apps) always producing on a schedule and a cheap cloud dashboard you can open anytime—schedule status plus decisions—without keeping a laptop on or putting Massive/LLM keys in the browser. This feature adds GitHub Actions as the producer, a private `state` branch as the artifact store, and an authenticated Cloudflare Worker as the read-only board (He-Man Auto-Scan shape). Chance, bias, and action stay code-computed at run time; the Worker only displays published artifacts.

## Requirements

- R1. When the weekday schedule fires, GitHub Actions shall run one Catalyst scan (not watch mode) for the existing Denver slots (7:00, 9:00, 14:15 America/Denver, Monday–Friday), using secrets from the Actions environment only.
- R2. When a scheduled run finishes successfully, the workflow shall publish that run’s board artifact(s) (at least a `desk.json`-compatible payload, plus schedule/slot status for that day) to the private `state` branch, without committing API keys or `.env` values.
- R3. When a scheduled start is more than 20 minutes late or the scan fails, the published schedule status for that slot shall record missed or failed (same meanings as the local scheduler) and shall not invent a successful board for that slot.
- R4. When an authenticated visitor opens the remote dashboard, the first viewport shall show today’s schedule strip (each slot · ran / missed / failed / pending) and the latest successful signal board (at least ticker, decision, usable chance, and available Massive cues), without requiring the laptop localhost server.
- R5. When no successful board exists yet for the expected session, the dashboard shall show an empty state (and still show schedule status when present) and shall not invent tickers or decisions.
- R6. When unauthenticated requests hit the dashboard HTML or its data API, the app shall reject them (401/403) and shall not return board or schedule bodies.
- R7. When the dashboard loads data, it shall read only `state`-branch artifacts (Contents API or equivalent private fetch); it shall not call Massive, LLMs, or other vendors from the Worker or the browser.
- R8. When board or schedule text is rendered (tickers, headlines, cue labels, slot notes), the page shall escape it as HTML text; responses shall never include Actions secrets, Massive/LLM keys, or the dashboard access secret value.
- R9. When the dashboard is served over HTTPS, responses shall include web hardening appropriate to a private app (at least a CSP that blocks unexpected script sources, and no wide-open CORS for the data API).
- R10. Chance, bias, and action shown on the remote board shall be the values already computed in the published run; the Worker shall not recompute or override them.
- R11. Auth for the remote dashboard shall use a shared access secret (He-Man style: login / Bearer → session cookie), fail closed if the secret is unset, and treat the operator as the only user.

## Out of scope

- Live Massive quotes, streaming, or LLM calls from the Worker or browser.
- Editing calls, recomputing chance/bias/action, or approving trades in the UI.
- Public unauthenticated access; Cloudflare Access / OAuth (later upgrade).
- Replacing or removing the localhost desk (it may remain for deep `report.html` reads).
- One mega-hub for all He-Man apps in this PR (same pattern; separate deploys).
- Mid-day tape refresh; buying or provisioning a physical always-on mini as the producer.

## Experience

Open the Worker dashboard URL on phone or laptop. Enter the access secret once. First screen: today’s three slots with status, then the newest successful board (decisions and Massive cues). Empty morning before any run: schedule pending/empty board copy, no fake names. After a run: refresh (or reopen) to see the new board. Missed/failed slots labeled as such. Deep card reading can stay on the local desk when you are at the Mac.

## Data and interfaces

- **Produce:** GitHub Actions workflow(s) invoking Catalyst scan with existing schedule semantics; secrets: existing Massive/LLM keys in Actions, plus whatever publish token the plan chooses (e.g. contents write to `state`).
- **Store:** private repo `state` branch — board JSON (`desk.json` shape or slim publish schema), per-day schedule/slot status.
- **Serve:** Cloudflare Worker — `GET` dashboard HTML + read API; auth secret `CATALYST_DASHBOARD_ACCESS_SECRET` (name finalized in Plan; mirror He-Man `DASHBOARD_ACCESS_SECRET`).
- **No new vendor keys** on the Worker path beyond GitHub read + dashboard secret.
- Localhost dashboard and LaunchAgent schedule may remain; remote path is additive.

## Security

- New secrets: dashboard access secret; Actions publish/read token to `state`. Threat: leak in HTML/logs. Mitigation: env-only, never render, tests with fakes (categories 1–2).
- New input: unauthenticated HTTP to Worker. Threat: open read of research. Mitigation: shared-secret auth, fail closed (category 4 — newly applies to remote desk).
- New output: HTML/JSON from published vendor/model text. Threat: XSS. Mitigation: escape + CSP (categories 5, 9).
- Worker must not hold Massive/LLM keys; produce path only (categories 1–2, 8 for numbers frozen at publish).
- Docs: update `docs/security.md` auth category (no longer N/A for remote) and `docs/operations.md` for Actions + Worker deploy.

## Verification

- R1–R3 → workflow/schedule publish tests or contract tests for slot status + artifact shape (no secrets in committed fixtures).
- R4–R5 → Worker/view tests: schedule strip + board columns; empty state.
- R6, R8, R9, R11 → auth and hardening tests (no/wrong secret; secrets absent from body; CSP/CORS).
- R7 → fetch tests: only `state` hosts/paths; no Massive/LLM URLs.
- R10 → render/fixture test: decision fields equal published payload.
- Manual: run or simulate a publish, open Worker URL with secret, confirm schedule + board; confirm 401 without secret.

## Open questions

---

## How it works

**Produce:** `trade_researcher/desk/remote_publish.py` merges slot status into `state/schedule/YYYY-MM-DD.json` and, on `ran`, copies a scrubbed `desk.json` under `state/boards/<run_id>/` plus `boards/latest.json`. `.github/workflows/remote-desk.yml` runs `trade-researcher --slot` on weekday crons and publishes to the `state` branch.

**Serve:** Cloudflare Worker under `worker/` — `/dashboard` login (shared secret → cookie) or Bearer; loads schedule + latest board via GitHub Contents `ref=state`; renders schedule strip + command board with Massive mosaic chips. Chance/bias/action are display-only from published JSON.

## Tests

- R1 → `tests/test_remote_publish.py::test_actions_workflow_declares_denver_slots`
- R2 → `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets`
- R3 → `tests/test_remote_publish.py::test_missed_and_failed_slots_recorded_without_board`
- R4 → `worker/test/dashboard-render.test.ts`
- R5 → `worker/test/dashboard-view.test.ts` / render empty
- R6, R8, R9, R11 → `worker/test/dashboard-auth.test.ts`
- R7 → `worker/test/dashboard-fetch.test.ts`
- R10 → `worker/test/dashboard-view.test.ts`

## History

- 2026-11-21 · parked · Worker board UI paused; localhost is primary (`local-desk-first`); `worker/` not deleted
- 2026-11-21 · hotfix · 401/403 from Contents API name `CATALYST_GITHUB_STATE_TOKEN` + Contents: Read (not a bare HTTP status).
- 2026-11-21 · `.cursor/plans/archive/remote-desk-worker.md` · Worker serve (R4–R11); deployed `catalyst-desk-worker`
- 2026-11-21 · `.cursor/plans/archive/remote-desk-publish.md` · https://github.com/hadhwaryu/catalyst-desk/pull/12 · publish slice (R1–R3)
