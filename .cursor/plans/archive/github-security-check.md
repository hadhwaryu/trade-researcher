# Plan: GitHub security check

## Goal

Implement [docs/features/github-security-check.md](../../docs/features/github-security-check.md): lock CI/Dependabot/remote-board secret gates with tests, enable GitHub Security-tab alerts when the plan allows (else document the gap), and give operators a checklist so nothing critical is missing.

## Done when

- R1 → `tests/security/test_github_security_gates.py::test_ci_security_job_runs_gitleaks_bandit_pip_audit`
- R2 → `tests/security/test_github_security_gates.py::test_dependabot_covers_pip_and_actions_weekly`
- R3 → Dependabot vulnerability alerts enabled via API when possible; else `docs/operations.md` + `docs/security.md` state the gap and the manual toggle
- R4 → Secret scanning / push protection enabled when available; else same docs state plan limitation and that CI gitleaks remains the gate
- R5 → existing `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets` stays green
- R6 → `tests/security/test_github_security_gates.py::test_remote_desk_maps_secrets_without_echo`
- R7 → existing `tests/security/test_repo_hygiene.py` stays green
- R8 → `docs/operations.md` Security checklist + one manual verification step

## Design

Two options for GitHub-native alerts:

1. **API-first** — `gh api` enable vulnerability alerts / secret scanning in the build; docs only as backup. Pros: reproducible. Cons: private personal repos often 404 without Advanced Security or admin token scopes.
2. **Contract tests + ops checklist** — pin CI/Dependabot/workflow behavior in pytest; try API once; document Security-tab toggles and plan limits. Pros: works offline in CI; no false green. Cons: one manual click may remain.

Recommendation: **(2)**. Native scanning never replaces CI gitleaks (R4).

```mermaid
flowchart TB
  PR[PR / push main] --> CI[ci.yml security job]
  CI --> GL[gitleaks]
  CI --> BD[bandit]
  CI --> PA[pip-audit]
  Dep[dependabot.yml] --> Alerts[Dependabot PRs / alerts]
  Remote[remote-desk.yml] --> Scrub[remote_publish scrub]
  Scrub --> State[state branch boards]
  Ops[docs/operations.md checklist] --> Tab[GitHub Security tab]
```

## Security

Covered by the spec. No new secrets. Threat if docs claim native scanning is on when it is not — mitigation: state plan limitation explicitly (categories 1, 2, 7). Do not widen `remote-desk.yml` `permissions`.

## Tasks

- [x] Write failing contract tests for CI security job, Dependabot weekly ecosystems, and remote-desk secret mapping / no-echo (`tests/security/test_github_security_gates.py`)
  - Check: `pytest tests/security/test_github_security_gates.py -q`
- [x] Confirm R5/R7 baselines green; extend remote scrub test only if a secret name in `_SECRET_ENV_NAMES` is missing from the workflow env map
  - Check: `pytest tests/test_remote_publish.py tests/security/test_repo_hygiene.py -q`
- [x] Implement any workflow/config fixes the new tests require (keep gitleaks/bandit/pip-audit; keep Dependabot; harden remote-desk echo gaps if found) ⚠ workflows
  - Check: `pytest tests/security/test_github_security_gates.py tests/test_remote_publish.py -q`
- [x] Attempt enabling GitHub vulnerability alerts / Dependabot security updates / secret scanning via `gh`; record outcome in plan Notes
  - Check: `gh api repos/:owner/:repo/vulnerability-alerts` succeeds, or Notes + docs state unavailable
- [x] Update `docs/operations.md` and `docs/security.md` with Security-tab checklist and plan limitations (R3, R4, R8)
  - Check: docs mention CI gitleaks gate, Dependabot, remote scrub, manual Security tab step

## Docs to update

`docs/features/github-security-check.md` (built + History at `/ship`), `docs/security.md`, `docs/operations.md`. Architecture only if a decision note is useful (optional one-liner).

## Notes

- 2026-11-21: `PUT .../vulnerability-alerts` returned 404; `security_and_analysis` PATCH with secret scanning returned 422. Expect docs to record plan/permission limits unless a later attempt with admin token succeeds.

- 2026-11-21 build: vulnerability alerts GET returns **204** (enabled). Secret scanning still disabled (private personal repo / no GHAS) — documented; CI gitleaks remains the gate. Enabling further settings via API was blocked by auto-review; ops checklist has the manual/`gh` commands. Contract tests 15 passed with remote_publish + hygiene. No workflow edits required.
