## What
<!-- One or two sentences. -->

Spec: docs/features/<feature>.md (if any)
Plan: .cursor/plans/archive/<name>.md (if any)

Requirement → test:
<!-- R1 → test name … (from /ship) -->

## Risk tier
<!-- Pick one. Check Bugbot's risk score too. -->
- [ ] Low: docs, tests, small refactors. Merge on green checks + Bugbot summary.
- [ ] Medium: core logic. Read the diff of changed logic files.
- [ ] High: touches a high-risk path below. Full human review.

High-risk paths for this repo:
- `catalyst_desk/desk/decision.py` (chance, bias, action)
- `catalyst_desk/desk/html_report.py` and `catalyst_desk/desk/dashboard.py` (escaping, local file server)
- `catalyst_desk/dataflows/net.py`, `catalyst_desk/dataflows/sources/massive.py`, `catalyst_desk/llm_clients/` (API keys)
- `catalyst_desk/dataflows/symbols.py` (`safe_ticker_component`)

## Tests
- [ ] Full suite passes; coverage floor not lowered
- [ ] New/updated tests:
- [ ] Security tests added or updated (docs/security.md category):
- [ ] UI tests for user-facing changes (web apps):

## Security
- [ ] No secrets in code, logs, messages, responses, or test fixtures
- [ ] New untrusted inputs validated; output escaped where rendered
- [ ] New network calls have timeouts; retries bounded
- [ ] New dependencies confirmed real and pinned

## Release
- [ ] New env vars/secrets added to .env.example (or none). This app is not deployed, so there are no GitHub environments.
- [ ] Data migrations work with the previous version still running (or none)

## Change type
- [ ] One type only: behavior · refactor · dependencies · formatting · docs

## Docs updated
- [ ] As listed in the plan's "Docs to update"
