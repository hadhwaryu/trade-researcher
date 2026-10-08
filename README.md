# Catalyst Desk

A multi-agent research desk that reads consumer attention, social chatter, hard events and the market's own reaction for a stock, then says in a few sentences what is going on, what nobody is talking about, and what it thinks happens next and by when.

Its lead angle is Chris Camillo-style social arbitrage: spot consumers turning to (or away from) a company's brands, products or app before the finance crowd notices, judge whether it is big enough to show in the numbers, and time it to the report that will.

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
   - **Consumer attention:** daily Wikipedia pageviews (120 days) of the company's article and of its brands (from Wikidata, and from the brands its business description names); the App Store top-100 free chart; and, with Reddit keys, a week of posts naming the lead brand outside the investing subreddits.
   - **Materiality:** the company profile (Massive: business, market cap, employees; Yahoo without a key) and quarterly revenue with its change on a year earlier (SEC filings), to judge whether a brand trend can move the numbers.
   - **Social:** StockTwits (about 120 messages, most-liked first), Reddit, and X if you have a key.
   - **Events:** SEC filings with each 8-K item translated, earnings date and track record, insider trades, Yahoo and Massive news, and Polymarket odds.
   - **Market reaction:** price and volume shocks, options (implied move per expiry, unusual new contracts), short interest and its trend, daily short volume, and moves against peers.
2. **Signals, in code.** A finance-attention score, a consumer score and an event score from 0 to 100, plus flags, each stating the numbers that raised it:

   | Flag | Meaning |
   |---|---|
   | `AWARENESS_GAP` | Consumer interest rising while the finance crowd is quiet and the stock has not moved: the social-arbitrage setup |
   | `CONSUMER_SURGE` | Brand pageviews well above their 90-day norm, spread over the week |
   | `CONSUMER_ONE_DAY_SPIKE` | One day of heavy interest: usually news, not a trend |
   | `TREND_BUILDING` / `TREND_FADING` | Brand interest over four weeks against the eight before |
   | `APP_CLIMBING` | The company's app climbed the App Store chart over a week |
   | `TREND_INTO_EARNINGS` | A rising or fading consumer trend with a report due within 60 days |
   | `TREND_PRICED` | The trend is already loud among traders or in the price |
   | `CONSUMER_DATA_THIN` | Too few views to read a trend |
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

3. **Agents.** Five analysts read the dossier in parallel: **Trend Spotter** (is the consumer trend real, which brand drives it, is it material to revenue, and does the market know), **Social Pulse**, **Event Scanner**, **Flow Reader**, and **Radar**, whose job is what is *not* being discussed. A bull and a bear then debate in turns, answering each other, and the **Catalyst Judge** makes the call. The call names the horizon (chosen from the catalyst), two to four scenarios with probabilities and moves, what to watch, what would prove it wrong, and the blip.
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
| StockTwits, Reddit hot posts, Yahoo, SEC, Polymarket, ApeWisdom | none | The keyless base (ApeWisdom: Reddit/4chan mention ranks and per-ticker baselines) |
| Wikipedia, Wikidata, App Store | none | Consumer attention: brand pageviews and the app chart |
| Massive (formerly Polygon.io) | `MASSIVE_API_KEY` | Company profile, news with per-ticker sentiment, peers, FINRA short interest/volume, and the report’s **Massive wire & tape** rail (stories, deals, peers). Free plan: 5 req/min; paid plans should set `MASSIVE_CALLS_PER_MINUTE=100` (see `.env.example`) |
| Reddit API | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | A week of search, scores and the top comments of the busiest threads (free "script" app at reddit.com/prefs/apps) |
| YouTube | `YOUTUBE_API_KEY` | New videos about a shortlisted ticker in the last 7 days (free YouTube Data API v3 key; ~100 searches/day) |
| X | `X_BEARER_TOKEN` | Recent cashtag posts (paid X API plan) |
| SEC identification | `SEC_EDGAR_USER_AGENT` | Your name and email, as SEC asks of automated clients |

## Usage

```bash
catalyst                           # scan: fetch what is in play everywhere, verify it, full analysis on up to 10
catalyst --deep 3                  # the same, with at most 3 full analyses
catalyst NVDA,PLTR                 # your tickers
catalyst PLTR --discover 3         # plus the 3 stocks with the most social momentum now
catalyst AMD --date 2026-09-30     # as of a past date (live-only sources are left out and say so)
catalyst NVDA --rounds 2           # longer bull/bear debate
catalyst --check                   # is every source and model answering?
catalyst --review                  # how past calls turned out two weeks later
catalyst --watch                   # run continuously: detect, cross-verify, report
catalyst --watch --once            # one watch pass, then exit
catalyst --dashboard               # Catalyst Desk localhost: latest report + all past runs
datalish                           # alias for the same dashboard
```

**Catalyst Desk** on localhost is at [http://127.0.0.1:8787/catalyst-desk](http://127.0.0.1:8787/catalyst-desk). It shows the newest `report.html` up top and every earlier run underneath — click one to open it. Leave it running in a terminal; new catalyst runs show up after a refresh. Each new report also checks the last few Catalyst calls for the same tickers and says whether price went the way those calls leaned.

## Watch mode

`catalyst` with no tickers is a one-shot scan. It fetches every detector (ApeWisdom hype spikes, StockTwits trending, Reddit hot posts, Massive movers and news, the SEC 8-K feed, Trump on Truth Social, followed X accounts, and the consumer side: apps climbing the App Store chart and brand or company Wikipedia pages read 3x their usual), cross-verifies each ticker against social, news, filings, price, options and float, and prints the triage: every find best first, with "deep run" or the reason it was passed over (already moved 10%+, only chatter, nothing backs it, beyond the --deep cap). Stocks under $5 are left out, and volume is compared with what normally trades by that time of day. A hype find (talk unusual for that stock) or a consumer find with nothing in the news or the price yet is its own verdict (HYPE / CONSUMER) and can go deep. Every find that qualifies, up to `--deep` (default 15), gets the full desk (analysts, bull/bear debate, judge) and a ranked report. The rest show under Also checked (top 5 skips on the board). Every call ends in one catalyst decision for the next two weeks, computed in code, with hype and three horizons as a second read:

- **Sentiment board.** Each source says which way it points and why: news tone, StockTwits, option bets (calls vs puts), insiders (buys vs heavy selling), short sellers (short interest rising or falling), the price trend, consumers; plus light **Statements** (Trump Truth / followed X) and **Street** (Yahoo consensus / recent rating actions). ApeWisdom, Reddit, YouTube and X say how loud, not which way. They net to a sentiment score from -100 to +100 (weighted average of sources that have data).
- **Raw two-week chance + recipe.** Starts from the stock's own history (how often it rose over 10 sessions after past weeks like this one), then moves in log-odds for the board and the judge's near-term read, held between 25% and 80%. Directional math only — evidence / gates / tape / hype do not enter. Plain **chance recipe** on the card (history → sources → desk read → raw %).
- **Usable chance + conviction.** The number to act on: raw pulled toward 50% when quality is weak (missing gates, thin evidence, Massive tape fighting the lean, pump / peaking hype). Strong tape can shave a little off the haircut. **Conviction** (0–100) is how hard to press that usable lean. Ranking uses usable extremity + conviction.
- **Decision = Bias · Action (n/3).** Bias (Up / Down / Mixed / Flat) from ~2w and ~2m horizon leans — Mixed when they fight, Flat near a coin flip. Action scores three equal gates (Chance ≥60 up / ≤40 down, Evidence ≥50, Sources ≥2 agreeing): **3/3 Setup**, **2/3 Wait**, **0–1/3 No edge**. Crowded when hype is Pump risk (timing brake only — does not flip Bias). Mixed horizons → Wait; Flat → No edge. Cards show the ✓/✗ checklist so a Wait always names the missing gate. Street / Statements / social are board inputs, not the label.
- **Hype (second read).** Platforms table, Reddit-by-sub and top threads (with links when present), velocity vs that stock's own baseline, breadth, phase (Emerging / Building / Peaking / Fading) and a short label (Building / Peaking / Thin / Pump / Quiet). Discovery ranks by hype score so unusual talk surfaces; hype can only brake Action to Crowded.
- **Three horizons.** Chance higher over the next ~2 weeks, ~2 months and ~6 months from each horizon's own base rate, using the same board + judge blend as the two-week call (the 2-week row matches the decision). Plus a short note on how the talk may evolve.
- **Massive wire & tape** (with `MASSIVE_API_KEY`). Per-ticker panel: 14-day stories with deal tags (M&A, Offering, Contract, Guidance, FDA, Rating), peers, short/float, and ✓/~ /✗ judgment vs the setup — confirmation/caution, not a second call.
- **Evidence, by catalyst type.** A filing needs the filing; a news story a company release or several outlets; social buzz breadth across platforms and many voices; a consumer trend signals that last; an earnings date a confirmed date and past reactions; a price move volume and an explanation.
- **No built-in bias.** Bull and bear get equal briefs, the judge reads their cases side by side, and starts from the stock's base rates.

Every run writes `report.html` and opens it in the browser (`CATALYST_NO_BROWSER=1` to skip): per ticker, the decision box (setup, usable/raw chance + conviction + recipes, hype read, three horizons), Street / Statements when present, Massive wire & tape, social attention, the sentiment board, what happened, the evidence checklist, a dated timeline, a 3-month price chart with the news days marked, what usually follows, and the catalyst view. Light theme is white with red brand accents (setup colors stay blue/red/green by meaning). Every call is also saved to `<results_dir>/track/calls.jsonl`; `catalyst --review` checks each one at 2, 10 and 42 sessions (hit rate by decision, hype verdict and phase, calibration per horizon, and whether the talk continued), and the report page and each scan show the summary.

See [`docs/DESK_SPEC.md`](docs/DESK_SPEC.md) for the living spec of weights, chance math, setup rules, and HTML sections.

`catalyst --watch` runs until stopped, every 5 minutes in US market hours and every 30 outside them (`--every N` to set it).

1. **Detect.** StockTwits top-15 trending; tickers in 3+ trading-subreddit hot posts; Massive's top gainers and losers (listed stocks over $2, 500K+ shares, 8%+ moves); a company's own press release, or 2+ articles from 2+ publishers, on Massive news (law-firm and calendar notices skipped); 8-Ks with market-moving items from SEC's live feed (SPACs skipped); Trump's Truth Social posts (through the trumpstruth.org archive, since Truth Social blocks direct reads), read by the quick model for the tickers or sector ETFs they concern; and, with `X_BEARER_TOKEN`, new posts from followed X accounts (`~/.catalyst-desk/x_accounts.json`, a list of handles; a default list otherwise).
2. **Cross-verify** each new ticker against every other source: the crowd, company-specific news, SEC filings, the price (today's move, relative volume, the move since it was flagged, from Massive minute bars), whale options (unusual contracts by premium), and the float.
3. **Verdict:** `EARLY` (hard source, no price reaction yet), `CONFIRMED` (hard source, reacting), `PRICED_IN` (already moved 10%+), `UNEXPLAINED_MOVE` (moving with nothing behind it), `RUMOR`, `NO_PRICE` or `NOISE`.
4. **Report.** Every verdict goes to `~/.catalyst-desk/reports/watch/<date>/alerts.md` (and `alerts.jsonl`); `EARLY`, `CONFIRMED`, `UNEXPLAINED_MOVE`, and a `RUMOR` with whale options start a full desk run in the background, at most `--max-runs` (default 10) an hour. A ticker is checked at most once every 3 hours.

Each run writes `summary.md` (the ranked table and the blips), one full report per ticker (call, computed figures, signals, data gaps, every analyst's report, the debate and the raw data), and `run.json`, under `~/.catalyst-desk/reports/`.

## Brands

The brand list comes from Wikidata and from the business description (a named brand counts only when its Wikipedia article names the company), and is cached for 30 days. Where a brand has no article of its own or the list is wrong, name the Wikipedia articles to read in `~/.catalyst-desk/brands.json` (or `CATALYST_BRANDS_FILE`):

```json
{"CROX": ["Crocs", "Heydude"], "CELH": ["Celsius Holdings", "Alani Nu"]}
```

## Limits worth knowing

- Wikipedia pageviews stand in for search interest; they miss TikTok and in-store demand, and the company's own article also draws investors. Brand pages are the cleaner read.
- The App Store chart is live only; the week-over-week rank change appears once the desk has run about a week earlier (each day's chart is saved).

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
