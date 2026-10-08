# Catalyst Desk

A local research desk for one stock at a time. It reads consumer attention, social chatter, filings, and the market's reaction, then writes what is going on, what is being missed, and what it thinks happens next.

The judge proposes scenarios. The desk computes the chance, the bias, and the action in code from those scenarios, the sentiment board, and the stock's own history. It is a research signal, not advice.

```
$ catalyst NLST,PLTR --discover 3
```

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # names only; fill in what you use
catalyst --check
```

Python 3.11+. Only `DEEPSEEK_API_KEY` is required. Other keys add sources; the names are in `.env.example`.

```bash
catalyst NVDA,PLTR          # those tickers
catalyst                    # scan what is in play, then analyse the best
catalyst --watch            # keep scanning until stopped
catalyst --dashboard        # http://127.0.0.1:8787/catalyst-desk
catalyst --review           # score saved calls against later prices
pip install -e ".[dev]" && pytest
```

How a run works, the decision math, and what each source can and cannot see are in [docs/architecture.md](docs/architecture.md) and [docs/features/](docs/features/).

## License

Apache 2.0. Includes code from [TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research; see `NOTICE`.
