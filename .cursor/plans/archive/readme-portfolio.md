# Plan: Portfolio README (done)

## Goal

Turn `README.md` into a public / portfolio front door for Trade Researcher: clear who-it’s-for, why code owns chance/bias/action, what a run produces, diagrams, compact sources & security stance, and a sanitized screenshot — without turning the README into architecture or ops encyclopedias. Extends the living feature [docs/features/readme.md](../../docs/features/readme.md) (already `built`; add R8+).

## Done when

- R1–R7 still hold (existing `tests/test_readme.py` checks)
- R8 Who / not-for → `test_audience_and_not_for`
- R9 Why-this-design + second Mermaid (agents propose → code decides) → `test_why_design_and_decision_mermaid`
- R10 What you get (artifacts + dashboard URL) → `test_what_you_get`
- R11 Compact sources / keys table (required vs optional, names only) → `test_sources_and_keys`
- R12 Security & privacy bullets + link to `docs/security.md` → `test_security_stance`
- R13 Curated docs map (architecture, operations, security, features) → `test_docs_links` (extended)
- R14 Sanitized screenshot under `docs/images/` referenced from README → `test_screenshot_asset`
- Badges (Python / License / CI) present without badge sprawl → `test_badges`
- Manual: GitHub/local preview shows both Mermaid diagrams and the image; no secret values; dashboard URL is `http://127.0.0.1:8787/dashboard`
- Coverage floor unchanged; `pytest tests/test_readme.py` green

## Design

Two options:

1. **Expand the existing README feature** (recommended) — rewrite `README.md`, extend `tests/test_readme.py` and `docs/features/readme.md` (R8+, revise Out of scope). One PR, docs+test only. Keeps the README as the single front door.
2. **Separate marketing page** (`docs/portfolio.md` + thin README) — README stays short; portfolio lives elsewhere. Worse for GitHub visitors who only open the root README.

Recommendation: (1). Depth stays in linked docs. README gets: hero + disclaimer, audience, why-design Mermaid, run flowchart (keep/fix), quick start, commands table, what you get, sources table, security bullets, curated docs, license. Screenshot is one PNG of a **fake** desk/card (no live keys, no real account paths required in the image).

```mermaid
flowchart TB
  Hero[Hero + research-signal disclaimer]
  Audience[Who it is for / not for]
  Why[Why design Mermaid]
  Run[How a run works Mermaid]
  Start[Quick start]
  Cmds[Commands table]
  Out[What you get + screenshot]
  Keys[Sources and keys]
  Sec[Security and privacy]
  Docs[Docs map]
  Lic[License]
  Hero --> Audience --> Why --> Run --> Start --> Cmds --> Out --> Keys --> Sec --> Docs --> Lic
```

## Security

| Item | Threat | Mitigation | Category |
|---|---|---|---|
| README text naming env vars | Accidental paste of real key values | Names only; tests assert no `sk-` / long secret-shaped literals; copy from `.env.example` patterns | Secrets from env only |
| Screenshot of desk / card | Leaking personal tickers, paths, or keys from a real run | Build image from **synthetic** HTML (fake ticker e.g. `DEMO`, no `.env`); store under `docs/images/`; never capture from `~/.trade-researcher` live runs in this change | Escaping / untrusted output already handled in HTML builders; asset is static |
| Dashboard URL | Misleading bind address | Document `127.0.0.1` only; do not suggest `0.0.0.0` | Local dashboard bind |

No new runtime inputs, secrets, or external writes. No high-risk path code changes.

## Tasks

- [x] Write failing tests for portfolio sections in `tests/test_readme.py` (audience, why-design Mermaid, what-you-get + `/dashboard`, sources table cues, security + `docs/security.md`, badges, screenshot path exists, keep R1–R7)
  - Check: `pytest tests/test_readme.py -q` fails on missing new headings/cues (not on unrelated assertions)
- [x] Extend `docs/features/readme.md`: add R8–R14, update Experience / Out of scope (allow one screenshot, compact sources table, short security stance; still forbid full threat model / decision-weight tables / badge sprawl), leave status `built` with History note pending `/ship`
  - Check: file lists R8–R14 and Verification rows for the new tests
- [x] Rewrite `README.md` to the portfolio shape (hero, audience, why-design Mermaid, run Mermaid, quick start, commands **table**, what you get, sources table, security bullets, docs map including security, license; fix dashboard path to `/dashboard`; optional short TOC for long page; ≤3 badges)
  - Check: `pytest tests/test_readme.py -q` passes except screenshot assertion if image not yet added
- [x] Add sanitized screenshot: generate static HTML via existing desk/report builders with fake data (or a minimal committed SVG/PNG mock of the board), save as `docs/images/desk-board.png` (or `.svg`), reference from README; do **not** copy from a live `~/.trade-researcher` run
  - Check: `pytest tests/test_readme.py::test_screenshot_asset -q` passes; image opens locally
- [x] Confirm no secrets in README/image path strings; run readme + security hygiene smoke
  - Check: `pytest tests/test_readme.py tests/security/test_repo_hygiene.py -q`

## Docs to update

- `docs/features/readme.md` — R8–R14, Experience, Out of scope, Verification, History (at `/ship`)
- `README.md` — the deliverable
- `docs/images/` — new asset(s); note in feature History
- `docs/architecture.md`, `docs/security.md`, `docs/operations.md`, `AGENTS.md` — None unless a link path is wrong (fix link only; no encyclopedia rewrite)

## Notes

Empty at first.
