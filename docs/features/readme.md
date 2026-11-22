# Feature: README

- Status: built
- Risk: low
- Key files: `README.md`, `tests/test_readme.py`

## Problem and goal

The root README is a thin install note. A returning operator or GitHub visitor cannot tell what Trade Researcher does, how a run flows, or that chance/bias/action are computed in code. This feature makes the README the product front door: clear pitch, one run diagram, quickstart, and links into the living docs — without duplicating architecture or ops encyclopedias.

## Requirements

- R1. When someone opens `README.md`, the first section shall state what Trade Researcher is (local research desk for one person), that it is a research signal not advice, and that chance, bias, and action are computed in code from judge scenarios — not chosen by the model.
- R2. When someone opens `README.md`, it shall include at least one Mermaid `flowchart` fence that shows the happy path: CLI (named tickers or scan) → collect/score → LangGraph analysts/debate/judge → decision math → report/dashboard.
- R3. When someone wants to run the desk, `README.md` shall show install (`venv`, `pip install -e .`, copy `.env.example`, `trade-researcher --check`), note Python 3.11+, and name that only `DEEPSEEK_API_KEY` is required with other keys optional via `.env.example`.
- R4. When someone wants common commands, `README.md` shall list `trade-researcher <tickers>`, bare `trade-researcher` (scan then analyse), `--watch`, `--dashboard`, `--review`, and how to run `pytest` with the dev extra.
- R5. When deeper detail is needed, `README.md` shall link to `docs/architecture.md`, `docs/operations.md`, and `docs/features/` rather than embedding full module tables, decision math, or the env inventory.
- R6. When the offline suite runs, a test shall fail if `README.md` lacks the required headings/sections (what it is, how a run works, run/install, license), a Mermaid `flowchart` fence, the research-signal disclaimer, or the commands named in R4.
- R7. When the license section is present, `README.md` shall keep Apache 2.0 attribution and the TradingAgents / `NOTICE` pointer.

## Out of scope

- Rewriting `docs/architecture.md`, feature specs, or operations as the primary deliverable.
- Screenshots, badges sprawl, marketing landing copy, or a separate docs site.
- Full API/env encyclopedia, decision-weight tables, or security threat model in the README.
- Changing CLI behavior, install packaging, or CI beyond a README structure test.

## Experience

Top of file: product name + short pitch (R1). Then a "How a run works" section with one Mermaid diagram (R2). Then "Run" with install and commands (R3–R4). Then "Docs" links (R5). End with License (R7). Tone matches the rest of the repo: plain, operator-facing, no hype.

## Data and interfaces

Only `README.md` content and a new offline test under `tests/` that reads the file from the repo root. No new env vars, secrets, or runtime outputs.

## Security

None: documentation and a static file-structure test. No new inputs, secrets, or external writes. The README must not invent or paste secret values; it may name env var *names* only (already the pattern).

## Verification

- Unit: `tests/test_readme.py` (or equivalent) covers R1–R7 structure checks (headings, Mermaid flowchart, disclaimer phrases, required command strings, license/NOTICE).
- Manual: open `README.md` on GitHub (or local preview) and confirm the Mermaid diagram renders and the first screen answers what / how / how to run.

## Open questions

None.

---
<!-- Filled by /ship once built. -->

## How it works

`README.md` is the product front door: pitch and code-owns-decision disclaimer, one Mermaid run flowchart, install/commands, links into architecture/operations/features, and license. `tests/test_readme.py` reads the file from the repo root and asserts required headings, Mermaid content, disclaimer phrases, commands, doc links, and license/NOTICE.

## Tests

- R1 → `tests/test_readme.py::test_pitch_and_code_decision_disclaimer`
- R2 → `tests/test_readme.py::test_mermaid_run_flowchart`
- R3 → `tests/test_readme.py::test_install_and_required_key`
- R4 → `tests/test_readme.py::test_common_commands`
- R5 → `tests/test_readme.py::test_docs_links`
- R6 → `tests/test_readme.py::test_required_sections` (plus the checks above)
- R7 → `tests/test_readme.py::test_license_and_notice`

## History

- 2026-11-21 · plan `.cursor/plans/archive/readme.md` · [PR #13](https://github.com/hadhwaryu/catalyst-desk/pull/13)
