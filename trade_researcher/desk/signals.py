"""One ticker's dossier, and the signals the code reads off it before any agent does.

``collect`` fetches every source side by side. ``compute_signals`` then turns the
metrics into an attention score, an event score and a set of flags, each flag
with the numbers that raised it. The flags are where the interesting setups
show: an event nobody is discussing, chatter with no event behind it, a crowd
leaning one way, options pricing more than the stock usually moves, and the
social-arbitrage setup: consumers turning to a brand while the finance crowd
has not noticed, ahead of the report that will show it.

The scores are heuristics on fixed scales, stated in each flag's text, so a
reader can see exactly why a flag fired and disagree with the threshold.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import pandas as pd

from trade_researcher.dataflows.sources import (
    consumer,
    events,
    flow,
    hype as hype_src,
    massive,
    social,
    street,
)
from trade_researcher.dataflows.sources.social import Feed, log_scale
from trade_researcher.dataflows.symbols import crypto_base

logger = logging.getLogger(__name__)


@dataclass
class Signal:
    code: str
    meaning: str
    evidence: str

    def render(self) -> str:
        return f"- **{self.code}**: {self.meaning} ({self.evidence})"


@dataclass
class Dossier:
    ticker: str
    as_of: str
    name: str = ""
    sector: str = ""
    social: dict[str, social.Feed] = field(default_factory=dict)
    blocks: dict[str, events.Block] = field(default_factory=dict)
    consumer: dict[str, social.Feed] = field(default_factory=dict)
    trending: dict | None = None
    attention: int = 0
    consumer_score: int = 0
    event_score: int = 0
    coverage: float = 0.0
    signals: list[Signal] = field(default_factory=list)
    # The last ~3 months of daily bars as (date, close, volume), for the report's chart.
    history: list[tuple[str, float, float]] = field(default_factory=list)

    def m(self, source: str) -> dict:
        """The metrics of a source, or {} when it is missing or unavailable."""
        item = self.social.get(source) or self.consumer.get(source) or self.blocks.get(source)
        return item.metrics if item is not None and item.available else {}

    def render_social(self) -> str:
        head = []
        if self.trending:
            head.append(f"StockTwits trending: rank {self.trending['rank']} of 30, score {self.trending['score']}. "
                        f"StockTwits' own summary of why: {self.trending['summary'] or 'none given'}")
        else:
            head.append("StockTwits trending: not in the top 30 right now.")
        return "\n\n".join(head + [f.render() for f in self.social.values()])

    def render_consumer(self) -> str:
        return "\n\n".join(f.render() for f in self.consumer.values())

    def render_blocks(self, *keys: str) -> str:
        return "\n\n".join(self.blocks[k].render() for k in keys if k in self.blocks)

    def render_signals(self) -> str:
        scores = (f"Attention score {self.attention}/100 (finance crowd) · Consumer score "
                  f"{self.consumer_score}/100 · Event score {self.event_score}/100 · "
                  f"Data coverage {round(100 * self.coverage)}%")
        flags = "\n".join(s.render() for s in self.signals) or "- no flags raised"
        return f"{scores}\n{flags}"

    def gaps(self) -> list[str]:
        """Missing or thin sources, with honest-card status words when attached."""
        out: list[str] = []
        for feed in [*self.social.values(), *self.consumer.values()]:
            status = getattr(feed, "status", "") or ""
            if feed.available and status not in {"empty", "unavailable", "not_read"}:
                continue
            label = status or ("unavailable" if not feed.available else "empty")
            sid = getattr(feed, "source_id", "") or ""
            prefix = f"[{sid}] " if sid else ""
            note = f" — {feed.note}" if feed.note else ""
            out.append(f"{prefix}{feed.platform}: {label}{note}")
        for block in self.blocks.values():
            status = getattr(block, "status", "") or ""
            if block.available and status not in {"empty", "unavailable", "not_read"}:
                continue
            label = status or ("unavailable" if not block.available else "empty")
            sid = getattr(block, "source_id", "") or ""
            prefix = f"[{sid}] " if sid else ""
            note = f" — {block.note}" if block.note else ""
            out.append(f"{prefix}{block.title}: {label}{note}")
        return out


def collect(ticker: str, as_of: str, benchmark: str = "SPY") -> Dossier:
    """Fetch every source for ``ticker`` as of ``as_of``, then compute the signals."""
    dossier = Dossier(ticker, as_of)
    is_crypto = bool(crypto_base(ticker))
    with ThreadPoolExecutor(max_workers=8) as pool:
        frame_f = pool.submit(flow.prices, ticker, as_of)
        bench_f = pool.submit(flow.prices, benchmark, as_of)
        short_f = pool.submit(flow.short_interest, ticker, as_of)
        st_f = pool.submit(social.fetch_stocktwits, ticker, as_of)
        x_f = pool.submit(social.fetch_x, ticker, as_of)
        news_f = pool.submit(events.news, ticker, as_of)
        sec_f = None if is_crypto else pool.submit(events.sec_filings, ticker, as_of)
        ins_f = None if is_crypto else pool.submit(events.insiders, ticker, as_of)

        use_massive = massive.configured() and not is_crypto
        mnews_f = pool.submit(massive.news, ticker, as_of) if use_massive else None
        mshort_f = pool.submit(massive.short_flow, ticker, as_of) if use_massive else None
        mcal_f = pool.submit(massive.calendar, ticker, as_of) if use_massive else None

        frame, bench = frame_f.result(), bench_f.result()
        earn_f = None if is_crypto else pool.submit(events.earnings, ticker, as_of, frame)
        peers_f = pool.submit(massive.peer_moves, ticker, as_of, frame) if use_massive else None
        short_block, info = short_f.result()
        dossier.name = info.get("shortName") or info.get("longName") or ticker
        dossier.sector = " / ".join(x for x in (info.get("sector"), info.get("industry")) if x)
        cons_f = pool.submit(consumer.collect, ticker, info.get("longName") or dossier.name, as_of,
                             info.get("longBusinessSummary") or "")
        rev_f = None if is_crypto else pool.submit(events.revenue, ticker, as_of)
        prof_f = pool.submit(massive.profile, ticker, as_of) if use_massive else None
        pm_f = pool.submit(events.prediction_markets, _market_topic(dossier.name, ticker), as_of)
        rd_f = pool.submit(social.fetch_reddit, ticker, as_of, None, _market_topic(dossier.name, ticker))

        price_block = flow.price_action(ticker, frame, bench)
        if frame is not None and len(frame):
            tail = frame.tail(63)
            dossier.history = [(str(pd.Timestamp(day).date()), round(float(c), 4), float(v))
                               for day, c, v in zip(tail["Date"], tail["Close"], tail["Volume"], strict=True)]
        earn_block = earn_f.result() if earn_f else None
        next_report = (earn_block.metrics.get("next_report") if earn_block and earn_block.available else None)
        next_report = next_report if next_report and next_report[0].isdigit() else None
        spot = price_block.metrics.get("close") if price_block.available else None
        opt_f = pool.submit(flow.options, ticker, as_of, spot, next_report)

        dossier.social = {"stocktwits": st_f.result(), "reddit": rd_f.result(), "x": x_f.result()}
        # ApeWisdom is free and fast; YouTube only when a key is set (quota-limited).
        ape = hype_src.apewisdom_for(ticker, as_of)
        dossier.social["apewisdom"] = Feed("ApeWisdom", ape.get("available", False), ape,
                                          note=ape.get("note") or "")
        yt = hype_src.fetch_youtube(ticker, as_of) if hype_src.youtube_configured() else {
            "available": False, "note": "set YOUTUBE_API_KEY (free YouTube Data API v3 key)"}
        dossier.social["youtube"] = Feed("YouTube", yt.get("available", False), yt, note=yt.get("note") or "")
        dossier.consumer = cons_f.result()
        mnews = mnews_f.result() if mnews_f else None
        street_view = street.fetch(ticker, price_block.metrics.get("close") if price_block.available else None)
        if mnews and mnews.available:
            street_view["rating_news"] = (mnews.metrics or {}).get("rating_actions") or []
        street_view["related"] = street.related_links(ticker)
        blocks = {
            "price": price_block,
            "options": opt_f.result(),
            "short": short_block,
            "news": news_f.result(),
            "earnings": earn_block,
            "sec": sec_f.result() if sec_f else None,
            "insiders": ins_f.result() if ins_f else None,
            "prediction": pm_f.result(),
            "profile": prof_f.result() if prof_f else _yahoo_profile(info),
            "revenue": rev_f.result() if rev_f else None,
            "massive_news": mnews,
            "short_flow": mshort_f.result() if mshort_f else None,
            "peers": peers_f.result() if peers_f else None,
            "massive_calendar": mcal_f.result() if mcal_f else None,
            "street": events.Block("Street / analyst (Yahoo)", bool(street_view.get("available")),
                                   street_view, note=street_view.get("note") or ""),
        }
        dossier.blocks = {k: v for k, v in blocks.items() if v is not None}
    dossier.trending = social.trending_entry(ticker)
    compute_signals(dossier)
    from trade_researcher.desk.provenance import attach

    attach(dossier)
    return dossier


def _yahoo_profile(info: dict) -> events.Block:
    """The company profile from Yahoo, when Massive is not configured."""
    title = "Company profile (Yahoo)"
    if not info.get("longBusinessSummary"):
        return events.Block(title, False, note="no business summary")
    metrics = {"market_cap_bn": round(info["marketCap"] / 1e9, 2) if info.get("marketCap") else None,
               "employees": info.get("fullTimeEmployees"), "industry": info.get("industry")}
    return events.Block(title, True, {k: v for k, v in metrics.items() if v is not None},
                        [f"Business: {social._clip(info['longBusinessSummary'], 900)}"])


def _market_topic(name: str, ticker: str) -> str:
    """A company name trimmed of its legal suffix, for a prediction-market keyword search."""
    words = [w for w in name.replace(",", " ").split()
             if w.lower().rstrip(".") not in {"inc", "corp", "corporation", "co", "ltd", "plc", "holdings",
                                               "group", "company", "sa", "nv", "ag", "the", "class", "a"}]
    return " ".join(words[:2]) or ticker


def compute_signals(d: Dossier) -> None:
    """Fill ``d.attention``, ``d.event_score``, ``d.coverage`` and ``d.signals`` from the metrics."""
    st, rd, xx = d.m("stocktwits"), d.m("reddit"), d.m("x")
    price, opt, short = d.m("price"), d.m("options"), d.m("short")
    sec, earn, ins = d.m("sec"), d.m("earnings"), d.m("insiders")
    mnews, shorts, peers = d.m("massive_news"), d.m("short_flow"), d.m("peers")

    # Attention, 0-100: StockTwits pace up to 45, trending rank up to 25, Reddit up to 20, X up to 10.
    attention = 45 * log_scale(st.get("msgs_per_day"), 2000)
    if d.trending:
        attention += 25 * (1 - (d.trending["rank"] - 1) / 30)
    # A week of search through the API, or a share of today's hot posts without it.
    if "posts" in rd:
        attention += 20 * log_scale(rd["posts"], 100)
    else:
        attention += 20 * log_scale(rd.get("hot_posts_mentioning"), 10)
    attention += 10 * log_scale(xx.get("posts_per_day"), 5000)
    d.attention = round(min(attention, 100))

    # Event intensity, 0-100: what is happening regardless of whether anyone talks about it.
    points, reasons = 0, []
    days_to_report = earn.get("days_to_report")
    if days_to_report is not None and days_to_report <= 14:
        points += 30 if days_to_report <= 5 else 20
        reasons.append(f"earnings in {days_to_report}d")
    material = sec.get("material_8k_items")
    if isinstance(material, list) and material:
        points += min(30, 12 * len(material))
        reasons.append(f"8-K items {', '.join(material)}")
    if (sec.get("offering_filings") or 0) > 0:
        points += 15
        reasons.append("offering filed")
    if (sec.get("holder_13d_13g") or 0) > 0:
        points += 10
        reasons.append("13D/13G filed")
    if (sec.get("form4_last_10d") or 0) >= 3:
        points += 10
        reasons.append(f"{sec['form4_last_10d']} Form 4s in 10d")
    if (ins.get("open_market_buys") or 0) >= 1:
        points += 10
        reasons.append(f"{ins['open_market_buys']} insider open-market buys")
    vol_z = price.get("volume_z_20d")
    if vol_z is not None and vol_z >= 2:
        points += 15
        reasons.append(f"volume z {vol_z}")
    if abs(price.get("gap_today_pct") or 0) >= 3:
        points += 10
        reasons.append(f"gap {price['gap_today_pct']}%")
    if (opt.get("unusual_contracts") or 0) >= 3:
        points += 15
        reasons.append(f"{opt['unusual_contracts']} unusual option contracts")
    d.event_score = min(points, 100)

    wiki, apps = d.m("wikipedia"), d.m("app_store")
    d.consumer_score = consumer_score(wiki, apps)

    sources = [d.social.get("stocktwits"), d.social.get("reddit"), d.consumer.get("wikipedia")] + [
        d.blocks.get(k) for k in ("price", "news", "options", "sec", "earnings", "massive_news", "short_flow", "peers")]
    present = [s for s in sources if s is not None]
    d.coverage = round(sum(1 for s in present if s.available) / len(present), 2) if present else 0.0

    flags = []
    if d.event_score >= 30 and d.attention < 35:
        flags.append(Signal("QUIET_CATALYST", "real events are happening but few people are talking about them",
                            f"event score {d.event_score} ({'; '.join(reasons)}) vs attention {d.attention}"))
    if d.attention >= 55 and d.event_score < 15:
        flags.append(Signal("HYPE_WITHOUT_EVENT", "heavy chatter with no filing, report or volume event behind it",
                            f"attention {d.attention}, event score {d.event_score}"))
    accel = st.get("last_24h_vs_prior_daily")
    if accel is not None and accel >= 2 and (st.get("messages") or 0) >= 20:
        flags.append(Signal("CHATTER_ACCELERATING", "StockTwits messages are arriving much faster than before",
                            f"last 24h carried {accel}x the daily average of the days before"))
    share, labelled = st.get("bull_share_labelled"), (st.get("bullish") or 0) + (st.get("bearish") or 0)
    if share is not None and labelled >= 15:
        if share >= 0.85:
            flags.append(Signal("CROWDED_BULLISH", "the crowd is nearly one-sided bullish; a contrarian risk",
                                f"{round(100 * share)}% of {labelled} tagged messages bullish"))
        elif share <= 0.25:
            flags.append(Signal("CROWDED_BEARISH", "the crowd is nearly one-sided bearish; a squeeze or relief risk",
                                f"{round(100 * share)}% of {labelled} tagged messages bullish"))
    shift = st.get("bull_share_shift")
    if shift is not None and abs(shift) >= 0.2 and labelled >= 15:
        flags.append(Signal("SENTIMENT_TURNING", f"bullish share {'rising' if shift > 0 else 'falling'} sharply",
                            f"newer half vs older half of tagged messages: {shift:+.0%}"))
    if (st.get("top5_author_share") or 0) >= 0.4 and (st.get("messages") or 0) >= 30:
        flags.append(Signal("CONCENTRATED_CHATTER", "a handful of accounts write most of the messages; pump risk",
                            f"top 5 authors wrote {round(100 * st['top5_author_share'])}%"))
    ret5 = price.get("ret_5d_pct")
    if share is not None and ret5 is not None and labelled >= 15:
        if share >= 0.7 and ret5 <= -5:
            flags.append(Signal("PRICE_SENTIMENT_DIVERGENCE", "the crowd is bullish while the price falls",
                                f"{round(100 * share)}% bullish, 5d return {ret5}%"))
        elif share <= 0.4 and ret5 >= 5:
            flags.append(Signal("PRICE_SENTIMENT_DIVERGENCE", "the crowd is bearish while the price rises",
                                f"{round(100 * share)}% bullish, 5d return {ret5}%"))
    implied, usual = opt.get("implied_move_through_earnings_pct"), earn.get("avg_abs_move_after_report_pct")
    if implied and usual:
        ratio = implied / usual
        if ratio >= 1.3 or ratio <= 0.7:
            flags.append(Signal("OPTIONS_MISPRICING_EARNINGS",
                                f"options price {'more' if ratio > 1 else 'less'} than the stock usually moves on earnings",
                                f"implied ±{implied}% vs average {usual}% after the last reports ({ratio:.1f}x)"))
    pc = opt.get("put_call_volume_ratio")
    if pc is not None and (opt.get("call_volume", 0) + opt.get("put_volume", 0)) >= 1000:
        if pc <= 0.45:
            flags.append(Signal("CALL_HEAVY_FLOW", "option traders are buying upside", f"put/call volume {pc}"))
        elif pc >= 1.5:
            flags.append(Signal("PUT_HEAVY_FLOW", "option traders are buying protection or downside",
                                f"put/call volume {pc}"))
    iv, rv = opt.get("atm_iv_nearest_pct"), price.get("realized_vol_20d_ann_pct")
    if iv and rv and iv / rv >= 1.5 and not (days_to_report is not None and days_to_report <= 10):
        flags.append(Signal("IV_ABOVE_REALIZED", "options expect a bigger move than recent trading shows, with no "
                            "report due", f"ATM IV {iv}% vs 20d realized {rv}%"))
    spf = short.get("short_pct_float")
    if spf and spf >= 15:
        rising = (accel or 0) >= 1.5 or (price.get("ret_5d_pct") or 0) >= 5
        flags.append(Signal("SQUEEZE_FUEL" if rising else "HEAVY_SHORT_INTEREST",
                            "a large short position" + (" with chatter or price rising against it" if rising else ""),
                            f"short {spf}% of float, {short.get('days_to_cover')} days to cover"))
    if (sec.get("offering_filings") or 0) > 0:
        flags.append(Signal("DILUTION_RISK", "a registration or prospectus was filed: new shares may be sold",
                            f"{sec['offering_filings']} S-1/S-3/424B filing(s) in 45d"))
    if (ins.get("open_market_buys") or 0) >= 2 and (ins.get("distinct_buyers") or 0) >= 2:
        flags.append(Signal("INSIDER_CLUSTER_BUY", "several insiders bought in the open market",
                            f"{ins['distinct_buyers']} buyers, ${ins['buy_value_usd']:,}"))
    tone, rated = mnews.get("net_tone"), sum(mnews.get(k) or 0 for k in ("positive", "negative", "neutral"))
    if tone is not None and rated >= 5 and share is not None and labelled >= 15:
        if tone <= -0.3 and share >= 0.7:
            flags.append(Signal("NEWS_CROWD_DIVERGENCE", "the news reads negative while the crowd stays bullish",
                                f"Massive news net tone {tone:+.2f} over {rated} rated articles vs "
                                f"{round(100 * share)}% bullish on StockTwits"))
        elif tone >= 0.3 and share <= 0.4:
            flags.append(Signal("NEWS_CROWD_DIVERGENCE", "the news reads positive while the crowd is bearish",
                                f"Massive news net tone {tone:+.2f} over {rated} rated articles vs "
                                f"{round(100 * share)}% bullish on StockTwits"))
    apart = peers.get("vs_peers_20d_pts")
    if apart is not None and abs(apart) >= 10:
        flags.append(Signal("OWN_MOVE_VS_PEERS", f"{'ahead of' if apart > 0 else 'behind'} its peers by a wide "
                            "margin: something company-specific is at work",
                            f"20d return {apart:+.1f} pts vs the peer median ({', '.join(peers.get('peers', []))})"))
    group = peers.get("peer_median_5d_pct")
    if group is not None and abs(group) >= 5:
        flags.append(Signal("SECTOR_MOVE", "its peer group moved sharply this week; a spillover is possible",
                            f"peer median 5d {group:+.1f}%"))
    # One report (two weeks) or three (about six weeks): covering often runs over several reports.
    si_change, sv_shift = shorts.get("si_change_vs_prior_report_pct"), shorts.get("short_vol_ratio_shift_pts")
    si_trend = shorts.get("si_change_vs_3_reports_ago_pct")
    trend = (f"short interest {si_change if si_change is not None else 'n/a'}% vs prior report, "
             f"{si_trend if si_trend is not None else 'n/a'}% vs three reports ago")
    if (si_change or 0) >= 15 or (si_trend or 0) >= 30 or (sv_shift or 0) >= 8:
        flags.append(Signal("SHORTS_BUILDING", "short sellers are adding",
                            f"{trend}; short-volume ratio shift {sv_shift if sv_shift is not None else 'n/a'} pts"))
    elif (si_change or 0) <= -15 or (si_trend or 0) <= -30:
        flags.append(Signal("SHORTS_COVERING", "short sellers are closing positions", trend))
    flags += consumer_flags(d, wiki, apps, days_to_report, price.get("ret_20d_pct"))
    d.signals = flags


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def consumer_score(wiki: dict, apps: dict) -> int:
    """Consumer attention rising, 0-100: Wikipedia surge up to 40, 4-week trend up to 40, App Store up to 20.

    A surge counts in full at 2.5x the 90-day median day, a trend at twice the
    eight weeks before; a one-day spike (the busiest day over 40% of the week)
    counts half. Pages averaging under 50 views a day are too thin to score.
    """
    score = 0.0
    if (wiki.get("baseline_daily_90d") or 0) >= 50:
        surge = 40 * _clamp(((wiki.get("surge_7d") or 1) - 1) / 1.5)
        score += surge / 2 if (wiki.get("peak_day_share_7d") or 0) >= 0.4 else surge
        score += 40 * _clamp(((wiki.get("trend_4w") or 1) - 1) / 1.0)
    if apps.get("best_rank"):
        score += 20 * (1 - (apps["best_rank"] - 1) / 100)
    return round(min(score, 100))


def consumer_flags(d: Dossier, wiki: dict, apps: dict, days_to_report, ret20) -> list[Signal]:
    """The social-arbitrage flags: is the public turning to the brand, does the market know, and when will it show."""
    flags = []
    if wiki.get("baseline_daily_90d") is not None and wiki["baseline_daily_90d"] < 50:
        flags.append(Signal("CONSUMER_DATA_THIN", "too few Wikipedia views to read a consumer trend",
                            f"90d median {wiki['baseline_daily_90d']} views/day"))
        wiki = {}
    surge, trend, peak = wiki.get("surge_7d"), wiki.get("trend_4w"), wiki.get("peak_day_share_7d") or 0
    views = (f"{wiki.get('avg_daily_7d', 0):,}/day last 7d vs 90d median {wiki.get('baseline_daily_90d', 0):,} "
             f"({surge}x); 4-week trend {trend}x; top mover {wiki.get('top_mover', 'none')}")
    rising = False
    if surge and surge >= 1.5:
        if peak >= 0.4:
            flags.append(Signal("CONSUMER_ONE_DAY_SPIKE", "one day of heavy interest, usually news rather than a "
                                "consumer trend", f"{views}; busiest day {round(100 * peak)}% of the week"))
        else:
            rising = True
            flags.append(Signal("CONSUMER_SURGE", "interest in the company's brands is well above normal, "
                                "spread over the week", views))
    if trend and trend >= 1.25:
        rising = True
        flags.append(Signal("TREND_BUILDING", "brand interest has risen for a month against the two before", views))
    fading = bool(trend and trend <= 0.75)
    if fading:
        flags.append(Signal("TREND_FADING", "brand interest has fallen for a month against the two before", views))
    climb, new = apps.get("best_climb_vs_week"), apps.get("new_entries_vs_week") or 0
    if (climb or 0) >= 15 or new:
        rising = True
        flags.append(Signal("APP_CLIMBING", "the company's app is climbing the App Store chart",
                            f"best rank #{apps.get('best_rank')}; climbed {climb or 0} places, {new} new "
                            f"entr{'y' if new == 1 else 'ies'} vs {apps.get('compared_with')}"))
    if rising and d.attention < 35 and abs(ret20 or 0) < 15:
        flags.append(Signal("AWARENESS_GAP", "consumers are turning to the brand while the finance crowd is quiet "
                            "and the stock has not moved: the social-arbitrage setup",
                            f"consumer score {d.consumer_score} vs finance attention {d.attention}; 20d return "
                            f"{ret20 if ret20 is not None else 'n/a'}%"))
    if rising and (d.attention >= 55 or (ret20 or 0) >= 25):
        flags.append(Signal("TREND_PRICED", "the trend is already loud among traders or in the price; the gap "
                            "may be closed", f"finance attention {d.attention}; 20d return {ret20}%"))
    if (rising or fading) and days_to_report is not None and 0 <= days_to_report <= 60:
        flags.append(Signal("TREND_INTO_EARNINGS", f"a {'rising' if rising else 'fading'} consumer trend inside "
                            "the quarter the next report covers", f"report in {days_to_report}d; {views}"))
    return flags
