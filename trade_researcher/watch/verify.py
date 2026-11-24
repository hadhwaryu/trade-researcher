"""Cross-verification: a ticker one source flagged, checked against every other source.

Six checks run side by side, each answering one question:

* Social: is the crowd on it (StockTwits pace and trending, Reddit hot posts)?
* News: has real coverage picked it up (Massive news with sentiment, else Yahoo)?
* Filing: is there an SEC filing behind it (material 8-K items, an offering)?
* Price: has the stock reacted (today's change and volume, the move since the trigger)?
* Whale: are large new option positions being opened (volume over open interest, by premium)?
* Float: how small is the float, i.e. how far can news move it?

The verdict then says what kind of catalyst it is:

* EARLY: a hard source (filing, news, a primary statement) and no price reaction yet.
* CONSUMER: consumers are noticing (an app climbing the chart, a brand's Wikipedia
  page spiking) with nothing hard behind it yet: Camillo's early window.
* CONFIRMED: a hard source and the price or volume is reacting.
* PRICED_IN: a hard source and the stock has already moved 10% or more.
* UNEXPLAINED_MOVE: the stock moves with no filing, news or statement behind it.
* RUMOR: social chatter or option bets with nothing hard behind them.
* NO_PRICE: no market price to check the reaction against (over the counter, or halted).
* NOISE: nothing else confirms it.

A filing backs a story when it carries an item that usually moves a stock on its
own (``TRIGGER_ITEMS``) or an offering; a weekly "other events" 8-K does not.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from trade_researcher.dataflows.sources import events, flow, massive, social
from trade_researcher.desk import discover

from .triggers import TRIGGER_ITEMS, Trigger, company_name, news_triggers

logger = logging.getLogger(__name__)
_NY = ZoneInfo("America/New_York")

HARD_SOURCES = ("SEC 8-K", "Massive news")
STATEMENT_SOURCES = ("Trump (Truth Social)", "X @")
CONSUMER_SOURCES = ("App Store climb", "Wikipedia spike")
HYPE_SOURCES = ("Hype spike",)
RUN_VERDICTS = ("EARLY", "CONFIRMED", "UNEXPLAINED_MOVE", "CONSUMER", "HYPE")
WHALE_LARGEST_USD = 250_000
WHALE_TOTAL_USD = 1_000_000
# Stocks under $5 are dropped from scans: their filings and spikes are mostly dilution churn.
MIN_RUN_PRICE = 5.0


@dataclass
class Check:
    hit: bool | None  # None: the source could not answer
    detail: str
    metrics: dict = field(default_factory=dict)


@dataclass
class Verification:
    ticker: str
    triggers: list[Trigger]
    checks: dict[str, Check]
    verdict: str = "NOISE"
    reason: str = ""
    score: int = 0

    @property
    def sources(self) -> list[str]:
        return list(dict.fromkeys(t.source for t in self.triggers))

    @property
    def worth_a_desk_run(self) -> bool:
        price = self.checks["price"].metrics.get("price")
        if price is not None and price < MIN_RUN_PRICE:
            return False
        return self.verdict in RUN_VERDICTS or (self.verdict == "RUMOR" and bool(self.checks["whale"].hit))

    def render(self) -> str:
        head = f"**{self.ticker} · {self.verdict}** (score {self.score}): {self.reason}"
        found = "\n".join(f"- {t.source} [{t.at:%H:%M} UTC]: {t.headline}" + (f" <{t.url}>" if t.url else "")
                          for t in self.triggers)
        checks = "\n".join(f"- {name}: {'yes' if c.hit else 'no' if c.hit is False else 'unavailable'} — {c.detail}"
                           for name, c in self.checks.items())
        return f"{head}\n\nFlagged by:\n{found}\n\nCross-checks:\n{checks}"


# -------------------------------------------------------------------- checks

def check_social(ticker: str, today: str) -> Check:
    feed = social.fetch_stocktwits(ticker, today, pages=1)
    trending = social.trending_entry(ticker)
    reddit = discover.reddit_mentions({ticker}).get(ticker, 0)
    m = feed.metrics if feed.available else {}
    pace, accel = m.get("msgs_per_day"), m.get("last_24h_vs_prior_daily")
    parts = [f"StockTwits trending #{trending['rank']}" if trending else "not trending on StockTwits"]
    if pace is not None:
        parts.append(f"{pace:.0f} messages/day" + (f", last 24h {accel}x the days before" if accel else ""))
    if m.get("bull_share_labelled") is not None:
        parts.append(f"{round(100 * m['bull_share_labelled'])}% bullish")
    parts.append(f"{reddit} Reddit hot post{'s' if reddit != 1 else ''}")
    hit = bool(trending) or reddit >= 1 or (pace or 0) >= 100 or (accel or 0) >= 2
    if not feed.available and not trending and not reddit:
        return Check(None, f"StockTwits unavailable ({feed.note})")
    return Check(hit, "; ".join(parts), {"trending_rank": trending["rank"] if trending else None,
                                         "msgs_per_day": pace, "reddit_hot_posts": reddit})


def check_news(ticker: str, today: str) -> Check:
    """Coverage in 24 hours; a hit needs news about this company, not the daily chatter around a big name.

    A hit is the company's own release on a wire, or two or more articles from two or more
    publishers naming at most four companies; law-firm notices and calendar notices do not count.
    When Massive has nothing that specific (or is not configured), a Yahoo headline from the last
    day that names the company counts: Massive misses some stories Yahoo carries.
    """
    if massive.configured():
        try:
            articles = massive.get("/v2/reference/news", {
                "ticker": ticker, "order": "desc", "sort": "published_utc", "limit": 50,
                "published_utc.gte": (datetime.now(UTC) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }).get("results") or []
        except (requests.RequestException, ValueError) as exc:
            return Check(None, f"Massive: {social.describe_failure(exc)}")
        specific = news_triggers(articles, {ticker})
        tones = [i.get("sentiment") for a in articles for i in a.get("insights") or [] if i.get("ticker") == ticker]
        net = (tones.count("positive") - tones.count("negative")) / len(tones) if tones else None
        lead = specific[0].headline if specific else (f"latest: {social._clip(articles[0].get('title'), 140)}"
                                                       if articles else "")
        detail = (f"{len(articles)} article{'s' if len(articles) != 1 else ''} in 24h"
                  + (f", net tone {net:+.2f}" if net is not None else "") + (f"; {lead}" if lead else ""))
        if specific:
            return Check(True, detail, {"articles": len(articles), "net_tone": net})
        yahoo = _yahoo_headlines(ticker, today)
        if yahoo:
            return Check(True, f"{detail}; Yahoo: {len(yahoo)} headline{'s' if len(yahoo) != 1 else ''} naming the "
                               f"company, e.g. {yahoo[0]}", {"articles": len(articles), "net_tone": net})
        return Check(False, detail, {"articles": len(articles), "net_tone": net})
    yahoo = _yahoo_headlines(ticker, today)
    return Check(bool(yahoo), f"Yahoo: {len(yahoo)} headline(s) naming the company"
                              + (f", e.g. {yahoo[0]}" if yahoo else ""))


def _yahoo_headlines(ticker: str, today: str) -> list[str]:
    """Yahoo headlines from the last day that name the company itself, as "outlet: title"."""
    from trade_researcher.desk.outlook import names_company

    block = events.news(ticker, today, days=1)
    if not block.available:
        return []
    name = company_name(ticker)
    return [f"{e['source']}: {social._clip(e['text'], 120)}" for e in reversed(block.timeline)
            if names_company(e.get("text", ""), ticker, name)]


def check_filing(ticker: str, today: str) -> Check:
    block = events.sec_filings(ticker, today, days=3)
    if not block.available:
        return Check(None, block.note)
    m = block.metrics
    # The block says "none" in words when there is no material item.
    listed = m.get("material_8k_items") if isinstance(m.get("material_8k_items"), list) else []
    material = [i for i in listed if i.split()[0] in TRIGGER_ITEMS]
    offering = m.get("offering_filings") or 0
    parts = []
    if listed:
        parts.append(f"8-K items {', '.join(listed)}")
    if offering:
        parts.append(f"{offering} offering filing(s)")
    if m.get("form4_last_10d"):
        parts.append(f"{m['form4_last_10d']} Form 4s in 10 days")
    return Check(bool(material or offering), "; ".join(parts) or "no material filing in 3 days", m)


def _snapshot(ticker: str) -> dict:
    return massive.get(f"/v2/snapshot/locale/us/markets/stocks/tickers/{ticker}").get("ticker") or {}


def _move_since(ticker: str, today: str, since: datetime) -> float | None:
    """% move from the first minute bar at or after ``since`` to the latest bar today."""
    bars = massive.get(f"/v2/aggs/ticker/{ticker}/range/1/minute/{today}/{today}",
                       {"adjusted": "true", "sort": "asc", "limit": 50000}).get("results") or []
    stamp = since.timestamp() * 1000
    after = [b for b in bars if b["t"] >= stamp]
    if not after or not after[0].get("o"):
        return None
    return round(100 * (bars[-1]["c"] / after[0]["o"] - 1), 2)


def day_share(now: datetime | None = None) -> float:
    """The share of a full day's volume that has usually traded by ``now`` (New York time).

    Trading is heavy at the open and the close, so the curve rises fast: about
    15% after 30 minutes, half by early afternoon. Outside the session (and on
    weekends) the whole day counts.
    """
    ny = (now or datetime.now(UTC)).astimezone(_NY)
    minutes = (ny.hour - 9) * 60 + ny.minute - 30
    if ny.weekday() >= 5 or minutes <= 0 or minutes >= 390:
        return 1.0
    return max((minutes / 390) ** 0.75, 0.05)


def check_price(ticker: str, today: str, since: datetime) -> Check:
    if not massive.configured():
        frame = flow.prices(ticker, today)
        block = flow.price_action(ticker, frame, None)
        if not block.available:
            return Check(None, block.note)
        chg, vz = block.metrics.get("ret_1d_pct"), block.metrics.get("volume_z_20d")
        return Check(abs(chg or 0) >= 3 or (vz or 0) >= 2, f"last session {chg:+.1f}%, volume z {vz}",
                     {"change_pct": chg})
    try:
        snap = _snapshot(ticker)
        since_move = _move_since(ticker, today, since)
    except (requests.RequestException, ValueError, KeyError) as exc:
        return Check(None, f"Massive: {social.describe_failure(exc)}")
    day, prev = snap.get("day") or {}, snap.get("prevDay") or {}
    chg = snap.get("todaysChangePerc")
    share = day_share()
    rel = round(day["v"] / (prev["v"] * share), 2) if day.get("v") and prev.get("v") else None
    parts = [f"{chg:+.1f}% today" if chg is not None else "no change reported"]
    if rel is not None:
        parts.append(f"volume {rel}x normal" + (" for this time of day" if share < 1 else ""))
    if since_move is not None:
        parts.append(f"{since_move:+.1f}% since it was flagged")
    hit = abs(chg or 0) >= 3 or (rel or 0) >= 2 or abs(since_move or 0) >= 2
    return Check(hit, "; ".join(parts), {"change_pct": chg, "rel_volume": rel, "move_since_trigger_pct": since_move,
                                         "price": day.get("c") or prev.get("c")})


def check_whale(ticker: str, today: str, spot: float | None) -> Check:
    if spot is None:
        frame = flow.prices(ticker, today)
        spot = float(frame["Close"].iloc[-1]) if frame is not None and not frame.empty else None
    block = flow.options(ticker, today, spot, None)
    if not block.available:
        return Check(None, block.note)
    m = block.metrics
    total, largest = m.get("unusual_premium_usd", 0), m.get("largest_unusual_premium_usd", 0)
    calls = m.get("unusual_call_premium_usd", 0)
    side = "mostly calls" if total and calls >= 0.65 * total else "mostly puts" if total and calls <= 0.35 * total \
        else "mixed"
    detail = (f"{m.get('unusual_contracts', 0)} unusual contracts, ${total:,} premium ({side}), largest ${largest:,}; "
              f"put/call volume {m.get('put_call_volume_ratio')}")
    top = next((line[2:] for line in block.lines if line.startswith("- ") and "premium" in line), None)
    return Check(largest >= WHALE_LARGEST_USD or total >= WHALE_TOTAL_USD,
                 detail + (f"; top: {top}" if top else ""), {**m, "side": side})


def check_float(ticker: str) -> Check:
    if not massive.configured():
        return Check(None, "needs MASSIVE_API_KEY")
    try:
        rows = massive.get("/stocks/vX/float", {"ticker": ticker}).get("results") or []
    except (requests.RequestException, ValueError) as exc:
        return Check(None, f"Massive: {social.describe_failure(exc)}")
    if not rows:
        return Check(None, "no float reported")
    shares = rows[0].get("free_float") or 0
    return Check(shares < 20_000_000, f"free float {shares / 1e6:,.1f}M shares ({rows[0].get('free_float_percent')}%)",
                 {"free_float": shares})


# ------------------------------------------------------------------- verdict

def verify(ticker: str, triggers: list[Trigger], today: str) -> Verification:
    since = min(t.at for t in triggers)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            "social": pool.submit(check_social, ticker, today),
            "news": pool.submit(check_news, ticker, today),
            "filing": pool.submit(check_filing, ticker, today),
            "price": pool.submit(check_price, ticker, today, since),
            "float": pool.submit(check_float, ticker),
        }
        checks = {}
        for name, future in futures.items():
            try:
                checks[name] = future.result()
            except Exception as exc:  # noqa: BLE001 - one failed check is a gap, not a failed alert
                checks[name] = Check(None, f"{type(exc).__name__}: {str(exc)[:100]}")
    try:
        checks["whale"] = check_whale(ticker, today, checks["price"].metrics.get("price"))
    except Exception as exc:  # noqa: BLE001
        checks["whale"] = Check(None, f"{type(exc).__name__}: {str(exc)[:100]}")
    result = Verification(ticker, triggers, checks)
    judge(result)
    return result


def judge(v: Verification) -> None:
    """Fill the verdict, its reason and a score (higher first) from the checks and the trigger sources."""
    c = v.checks
    sources = v.sources
    hard_trigger = any(s in HARD_SOURCES for s in sources)
    statement = any(s.startswith(STATEMENT_SOURCES) for s in sources)
    hard = hard_trigger or bool(c["filing"].hit) or bool(c["news"].hit)
    price = c["price"].metrics
    chg = price.get("change_pct")
    reacted = bool(c["price"].hit)
    whale, crowd = bool(c["whale"].hit), bool(c["social"].hit)

    if c["price"].hit is None and (hard or statement or crowd):
        verdict, why = "NO_PRICE", f"no market price to check the reaction ({c['price'].detail})"
    elif hard or statement:
        if abs(chg or 0) >= 10:
            verdict, why = "PRICED_IN", f"backed by {_backing(c, sources)}, and the stock already moved {chg:+.1f}%"
        elif reacted:
            verdict, why = "CONFIRMED", f"backed by {_backing(c, sources)}; the price is reacting ({c['price'].detail})"
        else:
            verdict, why = "EARLY", f"backed by {_backing(c, sources)}; no price reaction yet ({c['price'].detail})"
    elif any(s in CONSUMER_SOURCES for s in sources) and abs(chg or 0) < 10:
        lead = next(t.headline for t in v.triggers if t.source in CONSUMER_SOURCES)
        verdict, why = "CONSUMER", f"consumers are noticing before the news: {lead} ({c['price'].detail})"
    elif any(s in HYPE_SOURCES for s in sources) and abs(chg or 0) < 10:
        lead = next(t.headline for t in v.triggers if t.source in HYPE_SOURCES)
        weight = max((t.weight for t in v.triggers if t.source in HYPE_SOURCES), default=0)
        verdict, why = "HYPE", f"talk is unusual for this stock: {lead} ({c['price'].detail})"
        # Carry the hype weight into the score so a 35× small cap outranks a 3× mega-cap.
        v.verdict, v.reason = verdict, why
        v.score = 3 + (1 if weight >= 50 else 0) + whale + (len(sources) >= 2)
        return
    elif reacted:
        verdict, why = "UNEXPLAINED_MOVE", f"{c['price'].detail} with no filing, news or statement behind it"
    elif crowd or whale:
        verdict, why = "RUMOR", "only " + " and ".join(x for x, on in (("social chatter", crowd),
                                                                        ("option bets", whale)) if on) + \
            ", nothing hard behind it"
    else:
        verdict, why = "NOISE", "no other source confirms it"
    extras = [x for x, on in (("whale options", whale), ("crowd on it", crowd),
                              ("small float", bool(c["float"].hit))) if on]
    if len(sources) >= 2:
        extras.append(f"flagged by {len(sources)} sources")
    v.verdict = verdict
    v.reason = why + (f" · {', '.join(extras)}" if extras else "")
    base = {"EARLY": 3, "CONSUMER": 3, "HYPE": 3, "CONFIRMED": 2, "UNEXPLAINED_MOVE": 2, "RUMOR": 1, "PRICED_IN": 0,
            "NO_PRICE": 0, "NOISE": 0}[verdict]
    v.score = base + whale + (len(sources) >= 2) + bool(c["float"].hit and verdict not in ("NOISE", "NO_PRICE"))


def _backing(c: dict[str, Check], sources: list[str]) -> str:
    parts = [s for s in sources if s in HARD_SOURCES or s.startswith(STATEMENT_SOURCES)]
    if c["filing"].hit:
        parts.append(f"SEC ({c['filing'].detail})")
    if c["news"].hit and "Massive news" not in parts:
        detail = c["news"].detail
        # When Yahoo's headlines are what backed it, say so, not Massive's count.
        yahoo = detail[detail.find("Yahoo:"):].split(", e.g.")[0] if "Yahoo:" in detail else ""
        parts.append(f"news ({yahoo or detail.split(';')[0]})")
    return ", ".join(dict.fromkeys(parts)) or "a primary source"

