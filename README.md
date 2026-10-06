# Catalyst Desk

A multi-agent research desk that reads social chatter, hard events and the market's own reaction for a stock, then says in a few sentences what is going on, what nobody is talking about, and what it thinks happens next and by when.

```
$ catalyst NLST,PLTR --discover 3

 #  Ticker  Skew      Exp. move  P up/down  Conf.  Horizon  Primary catalyst              Flags
 1  NLST    Bearish       -1.6%      30/40     46      30d  Earnings 2026-11-05           CROWDED_BULLISH
 ...
╭─ NLST · Bearish ──────────────────────────────────────────────────────────────╮
│ NLST is up 17.9% on the $600M Micron license and the crowd is 99% bullish.     │
│ What's being missed: the same 8-K lists an unregistered equity sale, and the   │
│ CFO sold $902K in August. I think the rally cools into the 11/5 report.        │
╰────────────────────────────────────────────────────────────────────────────────╯
```

It is a research signal, not advice. The probabilities are a model's judgment on the data shown in each report.

## How it works

1. **Collect, in code.** For each ticker, side by side:
   - **Social:** StockTwits (about 120 messages, most-liked first), Reddit, and X if you have a key.
   - **Events:** SEC filings with each 8-K item translated, earnings date and track record, insider trades, Yahoo and Massive news, and Polymarket odds.
   - **Market reaction:** price and volume shocks, options (implied move per expiry, unusual new contracts), short interest and its trend, daily short volume, and moves against peers.
2. **Signals, in code.** An attention score and an event score from 0 to 100, plus flags, each stating the numbers that raised it:

   | Flag | Meaning |
   |---|---|
   | `QUIET_CATALYST` | Real events, few people talking |
   | `HYPE_WITHOUT_EVENT` | Heavy chatter, nothing behind it |
   | `CROWDED_BULLISH` / `CROWDED_BEARISH` | The crowd is nearly one-sided |
   | `SENTIMENT_TURNING` | The bullish share is shifting fast |
   | `CHATTER_ACCELERATING` | The last day's messages against the days before |
   | `CONCENTRATED_CHATTER` | A few accounts write most messages (pump risk) |
   | `PRICE_SENTIMENT_DIVERGENCE` | The crowd and the price disagree |
   | `NEWS_CROWD_DIVERGENCE` | The news tone and the crowd disagree |
   | `OPTIONS_MISPRICING_EARNINGS` | Options price more or less than the stock usually moves on earnings |
   | `CALL_HEAVY_FLOW` / `PUT_HEAVY_FLOW` | One-sided options volume |
   | `IV_ABOVE_REALIZED` | Options expect a move with no report due |
   | `OWN_MOVE_VS_PEERS` / `SECTOR_MOVE` | Company-specific move, or a group move that may spill over |
   | `SHORTS_BUILDING` / `SHORTS_COVERING` | Short interest trend over two and six weeks |
   | `SQUEEZE_FUEL` / `HEAVY_SHORT_INTEREST` | A large short position, with or without pressure against it |
   | `DILUTION_RISK` | A registration or prospectus was filed |
   | `INSIDER_CLUSTER_BUY` | Several insiders bought in the open market |

3. **Agents.** Four analysts read the dossier in parallel: **Social Pulse**, **Event Scanner**, **Flow Reader**, and **Radar**, whose job is what is *not* being discussed. A bull and a bear then debate in turns, answering each other, and the **Catalyst Judge** makes the call. The call names the horizon (chosen from the catalyst), two to four scenarios with probabilities and moves, what to watch, what would prove it wrong, and the blip.
4. **Arithmetic, in code.** The expected move, the chance of up against down, how the expected size compares with what options price, and confidence (the judge's conviction discounted by how many sources answered) are computed from the judge's scenarios, never by the model.

## Setup

```bash
git clone <this repo> && cd catalyst-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env    # then fill in your keys
catalyst --check        # tests every source and model live
```

Python 3.11+. Only `DEEPSEEK_API_KEY` is required; everything else adds data:

| Source | Key | What it adds |
|---|---|---|
| DeepSeek (default models) | `DEEPSEEK_API_KEY` | Required. Other providers: set `CATALYST_LLM_PROVIDER` and that provider's key; Anthropic and Google need `pip install -e ".[anthropic]"` or `".[google]"` |
| StockTwits, Reddit hot posts, Yahoo, SEC, Polymarket | none | The keyless base |
| Massive (formerly Polygon.io) | `MASSIVE_API_KEY` | News with per-ticker sentiment, peers, FINRA short interest and short volume. The free plan allows 5 requests a minute; set `MASSIVE_CALLS_PER_MINUTE` higher on a paid plan |
| Reddit API | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | A week of search, scores and the top comments of the busiest threads (free "script" app at reddit.com/prefs/apps) |
| X | `X_BEARER_TOKEN` | Recent cashtag posts (paid X API plan) |
| SEC identification | `SEC_EDGAR_USER_AGENT` | Your name and email, as SEC asks of automated clients |

## Usage

```bash
catalyst NVDA,PLTR                 # your tickers
catalyst PLTR --discover 3         # plus the 3 stocks with the most social momentum now
catalyst AMD --date 2026-09-30     # as of a past date (live-only sources are left out and say so)
catalyst NVDA --rounds 2           # longer bull/bear debate
catalyst --check                   # is every source and model answering?
```

Each run writes `summary.md` (the ranked table and the blips), one full report per ticker (call, computed figures, signals, data gaps, every analyst's report, the debate and the raw data), and `run.json`, under `~/.catalyst-desk/reports/`.

## Limits worth knowing

- Without Reddit keys, anonymous Reddit search returns almost nothing, so the desk reads today's 100 hot posts across the trading subreddits instead: no comments, and no week of history.
- For busy tickers, 120 StockTwits messages cover only hours, so the day-over-day chatter measure is blank; StockTwits' trending rank stands in for it.
- Options, short-interest snapshots, discovery and the peer list are live; a past-dated run leaves them out or says they are today's.
- A missing or failed source is reported as a gap, never as silence.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The suite is offline: network calls are refused, and the keyed sources and the agent graph run against simulated responses.

## License

Apache 2.0. Includes code from [TradingAgents](https://github.com/TauricResearch/TradingAgents) by Tauric Research; see `NOTICE`.
