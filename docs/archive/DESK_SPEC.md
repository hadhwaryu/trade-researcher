# Catalyst Desk — living spec

What the desk computes and shows after the Street / social / Massive enrichment work.
Update this when decision math, board weights, or report sections change.

## Decision (code-owned)

| Piece | Rule |
|---|---|
| Prior | `similar_10d_up_pct` from this stock’s past similar weeks; else market fallback **54%** |
| Board | Weighted average of sources with data → sentiment **−100…+100** |
| Raw chance (`p_up`) | `logit(prior) + 1.0·sentiment/100 + 0.5·(logit(judge_up) − logit(50))` → clip **25–80**. Directional math only — evidence / gates / tape / hype do **not** enter |
| Recipe | Plain line: history → sources nudge → desk near-term read → final % (+ “Held inside 25–80%” if clipped) |
| Bias | From ~2w + ~2m chance leans: **Up** / **Down** / **Mixed** (horizons fight) / **Flat** (both coin-flip) |
| Gates | Three equal checks when Bias is directional (or Mixed, scored on the 2w lean): **Chance** (≥60 up / ≤40 down), **Evidence** (≥50), **Sources** (≥2 agreeing) |
| Action | Gate score: **3/3 → Setup**, **2/3 → Wait**, **0–1/3 → No edge**. **Crowded** if hype is Pump risk (does not flip Bias). **Mixed** horizons → Wait. **Flat** → No edge (no gates). |
| Tape vs lean | Massive tone / SI change / vs-peers → **support** / **fight** / **mixed** (no extra API) |
| Usable chance (`usable_up`) | **Act-on number.** Pull raw toward 50 by penalties: gates 2/3 (−6), 1/3 (−10), 0/3 (−14), flat/no gates (−8); evidence <30 (−12), <50 (−8), <70 (−3); Pump (−10); Peaking (−4); tape fight (−8). Tape support shaves up to 2 pts off the haircut. Clip 25–80 |
| Conviction | 0–100 trust in pressing the usable lean (extremity × gate/evidence/tape quality; Pump and fighting tape cut it) |
| Display | `setup` + `(n/3)`; headline chance is **usable**; raw + conviction + usable recipe on the card |
| Hype | Does **not** change Bias or raw `p_up`; Pump → Crowded Action + usable haircut; Peaking haircuts usable only |

Horizons (same blend as two-week; 10-session row **equals** decision `p_up`):

- ~2 weeks → 10 sessions (`similar_10d`)
- ~2 months → 42 sessions (`similar_42d`)
- ~6 months → 126 sessions (`similar_126d`)

Price base rates are produced by `flow.similar_weeks` for horizons `(2, 5, 10, 21, 42, 126)`.

## Board weights

| Source | Weight | Role |
|---|---|---|
| News | 0.18 | Direction |
| Option bets | 0.18 | Direction |
| Insiders | 0.14 | Direction |
| Price trend | 0.14 | Direction |
| Statements (Trump / X) | 0.12 | Light direction |
| Short sellers | 0.09 | Direction |
| StockTwits | 0.09 | Direction |
| Consumers | 0.08 | Direction |
| Street (Yahoo / rating news) | 0.08 | Light direction |
| Reddit / X / ApeWisdom / YouTube | 0.0 | Loudness only |

Weights need not sum to 1; `net_sentiment` renormalizes over sources that have data.
Sources with `has_data` and strength 0 still dilute the average (we looked; nothing pointed).

News direction is Massive `net_tone` when that source rated articles. If Massive has no articles and Yahoo has headlines, the News row stays at strength 0 ("no scored tone") and still dilutes. Yahoo does not invent a direction.

## Report card (HTML)

Order of major blocks per ticker:

1. Decision box — setup `(n/3)`, **gate checklist**, **usable chance** (act-on) + raw + conviction, target, hype, Street pill, evidence, **usable recipe** + chance recipe, platforms, horizons, why/against
2. Related tickers / Statements / Street detail
3. **Massive wire & tape** (if Massive blocks present) — coverage / tone / shorts / peers with ✓/~ /✗ vs setup; catalyst headlines (deal tags); recent wire; peer table
4. Reddit-by-sub + top threads
5. What happened, evidence board, checks, timeline, price chart, outlook

Theme: light forced (`data-theme="light"`), white background, dark body text, red brand accents on title/ticker; blue/red/green keep directional meaning.

## Massive rail (no extra API calls)

Built by `massive.rail_from_dossier(dossier)` from blocks already collected:

- `massive_news` — up to 14 days, stories + deal tags (M&A, Offering, Contract, Guidance, FDA, Rating)
- `peers` — peer rows and vs-peer points
- `short_flow` + Yahoo `short` / `profile` — SI, DTC, short-vol, float
- `sec.offering_filings` — can surface an Offering deal row

Paid pacing: `MASSIVE_CALLS_PER_MINUTE=100` in `.env.example` (free tier: 5).

## Street & Statements

- **Street** — Yahoo consensus / target + Massive rating-action headlines; shown on card; board weight 0.08
- **Statements** — Trump Truth / followed-X triggers from verification; board weight 0.12; not a separate product
- Enrichment fields live on the **dossier / decision** so outlook rebuilds do not wipe them

## Social

- ApeWisdom `by_subreddit` → Reddit-by-sub chips/table
- Reddit `top_threads` → up to 3 linked threads
- Compressed “where it’s talked about” platforms table in the decision box

## Dashboard

- Localhost: `http://127.0.0.1:8787/catalyst-desk` (`datalish` alias)
- Shell theme matches report white + red brand
- Archived runs under `~/.catalyst-desk/reports/catalyst/` (HTML CSS baked in at generate time)

## Shipped checklist (enrichment era)

- [x] Chance recipe (prior → board → judge → clip)
- [x] Horizons ~2w / ~2m / ~6m
- [x] Street + Statements on board and card
- [x] Reddit-by-sub + top threads
- [x] Massive wire & tape + deal tags + judgment ticks
- [x] Paid Massive rate-limit docs/default
- [x] White light theme + red accents
- [x] Tests: decision/street/massive/outlook/hype/track (full suite green)

## Intentionally not done

- Street / social do not own Bias (board inputs only)
- Hype does not flip Bias (Pump risk → Crowded only)
- Separate “Trump product” UI (Statements only)
- Recoloring body copy red (would collide with bearish semantics)
