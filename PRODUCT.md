# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One person: the operator running Trade Researcher locally. They screen stocks, open the localhost desk after a run, and decide what to watch or stalk next. There is no multi-user, login, or public audience.

## Product Purpose

Trade Researcher collects consumer, social, filing, and market data for a stock, then writes what is going on and what it thinks happens next. The judge proposes scenarios. Chance, bias, and action are computed in code. Success is a scannable call with visible evidence and honest gaps — not a marketing page or a trading venue.

## Positioning

A single-operator research desk: model prose proposes scenarios; arithmetic owns chance, bias, and action. A missing source is a gap on the page, never silence. One ticker’s failure does not stop a batch.

## Operating Context

CLI (`trade-researcher`, optional Temporal worker) writes reports under `~/.trade-researcher/` (or legacy `~/.catalyst-desk`). The operator opens `trade-researcher --dashboard` on `127.0.0.1` to browse runs, the command board, ticker workspace, full card (`report.html` / `{TICKER}.html`), and Track record. Light and dark tokens already exist on the report; the desk stays offline from live vendor fetches while serving.

## Capabilities and Constraints

- Stdlib HTML/CSS/JS dashboard; no React/SPA, no chart libraries, no new UI dependencies, no remote font or stylesheet CDN.
- Dashboard binds to loopback only (never `0.0.0.0`).
- Secrets from the environment only; never logged or rendered.
- Vendor and model text escaped before HTML. Ticker path segments go through `safe_ticker_component`.
- Chance, bias, and action stay code-computed; layout must not imply the model chose them.
- Presentation redesign may replace the look; it must not drop existing board/workspace/card fields or invent new scores.

## Brand Commitments

- Product name: Trade Researcher (CLI also answers to `catalyst` / `datalish` where already wired).
- Brand red appears at most once on the shell product name; ticker symbols use ink; up/down/pass/gap color is semantic.
- Voice: name the thing. No welcome copy, no explanatory subtitle under every heading.
- Visual craft floor: desk-design mark 4+ (call-first hierarchy, local serif / chrome / mono stacks, hairline structure, semantic color). Code-first Impeccable build path.

## Evidence on Hand

- Saved runs: `report.html`, `{TICKER}.html`, `desk.json`, markdown, `run.json`, `track/calls.jsonl`.
- Living specs under `docs/features/` (including `desk-visual.md`, `desk-home.md`, `dashboard-layout.md`).
- Desk-design scale and reject list in `.cursor/skills/desk-design/SKILL.md` (ship bar mark 4+).
- Do not fabricate customers, benchmarks, or hosted-product claims.

## Product Principles

1. The call is the first read; evidence supports it.
2. Code owns the decision numbers; the model owns scenario prose.
3. Gaps are explicit; density stays high; chrome stays quiet.
4. One visual system for shell and card — not two products in one window.
5. Local, private, escapable HTML — craft without new attack surface.

## Accessibility & Inclusion

Keyboard-reachable board/workspace controls; focus-visible already expected. Charts need a text fallback or accessible name when history is missing. No product-specific WCAG target beyond keeping contrast and readable type (desk-design readability bar).
