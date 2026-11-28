# Architecture

_Last updated: 2026-11-21_

## What this is

Trade Researcher is a local research tool for one person screening stocks. For each ticker it collects consumer attention, social chatter, filings, and the market's reaction, then writes a short call: what is going on, what is being missed, and what it thinks happens next. The call is a research signal, not advice. Scenario text comes from a model; the chance, bias, and action are computed in code.

## How it works

A run starts at `trade-researcher` (`trade_researcher/cli.py`). Named tickers go through `desk/runner.py`. No tickers means a scan: `watch/loop.py` detects names, `watch/verify.py` cross-checks them, and the best few get the full desk.

```mermaid
flowchart LR
  CLI[trade-researcher CLI] --> Collect[signals.collect]
  CLI --> Scan[watch detect and verify]
  Scan --> Collect
  Collect --> Flags[compute_signals]
  Flags --> Graph[LangGraph analysts, bull, bear, judge]
  Graph --> Math[decision.decide]
  Math --> HTML[report.html desk.json calls.jsonl]
  HTML --> Dash[localhost command board + workspace]
```

1. **Collect, in code.** `desk/signals.py` `collect()` fetches every source in parallel and builds a `Dossier`. A missing source is a gap, not silence.
2. **Score, in code.** `compute_signals()` writes finance-attention, consumer, and event scores (0–100) plus flags such as `AWARENESS_GAP` and `CROWDED_BULLISH`.
3. **Agents.** `desk/runner.py` `build_graph()` runs five analysts in parallel on the quick model (Trend Spotter, Social Pulse, Event Scanner, Flow Reader, Radar), then a bull and a bear debate, then the judge on the deep model. The judge is sampled (`judge_samples`, default 2) and averaged in `desk/schemas.py`.
4. **Arithmetic, in code.** `desk/decision.py` turns the judge's scenarios plus the sentiment board into raw chance, usable chance, bias (Up / Down / Mixed / Flat), and action (Setup / Wait / No edge, or Crowded when hype is pump risk). Weights and gates are also written in `docs/features/decision.md`. The older copy is `docs/archive/DESK_SPEC.md`.
5. **Write.** `desk/html_report.py` and `desk/report.py` write `report.html`, `summary.md`, `{TICKER}.html`, per-ticker markdown, and `run.json` under `~/.catalyst-desk/reports/` (override `CATALYST_RESULTS_DIR`). `{TICKER}.html` is that name's full card. A name with no decision gets a short page instead. The Markdown leads with the code decision and how often that label was right; analyst notes are an appendix (`docs/features/one-decision-report.md`). `desk/desk_home.py` also writes `desk.json` (command-board overview, mosaic cues, scenarios, suggestions). `desk/track.py` appends the call to `track/calls.jsonl`. `catalyst --dashboard` (alias `datalish`) opens the command board for the newest run at `http://127.0.0.1:8787/catalyst-desk` (today’s Denver schedule strip, ticker workspace on click; full card via `report.html`). The Cloudflare Worker board is parked; localhost is primary.
5. **Write.** `desk/html_report.py` and `desk/report.py` write `report.html`, `summary.md`, per-ticker markdown, and `run.json` directly under `~/.trade-researcher/reports/` (override `TRADE_RESEARCHER_RESULTS_DIR`, or `CATALYST_RESULTS_DIR` when the new name is unset). A run saved earlier under `reports/catalyst/` still opens. The Markdown leads with the code decision and how often that label was right; analyst notes are an appendix (`docs/features/one-decision-report.md`). `desk/desk_home.py` also writes `desk.json` (command-board overview, mosaic cues, scenarios, suggestions). `desk/track.py` appends the call to `track/calls.jsonl`. `trade-researcher --dashboard` (alias `datalish`) opens the command board for every saved run at `http://127.0.0.1:8787/dashboard` (today’s Denver schedule strip, ticker workspace on click; Full detail / `/detail` for the reports tree; full card via `report.html`). The Cloudflare Worker board is parked; localhost is primary.

## Modules

| Path | Responsibility |
|---|---|
| `trade_researcher/cli.py` | Commands: analyze, scan, `--watch`, `--check`, `--review`, `--dashboard` |
| `trade_researcher/default_config.py` | Defaults and `CATALYST_*` env overrides |
| `trade_researcher/desk/signals.py` | Dossier collection and flag scoring |
| `trade_researcher/desk/provenance.py` | Source ids, fetch status (`ok`/`empty`/`unavailable`/`not_read`), `run_settings` |
| `trade_researcher/desk/runner.py` | LangGraph and batch runs |
| `trade_researcher/desk/agents.py` | Analyst, bull, bear, and judge prompts |
| `trade_researcher/desk/decision.py` | Sentiment board, chance, bias, action |
| `trade_researcher/desk/hype.py` | Platform table, phase, pump vs building |
| `trade_researcher/desk/outlook.py` | Plain-language brief and evidence checklist |
| `trade_researcher/desk/html_report.py` | The HTML card and the per-ticker page |
| `trade_researcher/desk/desk_home.py` | `desk.json` builders and command-board / ticker-workspace HTML |
| `trade_researcher/desk/watchlist.py` | Personal watchlist file load and batch merge |
| `trade_researcher/desk/dashboard.py` | Localhost desk shell (stdlib HTTP server; board + workspace from `desk.json`; Telegram tab) |
| `trade_researcher/desk/telegram.py` | One-way Telegram brief format, config status, `sendMessage` |
| `trade_researcher/desk/dashboard.py` | Localhost desk shell (stdlib HTTP server; board + workspace from `desk.json`; `POST /api/report-ask`) |
| `trade_researcher/desk/report_ask.py` | Allowlisted run-file context + quick LLM answer for the Ask panel |
| `trade_researcher/desk/track.py` | Saved calls and later scorecard |
| `trade_researcher/dataflows/sources/` | Consumer, social, hype, events, Massive, price/options, Street |
| `trade_researcher/dataflows/vendors/` | Yahoo, SEC EDGAR, Reddit, Polymarket HTTP |
| `trade_researcher/llm_clients/` | Provider clients (DeepSeek default; OpenAI-compatible, Anthropic, Google, Bedrock) |
| `trade_researcher/watch/` | Continuous and one-shot detection, cross-check, triage |
| `tests/` | Offline suite; network calls are refused |

## External services

| Service | Used for | Env vars (names only) |
|---|---|---|
| DeepSeek (default models) | Analysts, debate, judge | `DEEPSEEK_API_KEY` |
| Other LLM providers | Same roles when `CATALYST_LLM_PROVIDER` is set | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `AZURE_OPENAI_API_KEY`, `XAI_API_KEY`, `DASHSCOPE_API_KEY`, `ZHIPU_API_KEY`, `MINIMAX_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `MOONSHOT_API_KEY`, `GROQ_API_KEY`, `NVIDIA_API_KEY`, `OPENAI_COMPATIBLE_API_KEY`; Bedrock uses the AWS credential chain (`AWS_BEARER_TOKEN_BEDROCK`, `AWS_REGION`) |
| Massive (formerly Polygon) | Profile, news sentiment, peers, short interest/volume, wire rail, earnings calendar | `MASSIVE_API_KEY` or `POLYGON_API_KEY`, `MASSIVE_CALLS_PER_MINUTE` |
| Reddit API | Week of search, scores, comment threads (required for Reddit; public RSS is retired) | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` |
| YouTube Data API | New videos in the last 7 days | `YOUTUBE_API_KEY` |
| X | Recent cashtag posts and followed accounts | `X_BEARER_TOKEN` |
| SEC EDGAR | Filings, revenue; client identification | `SEC_EDGAR_USER_AGENT` |
| StockTwits, Yahoo (prices/news/Street via yfinance), Wikipedia, Wikidata, App Store, Polymarket, ApeWisdom, Truth Social archive | Keyless sources | none |
| Local paths | Reports, cache, brand-page overrides | `CATALYST_RESULTS_DIR`, `CATALYST_CACHE_DIR`, `CATALYST_BRANDS_FILE` |
| Telegram Bot API | Optional one-way desk brief from the Telegram tab | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |

Model choice and timeouts are `CATALYST_LLM_PROVIDER`, `CATALYST_QUICK_THINK_LLM`, `CATALYST_DEEP_THINK_LLM`, `CATALYST_LLM_TIMEOUT`, and the other `CATALYST_*` keys in `default_config.py`.

## Tech debt (highest risk first)

| Item | Where | Risk | Notes |
|---|---|---|---|
| Chance math, gates, and the HTML card can drift from each other and from `docs/features/decision.md` | `desk/decision.py`, `desk/html_report.py`, `docs/features/decision.md` | High | Nothing checks that the three still match. |
| Past-dated runs drop live-only sources | `dataflows/date_window.py`, options and discovery | Low | Options, short-interest snapshots, discovery, and the peer list are today-only. A blank block means "not read," not "nothing unusual." |

## Refactor roadmap

No code moves in this list. Each step is its own Plan → Build → /ship, and none of them change what a report says.

1. Pin the CLI date checks and the `--every` override with characterization tests (backlog). Coverage on `cli.py` is thin.
2. Split `desk/html_report.py` into the card, the Massive rail, and the page shell. Same HTML. Tests in `tests/test_outlook.py` and `tests/test_catalyst_massive.py` already lock the text.
3. Split `desk/decision.py` into the sentiment board and the chance/gates math. `tests/test_outlook.py` and `tests/test_street.py` lock the numbers.
4. Replace the remaining `urllib.request.urlopen` Reddit fetch with `requests`, which the rest of the vendors already use. The URL stays `https://www.reddit.com`.

## Decisions

- 2026-11-27 · Desk redesign (code-first): shared `desk_css` call-highlight + ticker-as-heading workspace; clearer `price_chart` legend/marks; look replaced without new UI deps. Spec: `docs/features/desk-redesign.md`. Plan: `.cursor/plans/archive/desk-redesign.md`.

Confirmed 2026-10-08; desk home added 2026-11-21; interactive desk 2026-11-21; desk visual 2026-11-21; auto-scan top-N 2026-11-21; one-decision report 2026-11-21; renamed Trade Researcher 2026-11-21.

- 2026-11-27 · Report call-first card: full card is one story surface (no Go/No splash); lead is setup → mono metrics → kill → Related; outline Call/Why/Watch labels dropped; dense drawers start collapsed; chapter spy shared on `{TICKER}.html` · Presentation only; board/workspace unchanged · Spec: `docs/features/report-call-first.md`.
- 2026-11-24 · Telegram desk brief: format board rows into a compact message; dashboard Telegram tab shows config booleans + preview; POST send via Bot API (`requests`, timeout, 4096 clamp) · Alternative: auto-send after every scan / inbound commands (deferred) · Spec: `docs/features/telegram-desk-brief.md`.
- 2026-11-25 · Chrome desk embed fill: ticker iframe uses `desk-embed` flex height (not the 150px bare-iframe default); `?embed=1` marks `html.embed` and lifts `main` / `.card-story` max-width (serve-time rewrite for stamped cards) · Alternative: `min-height: 62vh` only · Hotfix on `fix/desk-embed-iframe-height`.
- 2026-11-25 · Report ask: ticker pane gets an Ask strip; `POST /api/report-ask` answers from allowlisted run files via the quick LLM (default DeepSeek); no vendor refetch; chance/bias/action unchanged · Alternative: free-web agent or desk.json-only context · Spec: `docs/features/report-ask.md`.
- 2026-11-24 · Temporal Phase 1: durable `DeskRunWorkflow` (collect → LangGraph → write) + `SlotScanWorkflow` / Denver schedule specs + watch handoff; LangGraph and chance/bias/action stay inside activities; old try/catch kept under `HUMAN TEMPORAL:` comments · Spec: `docs/features/temporal-desk-orchestration.md`.
- 2026-11-24 · Full brief card: board ticker click iframes `{TICKER}.html` (detail fallback if missing); batch pick opens full card; card shows Watch, blip/near, Bull/Bear, code signals, Radar — all escaped · Alternative: duplicate brief fields into `desk.json` · Plan: `.cursor/plans/archive/full-brief-card.md`.
- 2026-11-24 · Desk researcher UX: top **Runs | Track record** tabs; board primary Bias/Action/Gaps; bullet workspace; Track scorecard from `calls.jsonl` with `track/followed.json` marks; full card point-form sections · Dashboard still never fetches prices/vendors (Track shows Waiting for outcomes) · Spec: `docs/features/desk-researcher-ux.md`.
- 2026-11-24 · Honest card: each collect attaches source ids and fetch status; `run.json` is `{run_settings, tickers}` (legacy list still loads); full card shows a provenance strip and Sources appendix; scenarios carry optional `drivers`. Chance/bias/action formulas unchanged. Spec: `docs/features/honest-card.md`.
- 2026-11-24 · The import package is `trade_researcher`. New runs are written directly under the reports directory, and the localhost page lists those plus any run still under `reports/catalyst/`. `TRADE_RESEARCHER_*` wins over `CATALYST_*`. Plan: `.cursor/plans/drop-catalyst-desk-name.md`.
- 2026-11-21 · The product name is Trade Researcher and the command is `trade-researcher` plus the ticker. `catalyst` still starts the same program. A new data folder is `~/.trade-researcher`; an existing `~/.catalyst-desk` is kept when the new folder is absent. `CATALYST_*` settings stayed, and the package was still `catalyst_desk`. Plan: `.cursor/plans/rename-trade-researcher.md`.

- 2026-11-21 · One decision on the Markdown: `summary.md` and each ticker file lead with bias · action, usable chance, failed gates, and the two-week target. Edge is not a rank on those files. A disagreement sentence names the usable chance when the judge's near-term direction points the other way. Past-call hit rates by label sit on the summary. `report.html` and the chance math stay as they are. Spec: `docs/features/one-decision-report.md`.
Confirmed 2026-10-08; desk home added 2026-11-21; interactive desk 2026-11-21; desk visual 2026-11-21; auto-scan top-N 2026-11-21; report story visual 2026-11-21; honest brief 2026-11-21.

- 2026-11-21 · Multi-stock report: each saved run writes `{TICKER}.html`, the same full card as `report.html`, and the board ticker cell links to it. A name with no decision gets a short page and no invented chance. Alternative: a model-written comparison of the set. Spec: `docs/features/multi-stock-report.md`.
- 2026-11-21 · Honest brief: an article explains a move, and can vote News, only when the title names the company, is within 7 days, and the tone matches the move. The setup line shows the scenario percents already computed. Insider sales carry their dates and prices. Thin or no hype does not say the hype is building. A failed general-news feed is a gap in the brief. The chance formula is unchanged. Alternative: recompute the stored net tone inside the Massive fetch. Plan: `.cursor/plans/archive/honest-brief.md`.
- 2026-11-21 · Report story visual: the full card leads with call, chance · bias · action, and the kill line; sticky chapters highlight the open card; Street, evidence, and timeline collapse · Presentation only; board and workspace unchanged · Alternative: restyle the whole shell. Spec: `docs/features/report-story-visual.md`.
- 2026-11-21 · Auto-scan top-N: no-ticker / `--slot` deep-run cap defaults to 5; `--top N` is the flag (`--deep` alias) · Multi-source triage unchanged; empty/short results do not invent tickers · Alternative: keep default 15 or Massive-only ranking. Spec: `docs/features/auto-scan-top-n.md`.
- 2026-11-21 · Desk visual: shell, board/workspace, and full card share one token block (`desk_css.py`) — serif call / mono numbers, semantic up/down/gap, radius 2px; workspace leads with call then kill · Presentation only; chance/bias/action unchanged · Alternative: separate themes per surface. Spec: `docs/features/desk-visual.md`.
- 2026-11-21 · Interactive desk: command board (overview + Massive mosaic chips) and ticker workspace (judgment, mosaic, scenario bars + gate marks, suggestions from frozen fields) · Stdlib HTML/CSS only; still no live Massive from the dashboard · Alternative: SPA + chart library. Spec: `docs/features/interactive-desk.md`.
- 2026-11-21 · Remote desk: GitHub Actions weekday slots publish schedule + `desk.json` to a private `state` branch; authenticated Cloudflare Worker (`worker/`) serves schedule strip + command board from Contents API only · Spec: `docs/features/remote-desk-board.md`.
- 2026-11-21 · Massive board enrichment (rel volume, 5D/20D, Massive earnings date, trigger badge, watchlist, detail strip) is written into `desk.json` at report time · Dashboard still never calls Massive · Absolute returns, not vs-peers, on the board · Spec: `docs/features/massive-board-enrichment.md`.
- 2026-11-21 · Dashboard home is a signal board from saved `desk.json`, not the report iframe · Dashboard stays a file server with no live vendors; older runs without `desk.json` fall back to the iframe · Alternative: enrich only `report.html` and keep the iframe as home. Spec: `docs/features/desk-home.md`.
- 2026-10-08 · Probabilities are computed in code from the judge's scenarios, the sentiment board, and the stock's own similar-week history · So a model cannot invent the headline chance · Alternative: ask the judge for the final percent. The code path is `decision.py` and `schemas.derive`.
- 2026-10-08 · The News row uses Massive `net_tone` when that source rated articles · If Massive has no articles, Yahoo headlines occupy the row at strength 0 and do not invent a direction · Alternative: drop News entirely without a Massive key, or score Yahoo headlines with a lexicon.
- 2026-10-08 · Default models are DeepSeek: `deepseek-flash` for analysts and debaters, `deepseek-v4-pro` for the judge · One required key; other providers are optional · Alternative: OpenAI as the default.
- 2026-10-08 · The agent graph is LangGraph, five analysts in parallel, then bull/bear, then judge · Matches `desk/agents.py` · Alternative: a single prompt over the dossier.
- 2026-10-08 · Hype can mark Action Crowded and haircut usable chance; it does not flip Bias · `decision.classify_action` · Alternative: hype as a directional vote.
- 2026-10-08 · Reports and the dashboard stay on the machine (`~/.trade-researcher`, `127.0.0.1:8787`) · No host, no accounts · Alternative: a deployed web app.
- 2026-10-08 · Tests refuse the network and stub keyed sources · `tests/` can run without API keys · Alternative: live integration tests in the default suite.
- 2026-10-08 · API keys are read from the environment. Nothing prompts for them · `llm_clients/api_key_env.py` · Alternative: an interactive CLI prompt. That module is not in this repo.
