# Plan: Remote desk Worker (slice 2 of 2)

## Goal

Finish [docs/features/remote-desk-board.md](../../docs/features/remote-desk-board.md): an authenticated Cloudflare Worker that serves today’s schedule strip plus the published command board (ticker, decision, usable chance, Massive mosaic cues) from the private `state` branch — phone/laptop anytime, no laptop localhost, no vendor keys in the browser. Also unblock and smoke the already-merged Actions produce path so API-backed scans actually publish.

## Done when

- R1–R3 (already shipped on `main`) → remain green: `pytest tests/test_remote_publish.py -q`
- **Ops gate** → after repo secrets are set, one `workflow_dispatch` of **Remote desk scan** creates `origin/state` with `schedule/…` and (on `ran`) `boards/latest.json` / `boards/<run_id>/desk.json`
- R4 → `worker/test/dashboard-render.test.ts` — authenticated HTML shows schedule strip (slot · status) + board rows with ticker, decision, usable chance, Massive cue chips when present
- R5 → `worker/test/dashboard-view.test.ts` — no successful board → empty board copy; schedule still shown when present; no invented tickers
- R6 → `worker/test/dashboard-auth.test.ts` — no/wrong secret → 401/403; body has no board/schedule fields
- R7 → `worker/test/dashboard-fetch.test.ts` — only GitHub Contents `ref=state` for `schedule/` + `boards/`; never Massive/LLM/vendor hosts
- R8 → auth/render tests — escaped text; fake env secrets never appear in HTML/JSON
- R9 → auth tests — CSP present; no `Access-Control-Allow-Origin: *`
- R10 → render/fixture test — chance/bias/action equal published `desk.json` fields (Worker does not recompute)
- R11 → auth tests — login/Bearer → session cookie; unset `CATALYST_DASHBOARD_ACCESS_SECRET` → fail closed

## Design

**Options**

1. **In-repo Cloudflare Worker (He-Man shape)** — `worker/` with wrangler + vitest; shared-secret login/Bearer → HttpOnly cookie; Contents API read of `state` (`schedule/YYYY-MM-DD.json`, `boards/latest.json` → `desk.json`); Worker renders escaped HTML for schedule + command board. Mirror He-Man Auto-Scan dashboard. No Massive/LLM on Worker.
2. **Cloudflare Pages + Access** — static site + CF Access; still needs a fetch path for private `state`; more products to operate for one operator.

**Recommend 1.** Matches the approved spec and the existing He-Man Auto-Scan dashboard.

**Board richness (locked for this PR):** first viewport = Denver schedule strip + **command board with Massive mosaic chips**. Out of this PR: click-through ticker workspace and full `report.html`.

```mermaid
flowchart LR
  You -->|set Actions secrets| GHA[Remote desk scan]
  GHA -->|catalyst --slot + vendors/LLM| Pub[remote_publish]
  Pub --> State[private state branch]
  You2[You] -->|access secret| Worker[CF Worker]
  Worker -->|Contents API ref=state| State
  Worker -->|escaped HTML| You2
```

## Security

Covered by the spec; see `docs/security.md` updates in this change.

## Tasks

- [x] 0. **Ops — Actions produce smoke (you + agent)** ⚠ — Actions secrets `MASSIVE_API_KEY` + `DEEPSEEK_API_KEY` set; Worker secrets set; deploy live. Weekend `workflow_dispatch` correctly skipped slot (no `state` yet — first board Mon Denver cron).
- [x] 1. Scaffold `worker/` (package.json, wrangler.toml, vitest) and write failing auth/hardening tests (R6, R8, R9, R11)
- [x] 2. Implement auth: login form + Bearer → HttpOnly cookie; security headers; fail closed if secret unset
- [x] 3. Write failing fetch tests (R7)
- [x] 4. Implement Contents API fetch for schedule + latest board
- [x] 5. Write failing view/render tests (R4, R5, R8, R10)
- [x] 6. Implement view model + HTML render
- [x] 7. Wire Worker routes; document secrets in `.env.example` / operations / security

## Docs to update

`docs/features/remote-desk-board.md`, `docs/architecture.md`, `docs/security.md`, `docs/operations.md`, `AGENTS.md` (Worker test command).

## Notes

- Worktree: `/Users/hadhwaryu/Desktop/Heman_Projects/Trading/catalyst-desk-remote-worker` on `feat/remote-desk-worker`.
- 2026-11-21: Worker vitest 19/19 green; `pytest tests/test_remote_publish.py` 4/4 green.
- Task 0 still blocked — set at least `MASSIVE_API_KEY` (or `POLYGON_API_KEY`) and `DEEPSEEK_API_KEY` (or chosen LLM) as GitHub Actions secrets, then `gh workflow run "Remote desk scan"`.
- Deploy Worker separately: Cloudflare secrets `CATALYST_DASHBOARD_ACCESS_SECRET` + `CATALYST_GITHUB_STATE_TOKEN`, then `cd worker && npx wrangler deploy`.
