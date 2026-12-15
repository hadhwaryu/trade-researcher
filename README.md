# Trade Researcher

![Trade Researcher](docs/portfolio-banner.svg)

**Run a local research desk for one person.** Give it a ticker or scan for candidates. Analysts weigh consumer activity, social posts, filings and market data. The judge proposes scenarios. Chance, bias and action are computed in code, not chosen by the model. The result is a research signal, not advice.

[Quick start](#quick-start) · [What you get](#what-you-get) · [How a run works](#how-a-run-works)

[![CI](https://github.com/hadhwaryu/trade-researcher/actions/workflows/ci.yml/badge.svg)](https://github.com/hadhwaryu/trade-researcher/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)

## Who it's for

**For** a solo researcher who wants a reproducible desk on their own machine: scan what is in play, read the call, keep a track record.

**Not for** brokerage, order routing, or financial advice. Not multi-tenant SaaS. Not a model that invents the headline percent.

## What you get

The call first — chance · bias · action on a localhost board. Synthetic DEMO below (not a live run).

<details open>
<summary>Preview the desk board with synthetic data</summary>

![Trade Researcher desk board (synthetic DEMO run)](docs/images/desk-board.png)

</details>

By default, saved reports appear under `~/.trade-researcher/reports/`:

- `report.html` / `{TICKER}.html` — the research card
- `desk.json` — command-board overview
- `summary.md` and per-ticker markdown
- Call log for later `--review`

The [quick start](#quick-start) shows how to open one report or browse saved runs on the local dashboard.

## Why this design

Agents write the story. Code owns the number.

<details open>
<summary>See how the desk turns scenarios into a report</summary>

```mermaid
flowchart TD
  CLI[trade-researcher CLI] --> Collect[collect and score]
  CLI --> Scan[scan detect and verify]
  Scan --> Collect
  Collect --> Graph
  subgraph agents [Model]
    Graph[LangGraph analysts debate]
    J[Judge scenarios]
    Graph --> J
  end
  subgraph code [Code]
    D[decision math]
    Out[Chance · bias · action]
    D --> Out
  end
  J --> D
  Out --> Report[report.html desk.json]
  Report --> Dash[localhost dashboard]

    classDef input fill:#dbeafe,stroke:#2563eb,color:#172554
    class CLI input
    classDef process fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class Collect,Graph,J,D process
    classDef result fill:#f3e8ff,stroke:#7e22ce,color:#3b0764
    class Out,Report,Dash result
```

</details>

Chance, bias, and action come from [`desk/decision.py`](trade_researcher/desk/decision.py) — judge scenarios, sentiment board, the stock's own history. Details: [decision feature](docs/features/decision.md).

## How a run works

Named tickers go straight to the desk. No tickers means a scan first; the best names get the full run.

1. **Collect and score** in code — parallel sources into a dossier; gaps stay gaps.
2. **Agents** — five analysts, bull/bear, then the judge (LangGraph).
3. **Decision math** — chance, bias, action in code.
4. **Write** — save the HTML card, `desk.json` and call log. The CLI opens the report page by default.

## Quick start

From the repository root, use Python 3.11+ and a shell such as Bash or Zsh.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

**Check the sources.** For the default provider, only `DEEPSEEK_API_KEY` is required. See [Sources and keys](#sources-and-keys) for optional feeds. If you need a new local settings file, run `cp -n .env.example .env` and fill in the key before continuing.

The following check makes live requests to data sources and models. Provider charges may apply.

```bash
trade-researcher --check
```

Look for **Every configured source answered.** An optional source marked `off` can stay off. If a row says `failed`, read its **Detail** column, correct the reported issue and repeat the check.

**Research one ticker.**

```bash
trade-researcher NVDA
```

When the run finishes, look for **Report page** in the terminal. If the browser doesn’t open, use that path to open `report.html` directly. The file remains available after the command exits.

**Browse saved runs.** Start the dashboard separately and visit [the local board](http://127.0.0.1:8787/dashboard) while the server is running.

```bash
trade-researcher --dashboard
```

**Also** (scan, watch, review, tests):

```bash
trade-researcher
trade-researcher --watch
trade-researcher --review
pip install -e ".[dev]" && pytest
```

Bare `trade-researcher` scans what is in play, then analyses the best. Full command map: [operations](docs/operations.md).

## Sources and keys

| Role | Env var (name only) | Required? |
|---|---|---|
| Default LLM (analysts + judge) | `DEEPSEEK_API_KEY` | Required |
| Market / news (Massive) | `MASSIVE_API_KEY` or `POLYGON_API_KEY` | Optional |

Other optional sources (Reddit, YouTube, X, SEC identity) and keyless feeds (Yahoo, StockTwits, Wikipedia, …) are named in `.env.example`. Missing sources are gaps on the dossier — never silence.

## Security and privacy

- Secrets from the environment / local `.env` only — never committed, logged, or printed.
- Reports stay on your machine under `~/.trade-researcher/`.
- Dashboard on `127.0.0.1` only — loopback, not a public bind.
- Vendor and model text escaped before HTML.
- Threat model: [docs/security.md](docs/security.md).

## Deployment boundary

The remote publisher requires a separate private state repository. See [operational state storage](docs/state-storage.md) for configuration and migration. A branch in a public repository is public; the code license does not cover vendor data.

The localhost dashboard is a personal research tool, not a multi-tenant service. Do not publish operational state branches, real research reports, credentials or vendor data without reviewing redistribution rights. Remote deployment requires a separate security review.

## Docs

- [Architecture](docs/architecture.md) — modules, depth, decisions
- [Operations](docs/operations.md) — run book, paths, schedule
- [Security](docs/security.md) — threat model and test categories
- [Features](docs/features/) — living specs

## License

Apache 2.0. Includes code from [TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research; see [NOTICE](NOTICE).
