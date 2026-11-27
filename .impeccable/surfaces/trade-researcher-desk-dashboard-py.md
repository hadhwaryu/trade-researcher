---
version: 1
slug: "trade-researcher-desk-dashboard-py"
primary_target: "trade_researcher/desk/dashboard.py"
related_targets: ["trade_researcher/desk/desk_home.py","trade_researcher/desk/html_report.py"]
---

# Surface: localhost desk (board, workspace, full card)

Mode: Operate
Primary targets: `trade_researcher/desk/dashboard.py`, `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/html_report.py`
Build path: code-first (`.impeccable/config.json`)

## Audience / job

One operator scanning a saved run: pick a ticker, read the call, check kill and evidence, open the card for price story.

## Constraints

Loopback only; stdlib HTML/CSS/JS; no new UI deps or font CDN; escape model/vendor text; chance/bias/action stay code-computed; keep every existing field; Track tab restyle out of scope.

## Direction contract

THESIS: The desk makes the code call the loudest thing on screen — ticker, setup, chance/bias/action, kill — then evidence; it refuses equal-weight cards, pill chrome, and chart chrome that hides the price path.

OWN-WORLD: Paper ground (`--bg` / `--card`), ink hierarchy (`--ink` / `--ink-muted` / `--line`), semantic `--up` / `--down` / `--good` / `--gap`; call serif (`--font-call`), UI sans (`--font-ui`), mono numbers (`--font-num`); hairlines and `--radius: 2px`; brand red once on the product name only.

STORY: Operator opens the dashboard, sees the call highlighted, understands kill, then digs mosaic/scenarios/card chart without relearning the page.

FIRST VIEWPORT: Shell run list quiet left; main pane board or workspace. Workspace: ticker (serif), setup sentence, highlighted `call-metrics` row (chance / bias / action), kill line — then mosaic. Card price section: closing path with readable axes, volume under, event marks named, sentence-case caption; gap message when no history.

FORM: Desk-design Operate craft floor (mark 4+); seed key `desk-redesign-code-2026-11`; ranked #1 grounded research-desk form from PRODUCT.md brand commitments.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
