# Trade Researcher

[![CI](https://github.com/hadhwaryu/trade-researcher/actions/workflows/ci.yml/badge.svg)](https://github.com/hadhwaryu/trade-researcher/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)

A local research desk for one person, one stock at a time. It reads consumer attention, social chatter, filings, and the market's reaction, then writes what is going on, what is being missed, and what it thinks happens next.

The judge proposes scenarios. The desk computes the **chance**, **bias**, and **action** in code from those scenarios, the sentiment board, and the stock's own history — not chosen by the model. It is a research signal, not advice.

```
$ trade-researcher NVDA,PLTR
```

## Who it's for

**For** a solo researcher or trader who wants a reproducible desk: scan what is in play, collect sources, read a short call, and keep a track record on their own machine.

**Not for** brokerage, order routing, or financial advice. Not a multi-tenant SaaS. Not a model that invents the headline percent.

## Why this design

Agents write the narrative. Code owns the number someone might act on.

```mermaid
flowchart LR
  subgraph agents [Model]
    A[Analysts]
    B[Bull / bear debate]
    J[Judge scenarios]
    A --> B --> J
  end
  subgraph code [Code]
    D[Decision math]
    Out[Chance · bias · action]
    D --> Out
  end
  J --> D
```

The model cannot set chance, bias, or action. Those come from `desk/decision.py` using the judge's scenarios, the sentiment board, and the stock's own history. Details: [decision feature](docs/features/decision.md).

## How a run works

Named tickers go straight to the desk. No tickers means a scan first; the best names get the full run.

```mermaid
flowchart LR
  CLI[trade-researcher CLI] --> Collect[collect and score]
  CLI --> Scan[scan detect and verify]
  Scan --> Collect
  Collect --> Graph[LangGraph analysts debate judge]
  Graph --> Math[decision math in code]
  Math --> Out[report.html desk.json]
  Out --> Dash[localhost dashboard]
```

1. **Collect and score** in code — parallel sources into a dossier; gaps stay gaps.
2. **Agents** — five analysts, bull/bear, then the judge (LangGraph).
3. **Decision math** — chance, bias, action in code.
4. **Write** — HTML card, `desk.json`, call log; open the localhost dashboard.

## Quick start

Python 3.11+. Only `DEEPSEEK_API_KEY` is required. Other keys add sources; names are in `.env.example`.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # names only; fill in what you use
trade-researcher --check
```

| Command | What it does |
|---|---|
| `trade-researcher NVDA,PLTR` | Full desk on those tickers |
| `trade-researcher` | Scan what is in play, then analyse the best |
| `trade-researcher --watch` | Keep scanning until stopped |
| `trade-researcher --dashboard` | Open http://127.0.0.1:8787/dashboard |
| `trade-researcher --review` | Score saved calls against later prices |
| `pip install -e ".[dev]" && pytest` | Offline test suite |

```bash
trade-researcher NVDA,PLTR
trade-researcher
trade-researcher --watch
trade-researcher --dashboard
trade-researcher --review
pip install -e ".[dev]" && pytest
```

## What you get

Each run writes under `~/.trade-researcher/reports/` (override with `TRADE_RESEARCHER_RESULTS_DIR`):

- `report.html` / `{TICKER}.html` — the research card
- `desk.json` — command-board overview for the dashboard
- `summary.md` and per-ticker markdown
- Call log for later `--review`

```bash
trade-researcher --dashboard
```

Opens the local desk at [http://127.0.0.1:8787/dashboard](http://127.0.0.1:8787/dashboard) — signal board, ticker workspace, track record. Bound to loopback only.

![Trade Researcher desk board (synthetic DEMO run)](docs/images/desk-board.png)

## Sources and keys

| Role | Env var (name only) | Required? |
|---|---|---|
| Default LLM (analysts + judge) | `DEEPSEEK_API_KEY` | Required |
| Market / news (Massive, formerly Polygon) | `MASSIVE_API_KEY` or `POLYGON_API_KEY` | Optional |
| Reddit | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | Optional |
| YouTube | `YOUTUBE_API_KEY` | Optional |
| X | `X_BEARER_TOKEN` | Optional |
| SEC EDGAR identity | `SEC_EDGAR_USER_AGENT` | Optional |
| Keyless sources | Yahoo, StockTwits, Wikipedia, Polymarket, … | None |

Missing sources are recorded as gaps on the dossier, never treated as silence. Full list: `.env.example`.

## Security and privacy

- Secrets come from the environment / local `.env` only — never committed, logged, or printed.
- Reports and caches stay on your machine under `~/.trade-researcher/`.
- The dashboard listens on `127.0.0.1` only — loopback, not a public bind.
- Vendor and model text is escaped before it goes into HTML.
- Threat model and test categories: [docs/security.md](docs/security.md).

## Docs

- [Architecture](docs/architecture.md) — modules, how a run works in depth, decisions
- [Operations](docs/operations.md) — local run book, paths, schedule, Temporal
- [Security](docs/security.md) — threat model and test categories
- [Features](docs/features/) — living specs (decision math, scan, dashboard, …)

## License

Apache 2.0. Includes code from [TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research; see `NOTICE`.
