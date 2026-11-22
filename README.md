# Trade Researcher

A local research desk for one person, one stock at a time. It reads consumer attention, social chatter, filings, and the market's reaction, then writes what is going on, what is being missed, and what it thinks happens next.

The judge proposes scenarios. The desk computes the **chance**, **bias**, and **action** in code from those scenarios, the sentiment board, and the stock's own history — not chosen by the model. It is a research signal, not advice.

```
$ trade-researcher NLST,PLTR --discover 3
```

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

Collect and score run in code. Analysts, bull/bear, and the judge write the narrative. Chance, bias, and action come from decision math — not from asking the model for a final percent. Details live in the docs linked below.

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # names only; fill in what you use
trade-researcher --check
```

Python 3.11+. Only `DEEPSEEK_API_KEY` is required. Other keys add sources; the names are in `.env.example`.

```bash
trade-researcher NVDA,PLTR          # those tickers
trade-researcher                    # scan what is in play, then analyse the best
trade-researcher --watch            # keep scanning until stopped
trade-researcher --dashboard        # http://127.0.0.1:8787/trade-researcher
trade-researcher --review           # score saved calls against later prices
pip install -e ".[dev]" && pytest
```

## Docs

- [Architecture](docs/architecture.md) — modules, how a run works in depth, debt
- [Operations](docs/operations.md) — local run book, paths, schedule
- [Features](docs/features/) — living specs (decision math, scan, dashboard, …)

## License

Apache 2.0. Includes code from [TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research; see `NOTICE`.
