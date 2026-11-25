# AGENTS.md

Always-on context for any coding agent. Keep under 100 lines.

## Project

Trade Researcher is a local research tool for one person. It collects consumer, social, filing, and market data for a stock, then writes what is going on and what it thinks happens next. The judge proposes scenarios. Chance, bias, and action are computed in code.

## Stack

Python 3.11+. LangGraph for the analyst graph. Typer CLI. Stdlib HTTP server for the localhost dashboard. pytest and ruff. Package install is `pip install -e ".[dev]"`.

## Commands

Verified from this checkout:

- Install: `pip install -e ".[dev]"`
- Run: `trade-researcher NVDA` · `trade-researcher` · `trade-researcher --top 5` · `trade-researcher --watch` · `trade-researcher --dashboard` · `trade-researcher --check` · `trade-researcher --review` · `trade-researcher NVDA --temporal` · `trade-researcher --install-dashboard`
- Temporal worker (with `temporal server start-dev`): `python -m trade_researcher.temporal.worker`
- Test: `pytest`
- Test with coverage: `pytest --cov=trade_researcher --cov-fail-under=75`
- Security tests: `pytest tests/security`
- UI smoke: `pytest tests/e2e -m e2e` (needs `python -m playwright install chromium`)
- Lint: `ruff check .`
- Scans: `bandit -r trade_researcher -ll` · `pip-audit --skip-editable`
- Remote Worker tests: `cd worker && npm test`

## How work happens

- Tiny (one sentence): Agent mode, with a test, then `/ship`.
- Change: Plan mode, save the plan under `.cursor/plans/`, Build, `/ship`.
- Feature: one worktree agent: `/spec`, approve `docs/features/<feature>.md`, same agent, Plan mode from the spec, Build, `/ship`.
- "Feature that" writes the spec at `proposed` and stops. Approval is a later message. No plan, build, or pull request until then.

One change type per PR: behavior, refactor, dependencies, formatting, or docs.

## Testing policy

Tests first. Mock external services. The suite refuses the network. Never use a real key. Coverage floor is `COV_MIN` in `.github/workflows/ci.yml` (75). Raise it when coverage rises. Never lower it. Before refactoring a thin module, add characterization tests.

## Security rules

Secrets come from the environment only. Do not log, print, or commit them. Escape vendor and model text before it goes into HTML. Ticker strings used in paths go through `safe_ticker_component`. Every HTTP call has a timeout. New inputs, outputs, or secrets get a row in `docs/security.md` and a test. Ask before adding a dependency.

## Conventions

Scores and flags are computed in `desk/signals.py` and `desk/decision.py`, not by the model. A missing source is a gap, recorded on the dossier, never treated as silence. One ticker's failure is stored on the result and does not stop the batch. Reports default to `~/.trade-researcher/`.

## Never do

- Never commit secrets, API keys, or `.env`.
- Never weaken, skip, or delete a test to make it pass.
- Never change dependencies, CI, hooks, or the coverage floor without asking first.
- Never push to main directly.
- Never work around a block from `.cursor/hooks`. Ask instead.
- Never let model prose set the chance, the bias, or the action.
- Never bind the dashboard on `0.0.0.0`.

## High-risk paths

- `trade_researcher/desk/decision.py` — chance, bias, action
- `trade_researcher/desk/html_report.py` and `trade_researcher/desk/dashboard.py` — escaping and the local file server
- `trade_researcher/dataflows/net.py`, `trade_researcher/dataflows/sources/massive.py`, `trade_researcher/llm_clients/` — API keys
- `trade_researcher/dataflows/symbols.py` — `safe_ticker_component`

## Docs map

- `docs/architecture.md` — what this is, modules, debt, refactor roadmap, decisions
- `docs/features/` — one living doc per feature
- `docs/security.md` — threat model and the nine test categories
- `docs/operations.md` — not deployed; how to run it locally
- `docs/backlog.md` — what's left
- `docs/archive/` — older notes, including the original desk spec
- `.cursor/plans/` — one plan per change
