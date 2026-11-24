# Feature: GitHub security check

- Status: built
- Risk: medium
- Key files: `tests/security/test_github_security_gates.py`, `.github/workflows/ci.yml`, `.github/workflows/remote-desk.yml`, `.github/dependabot.yml`, `docs/operations.md`, `docs/security.md`

## Problem and goal

Trade Researcher already runs gitleaks, bandit, and pip-audit in CI, Dependabot config, and pre-commit secret hooks — but GitHub’s own Security tab still has gaps (vulnerability alerts and native secret scanning were off), and the remote `state` board / Actions publish path must stay free of keys. This feature closes those gaps so secrets, critical supply-chain alerts, and board artifacts do not quietly leak or go unwatched.

## Requirements

- R1. When CI runs on a pull request or push to `main`, the security job shall keep failing the gate on gitleaks findings, bandit medium+ findings, and pip-audit vulnerabilities (existing tools; no silent skip).
- R2. When the repo’s Dependabot config is present, it shall continue to open PRs for vulnerable/outdated pip packages and GitHub Actions on a weekly schedule (existing `.github/dependabot.yml` behavior preserved or tightened, not removed).
- R3. When GitHub vulnerability alerts can be enabled for this private repo, Dependabot security alerts (and security updates if available on the plan) shall be turned on and documented in `docs/operations.md` / `docs/security.md` so the Security tab is not empty by default.
- R4. When GitHub secret scanning / push protection is available on this private repo’s plan, it shall be enabled (or the docs shall state clearly that the plan does not offer it and that CI gitleaks remains the gate); native scanning shall not replace CI gitleaks.
- R5. When `remote_publish` writes board or schedule JSON for the `state` tree, published files shall contain no values of known secret env vars (existing scrub; regression-tested).
- R6. When `.github/workflows/remote-desk.yml` runs, workflow steps shall pass vendor/LLM keys only via Actions `secrets.*` env mapping and shall not echo, print, or commit those values into logs, artifacts, or the `state` branch.
- R7. When the security hygiene suite runs, tracked files shall still fail if secret-shaped patterns or secret filenames (e.g. `.env`, private keys) are committed (`tests/security/test_repo_hygiene.py` and related).
- R8. When an operator opens the repo Security / Dependabot UI after this feature ships, `docs/operations.md` shall list the expected enabled checks and one manual verification step so “missing things” are visible without tribal knowledge.

## Out of scope

- CodeQL or rewriting the app for a full SAST program.
- A public `SECURITY.md` vulnerability-disclosure process (private single-user tool).
- Changing which Massive/LLM keys the remote scan needs — only that they stay out of git, logs, and published board JSON.
- Building the Cloudflare Worker dashboard (covered by `remote-desk-board`).
- Lowering the coverage floor or weakening existing security tests.

## Experience

No new end-user UI. Operator experience: PRs still blocked by the CI security job; GitHub Security tab shows Dependabot/secret alerts when the plan allows; remote board publish stays scrubbed; ops doc tells you what “green” looks like.

## Data and interfaces

- GitHub repo settings: vulnerability alerts / Dependabot security alerts (and secret scanning / push protection if available).
- Existing workflows: `.github/workflows/ci.yml` security job; `.github/workflows/remote-desk.yml` secret env mapping.
- Existing code: `trade_researcher/desk/remote_publish.py` scrub path; `tests/security/`.
- Docs: `docs/security.md`, `docs/operations.md` (Security tab checklist).
- No new runtime env vars for the local desk.

## Security

- No new secrets introduced by this feature. Threat: false sense of coverage if native scanning is unavailable — mitigation: docs must say so and keep CI gitleaks (categories 1, 2, 7).
- Remote board / Actions: reinforce no secret write to `state` or logs (categories 1, 2).
- Enabling GitHub alerts: read-only visibility of dependency CVEs; no widening of workflow `permissions` beyond what publish already needs (category 7).

## Verification

- R1 → assert CI workflow still invokes gitleaks, bandit, and pip-audit (contract/characterization test on `.github/workflows/ci.yml`).
- R2 → assert `.github/dependabot.yml` still declares pip + github-actions weekly updates.
- R3–R4 → ops/security doc checklist + manual: Security tab / `gh` confirms alerts (or documents plan limitation).
- R5 → `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets` (keep passing; extend if scrub list gaps).
- R6 → workflow contract test: remote-desk maps secrets via `${{ secrets.* }}` and has no `echo` of secret env names’ values.
- R7 → existing `tests/security/test_repo_hygiene.py` stays green; add coverage only if a gap is found.
- R8 → docs review in `/ship`.
- Manual: open GitHub → Security; confirm Dependabot (and secret scanning if offered); run one dry publish fixture with a fake key and confirm scrub.

## Open questions

None.

---
<!-- Filled by /ship once built. -->

## How it works

CI’s security job still fails on gitleaks, bandit (`-ll`), and pip-audit. Dependabot keeps weekly pip + Actions PRs. Contract tests pin those files and assert `remote-desk.yml` maps vendor/LLM keys only via `${{ secrets.* }}` with no echo/print of those env values. Vulnerability alerts are expected on (verify with the ops checklist / `gh api`); native secret scanning is unavailable on this private personal-repo plan, so CI gitleaks remains the gate. Operators use the Security checklist in `docs/operations.md`.

## Tests

- R1 → `tests/security/test_github_security_gates.py::test_ci_security_job_runs_gitleaks_bandit_pip_audit`
- R2 → `tests/security/test_github_security_gates.py::test_dependabot_covers_pip_and_actions_weekly`
- R3 → `docs/operations.md` Security checklist + `gh api .../vulnerability-alerts` (204)
- R4 → `docs/operations.md` / `docs/security.md` (plan limitation; CI gitleaks gate)
- R5 → `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets`
- R6 → `tests/security/test_github_security_gates.py::test_remote_desk_maps_secrets_without_echo`
- R7 → `tests/security/test_repo_hygiene.py`
- R8 → `docs/operations.md` Security checklist + manual verification step

## History

- 2026-11-21 · `.cursor/plans/archive/github-security-check.md` · contract tests + ops/security checklist; vulnerability alerts on; secret scanning documented as unavailable without GHAS.
- 2026-11-21 · follow-up · raise `COV_MIN` to 71; ban `echo "${{ secrets.* }}"` in the remote-desk contract; backlog pip-audit dep upgrades.
