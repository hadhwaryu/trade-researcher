# Feature: README

- Status: built
- Risk: low
- Key files: `README.md`, `tests/test_readme.py`, `docs/images/desk-board.png`

## Problem and goal

The root README is the product front door for operators and for someone discovering the repo (portfolio / public share). It must say what Trade Researcher does, who it is for, why chance/bias/action are computed in code, what a run produces, how to install, and where deeper docs live — without duplicating architecture or ops encyclopedias.

## Requirements

- R1. When someone opens `README.md`, the first section shall state what Trade Researcher is (local research desk for one person), that it is a research signal not advice, and that chance, bias, and action are computed in code from judge scenarios — not chosen by the model.
- R2. When someone opens `README.md`, it shall include at least one Mermaid `flowchart` fence that shows the happy path: CLI (named tickers or scan) → collect/score → LangGraph analysts/debate/judge → decision math → report/dashboard.
- R3. When someone wants to run the desk, `README.md` shall show install (`venv`, `pip install -e .`, copy `.env.example`, `trade-researcher --check`), note Python 3.11+, and name that only `DEEPSEEK_API_KEY` is required with other keys optional via `.env.example`.
- R4. When someone wants common commands, `README.md` shall list `trade-researcher <tickers>`, bare `trade-researcher` (scan then analyse), `--watch`, `--dashboard`, `--review`, and how to run `pytest` with the dev extra.
- R5. When deeper detail is needed, `README.md` shall link to `docs/architecture.md`, `docs/operations.md`, `docs/security.md`, and `docs/features/` rather than embedding full module tables, decision math, or the full env inventory.
- R6. When the offline suite runs, a test shall fail if `README.md` lacks the required portfolio headings (who it's for, why this design, how a run works, quick start, what you get, sources and keys, security and privacy, docs, license), a Mermaid `flowchart` fence, the research-signal disclaimer, or the commands named in R4.
- R7. When the license section is present, `README.md` shall keep Apache 2.0 attribution and the TradingAgents / `NOTICE` pointer.
- R8. When someone opens `README.md`, a "Who it's for" section shall state the intended audience and what it is not for (not a broker, not financial advice, not multi-tenant SaaS).
- R9. When someone opens `README.md`, a "Why this design" section shall include a second Mermaid diagram that separates agent narrative (analysts / debate / judge scenarios) from code-computed chance, bias, and action.
- R10. When someone opens `README.md`, a "What you get" section shall name `report.html`, `desk.json`, and the localhost dashboard at `http://127.0.0.1:8787/dashboard` (never `0.0.0.0`).
- R11. When someone opens `README.md`, a "Sources and keys" section shall include a compact required-vs-optional table of env var *names* only (at least `DEEPSEEK_API_KEY` and Massive/Polygon), with no secret values.
- R12. When someone opens `README.md`, a "Security and privacy" section shall give a short local-desk stance (secrets from `.env`, reports on disk, dashboard on loopback) and link to `docs/security.md`.
- R13. When deeper detail is needed, the Docs map shall include security alongside architecture, operations, and features (see R5).
- R14. When someone opens `README.md`, it shall reference a sanitized screenshot at `docs/images/desk-board.png` (synthetic / fake data only; not captured from a live operator run).

## Out of scope

- Rewriting `docs/architecture.md`, feature specs, or operations as the primary deliverable.
- Badge sprawl (more than three badges), a separate marketing site, or full decision-weight tables.
- Full API/env encyclopedia or the full security threat model in the README (short stance + link only).
- Changing CLI behavior, install packaging, or CI beyond README structure tests and the static image asset.

## Experience

Top of file: badges (≤3) + product name + short pitch (R1). Then who it's for (R8), why this design with decision Mermaid (R9), how a run works with pipeline Mermaid (R2), quick start and commands (R3–R4), what you get plus screenshot (R10, R14), sources and keys (R11), security and privacy (R12), curated docs (R5/R13), license (R7). Tone stays plain and operator-facing; portfolio-readable without hype.

## Data and interfaces

`README.md` content, `tests/test_readme.py` reading the repo root, and static `docs/images/desk-board.png`. No new env vars, secrets, or runtime outputs.

## Security

Documentation and static assets only. No new inputs, secrets, or external writes. Env var *names* only. Screenshot must be synthetic (fake ticker such as `DEMO`); do not copy from `~/.trade-researcher` live runs.

## Verification

- Unit: `tests/test_readme.py` covers R1–R14 (headings, Mermaid fences, disclaimer, commands, docs links including security, badges, screenshot path + file exists, license/NOTICE).
- Manual: open `README.md` on GitHub (or local preview); both Mermaid diagrams and the image render; first screen answers what / who / why / how to run.

## Open questions

None.

---
<!-- Filled by /ship once built. -->

## How it works

`README.md` is the portfolio front door: pitch and code-owns-decision disclaimer, audience, why-design Mermaid, run flowchart, quick start/commands, artifacts + screenshot, compact sources table, security stance, curated docs, and license. `tests/test_readme.py` asserts required headings, Mermaid content, commands, doc links (including security), badges, and the screenshot asset.

## Tests

- R1 → `tests/test_readme.py::test_pitch_and_code_decision_disclaimer`
- R2 → `tests/test_readme.py::test_mermaid_run_flowchart`
- R3 → `tests/test_readme.py::test_install_and_required_key`
- R4 → `tests/test_readme.py::test_common_commands`
- R5 / R13 → `tests/test_readme.py::test_docs_links`
- R6 → `tests/test_readme.py::test_required_sections` (plus the checks above)
- R7 → `tests/test_readme.py::test_license_and_notice`
- R8 → `tests/test_readme.py::test_audience_and_not_for`
- R9 → `tests/test_readme.py::test_why_design_and_decision_mermaid`
- R10 → `tests/test_readme.py::test_what_you_get`
- R11 → `tests/test_readme.py::test_sources_and_keys`
- R12 → `tests/test_readme.py::test_security_stance`
- R14 → `tests/test_readme.py::test_screenshot_asset`
- Badges → `tests/test_readme.py::test_badges`

## History

- 2026-11-21 · plan `.cursor/plans/archive/readme.md` · [PR #13](https://github.com/hadhwaryu/catalyst-desk/pull/13)
- 2026-11-27 · portfolio front door (R8–R14): audience, why-design Mermaid, artifacts + sanitized screenshot, sources table, security stance, badges · plan `.cursor/plans/archive/readme-portfolio.md` · [PR #54](https://github.com/hadhwaryu/trade-researcher/pull/54)
