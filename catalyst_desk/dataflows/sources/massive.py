"""Massive (formerly Polygon.io): company profile, news with per-ticker sentiment, peers, and FINRA short data.

Needs ``MASSIVE_API_KEY`` (``POLYGON_API_KEY`` also works; both hosts accept the
same keys). The key travels in the Authorization header, never in a URL.

The free plan allows 5 requests a minute, so every request waits its turn on
one shared limiter; set ``MASSIVE_CALLS_PER_MINUTE`` higher on a paid plan.
Short interest and short volume for a whole batch come from one request each
(``prefetch``). A plan without an endpoint is reported for that section only.

Everything is point in time except the peer list, which is today's.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from collections import Counter, deque
from datetime import datetime, timedelta

import requests

from . import flow
from .events import Block
from .social import _clip, describe_failure

logger = logging.getLogger(__name__)

BASE = "https://api.massive.com"
_TIMEOUT = 20
# Press-release wires: an article from one of these is the company's own word, when the company is named.
WIRES = ("globenewswire", "pr newswire", "business wire", "accesswire", "newsfile")


def api_key() -> str | None:
    return os.getenv("MASSIVE_API_KEY") or os.getenv("POLYGON_API_KEY") or None


def configured() -> bool:
    return api_key() is not None


class _Limiter:
    """At most ``MASSIVE_CALLS_PER_MINUTE`` requests in any 60 seconds, across threads."""

    def __init__(self):
        self._lock = threading.Lock()
        self._sent: deque[float] = deque()

    def wait(self) -> None:
        per_minute = max(1, int(os.getenv("MASSIVE_CALLS_PER_MINUTE") or 5))
        with self._lock:
            while True:
                now = time.monotonic()
                while self._sent and now - self._sent[0] >= 60:
                    self._sent.popleft()
                if len(self._sent) < per_minute:
                    self._sent.append(now)
                    return
                time.sleep(60 - (now - self._sent[0]) + 0.05)


_limiter = _Limiter()


def get(path: str, params: dict | None = None, _retry: bool = True) -> dict:
    """One rate-limited request; raises ``requests.HTTPError`` on a refusal."""
    _limiter.wait()
    response = requests.get(f"{BASE}{path}", params=params or {}, timeout=_TIMEOUT,
                            headers={"Authorization": f"Bearer {api_key()}"})
    if response.status_code == 429 and _retry:
        logger.warning("Massive rate-limited %s; waiting 15s once", path)
        time.sleep(15)
        return get(path, params, _retry=False)
    response.raise_for_status()
    return response.json()


def _unavailable(title: str, exc: Exception) -> Block:
    return Block(title, False, note=f"Massive: {describe_failure(exc)}")


# ------------------------------------------------------------------------ news

# Deal / catalyst-shaped headline tags for the Massive wire & tape rail.
_DEAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("M&A", re.compile(
        r"\b(acquir(?:e|es|ed|ing)|acquisition|merger|merge with|buyout|take[- ]private|"
        r"all[- ]stock deal|tender offer)\b", re.I)),
    ("Offering", re.compile(
        r"\b(offering|secondary|atm offering|at[- ]the[- ]market|dilution|prospectus|"
        r"public offering|raised \$?\d|prices (?:an? )?offering|convertible notes?)\b", re.I)),
    ("Contract", re.compile(
        r"\b(contract|awarded|award|partnership|supply (?:deal|agreement)|multi[- ]year deal|"
        r"purchase order|mou)\b", re.I)),
    ("Guidance", re.compile(
        r"\b(guidance|outlook|forecast|raises? (?:full[- ]year |fy )?guidance|"
        r"cuts? (?:full[- ]year |fy )?guidance|reaffirm)\b", re.I)),
    ("FDA", re.compile(r"\b(fda|pdufa|approval|cleared|clearance|phase [123]|bla|nda)\b", re.I)),
    ("Rating", re.compile(
        r"\b(upgrad(?:e|es|ed)|downgrad(?:e|es|ed)|initiat(?:e|es|ed)|price[- ]target|"
        r"pt (?:raise|cut)|overweight|underweight|outperform|underperform)\b", re.I)),
)

_RATING_WORDS = _DEAL_PATTERNS[-1][1]


def deal_tags(text: str) -> list[str]:
    """Which deal/catalyst buckets a headline falls into (may be empty)."""
    return [name for name, pat in _DEAL_PATTERNS if pat.search(text or "")]


def news(ticker: str, as_of: str, days: int = 14) -> Block:
    """Recent articles naming ``ticker``, with Massive sentiment and deal tags for the rail."""
    title = f"Massive news with sentiment, last {days} days"
    end = datetime.strptime(as_of, "%Y-%m-%d") + timedelta(days=1)
    try:
        data = get("/v2/reference/news", {
            "ticker": ticker.upper(), "order": "desc", "sort": "published_utc", "limit": 50,
            "published_utc.gte": (end - timedelta(days=days + 1)).strftime("%Y-%m-%dT00:00:00Z"),
            "published_utc.lt": end.strftime("%Y-%m-%dT00:00:00Z"),
        })
    except (requests.RequestException, ValueError) as exc:
        return _unavailable(title, exc)
    articles = data.get("results") or []
    if not articles:
        return Block(title, True, {"articles": 0, "stories": [], "deals": []})

    tones: Counter = Counter()
    lines, timeline, stories = [], [], []
    for a in articles:
        insight = next((i for i in a.get("insights") or [] if i.get("ticker") == ticker.upper()), None)
        tone = (insight or {}).get("sentiment") or "unrated"
        tones[tone] += 1
        url = a.get("article_url") or a.get("url") or ""
        publisher = (a.get("publisher") or {}).get("name") or "?"
        title_text = a.get("title") or ""
        tags = deal_tags(f"{title_text} {a.get('description') or ''}")
        kind = "wire" if any(w in publisher.lower() for w in WIRES) else "media"
        reason = (insight or {}).get("sentiment_reasoning") or ""
        story = {
            "date": (a.get("published_utc") or "")[:10],
            "publisher": publisher,
            "title": _clip(title_text, 160),
            "description": _clip(a.get("description") or "", 220),
            "tone": tone,
            "reason": _clip(reason, 180) if reason else "",
            "url": url,
            "kind": kind,
            "tickers": len(a.get("tickers") or []),
            "tags": tags,
        }
        stories.append(story)
        if len(lines) < 15:
            tag_bit = f" [{', '.join(tags)}]" if tags else ""
            reason_bit = f" — {_clip(reason, 200)}" if reason else ""
            link = f" ({url})" if url else ""
            lines.append(f"- [{story['date']} · {publisher} · {tone}] {_clip(title_text, 160)}"
                         f"{tag_bit}{reason_bit}{link}")
        timeline.append({"at": a.get("published_utc") or "", "kind": kind, "source": publisher,
                         "text": _clip(title_text, 140), "tone": tone,
                         "tickers": len(a.get("tickers") or []), "url": url, "tags": tags})
    rated = tones["positive"] + tones["negative"] + tones["neutral"]
    deals = [s for s in stories if s["tags"]]
    metrics = {
        "articles": len(articles),
        "positive": tones["positive"],
        "negative": tones["negative"],
        "neutral": tones["neutral"],
        "net_tone": round((tones["positive"] - tones["negative"]) / rated, 2) if rated else None,
        "publishers": len({(a.get("publisher") or {}).get("name") for a in articles}),
        "rating_actions": _rating_action_headlines(articles),
        "stories": stories[:20],
        "deals": deals[:12],
        "wire_count": sum(1 for s in stories if s["kind"] == "wire"),
        "media_count": sum(1 for s in stories if s["kind"] == "media"),
        "days": days,
    }
    return Block(title, True, metrics, lines, timeline=timeline)


def _rating_action_headlines(articles: list) -> list[dict]:
    """Massive headlines that look like Street rating actions, with links when present."""
    out = []
    for a in articles:
        title = a.get("title") or ""
        if not _RATING_WORDS.search(title):
            continue
        out.append({
            "date": (a.get("published_utc") or "")[:10],
            "publisher": (a.get("publisher") or {}).get("name") or "?",
            "title": _clip(title, 140),
            "url": a.get("article_url") or a.get("url") or "",
        })
        if len(out) >= 5:
            break
    return out


# ------------------------------------------------------------------- calendar

def calendar(ticker: str, as_of: str) -> Block:
    """Next earnings date from Massive (Benzinga earnings), when the plan includes it."""
    title = "Massive earnings calendar"
    try:
        data = get("/benzinga/v1/earnings", {
            "ticker": ticker.upper(),
            "date.gte": as_of,
            "limit": 5,
            "sort": "date.asc",
        })
    except (requests.RequestException, ValueError) as exc:
        return _unavailable(title, exc)
    rows = data.get("results") or data.get("data") or []
    next_date = None
    for row in rows:
        raw = row.get("date") or row.get("earnings_date") or row.get("reportDate") or ""
        day = str(raw)[:10]
        if len(day) == 10 and day >= as_of:
            next_date = day
            break
    if not next_date:
        return Block(title, True, {"next_earnings": None}, note="no upcoming Massive earnings date")
    return Block(title, True, {"next_earnings": next_date})


# --------------------------------------------------------------------- profile

def profile(ticker: str, as_of: str) -> Block:
    """What the company does and how big it is, as Massive's reference data had it on ``as_of``.

    The Trend Spotter reads it to judge whether a brand trend could move total revenue.
    """
    title = "Company profile (Massive)"
    try:
        r = get(f"/v3/reference/tickers/{ticker.upper()}", {"date": as_of}).get("results") or {}
    except (requests.RequestException, ValueError) as exc:
        return _unavailable(title, exc)
    if not r:
        return Block(title, False, note="Massive has no reference data for this symbol")
    metrics = {
        "market_cap_bn": round(r["market_cap"] / 1e9, 2) if r.get("market_cap") else None,
        "employees": r.get("total_employees"),
        "industry": (r.get("sic_description") or "").title() or None,
        "listed_since": r.get("list_date"),
    }
    lines = [f"Business: {_clip(r.get('description'), 900)}"] if r.get("description") else []
    if r.get("homepage_url"):
        lines.append(f"Homepage: {r['homepage_url']}")
    return Block(title, True, {k: v for k, v in metrics.items() if v is not None}, lines)


# ----------------------------------------------------------------------- peers

def peers(ticker: str) -> list[str] | None:
    """Tickers Massive relates to ``ticker`` from news coverage and returns; None when refused."""
    data = get(f"/v1/related-companies/{ticker.upper()}")
    return [r["ticker"] for r in data.get("results") or [] if r.get("ticker")]


def _ret(frame, n: int) -> float | None:
    if frame is None or len(frame) <= n:
        return None
    close = frame["Close"].astype(float)
    return round(100 * (close.iloc[-1] / close.iloc[-1 - n] - 1), 1)


def peer_moves(ticker: str, as_of: str, frame, limit: int = 6) -> Block:
    """How the stock moved against its Massive-listed peers over 5 and 20 sessions.

    A stock far behind peers that are rallying, or far ahead of falling ones, is
    reacting to something of its own; a whole group moving together points to a
    sector story. The peer list is today's, the prices are as of ``as_of``.
    """
    title = "Peers (Massive related companies) and their moves"
    try:
        names = (peers(ticker) or [])[:limit]
    except (requests.RequestException, ValueError) as exc:
        return _unavailable(title, exc)
    if not names:
        return Block(title, True, note="Massive lists no related companies")
    mine5, mine20 = _ret(frame, 5), _ret(frame, 20)
    rows = []
    for peer in names:
        peer_frame = flow.prices(peer, as_of)
        rows.append((peer, _ret(peer_frame, 5), _ret(peer_frame, 20)))
    r5 = sorted(r for _, r, _ in rows if r is not None)
    r20 = sorted(r for _, _, r in rows if r is not None)
    median5 = r5[len(r5) // 2] if r5 else None
    median20 = r20[len(r20) // 2] if r20 else None
    peer_rows = [{"ticker": p, "ret_5d_pct": r5_, "ret_20d_pct": r20_} for p, r5_, r20_ in rows]
    metrics = {
        "peers": names,
        "peer_rows": peer_rows,
        "peer_median_5d_pct": median5,
        "peer_median_20d_pct": median20,
        "vs_peers_5d_pts": round(mine5 - median5, 1) if mine5 is not None and median5 is not None else None,
        "vs_peers_20d_pts": round(mine20 - median20, 1) if mine20 is not None and median20 is not None else None,
        "ret_5d_pct": mine5,
        "ret_20d_pct": mine20,
    }
    lines = [f"- {p}: 5d {r5_:+.1f}%, 20d {r20_:+.1f}%" if r5_ is not None and r20_ is not None
             else f"- {p}: no price history" for p, r5_, r20_ in rows]
    return Block(title, True, metrics, lines, note="peer list is today's, not as of the analysis date")


# ---------------------------------------------------------------- short data

_short_cache: dict[tuple[str, str], tuple[list[dict], list[dict]]] = {}
_short_lock = threading.Lock()


def _short_rows(tickers: list[str], as_of: str) -> tuple[list[dict], list[dict]]:
    """Short interest (about four months) and daily short volume (about six weeks) for ``tickers``."""
    end = datetime.strptime(as_of, "%Y-%m-%d")
    interest = get("/stocks/v1/short-interest", {
        "ticker.any_of": ",".join(tickers), "limit": 50000, "sort": "settlement_date.desc",
        "settlement_date.gte": (end - timedelta(days=130)).strftime("%Y-%m-%d"),
        "settlement_date.lte": as_of,
    }).get("results") or []
    volume = get("/stocks/v1/short-volume", {
        "ticker.any_of": ",".join(tickers), "limit": 50000, "sort": "date.desc",
        "date.gte": (end - timedelta(days=45)).strftime("%Y-%m-%d"),
        "date.lte": as_of,
    }).get("results") or []
    return interest, volume


def prefetch(tickers: list[str], as_of: str) -> None:
    """One request each for the batch's short interest and short volume, shared by every ticker."""
    if not configured() or not tickers:
        return
    symbols = sorted({t.upper() for t in tickers})
    try:
        interest, volume = _short_rows(symbols, as_of)
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Massive short-data prefetch failed: %s", describe_failure(exc))
        return
    with _short_lock:
        for t in symbols:
            _short_cache[(t, as_of)] = ([r for r in interest if r.get("ticker") == t],
                                        [r for r in volume if r.get("ticker") == t])


def short_flow(ticker: str, as_of: str) -> Block:
    """Short interest trend across FINRA reports and the recent shift in daily short-sale volume."""
    title = "Short interest and short volume (FINRA via Massive)"
    key = (ticker.upper(), as_of)
    with _short_lock:
        cached = _short_cache.get(key)
    if cached is None:
        try:
            cached = _short_rows([ticker.upper()], as_of)
        except (requests.RequestException, ValueError) as exc:
            return _unavailable(title, exc)
    interest, volume = cached
    interest = sorted(interest, key=lambda r: r.get("settlement_date") or "", reverse=True)
    volume = sorted(volume, key=lambda r: r.get("date") or "", reverse=True)
    if not interest and not volume:
        return Block(title, True, note="no FINRA short data for this symbol in the window")

    metrics: dict = {}
    if interest:
        latest = interest[0]
        metrics["si_settlement"] = latest.get("settlement_date")
        metrics["short_interest"] = latest.get("short_interest")
        metrics["days_to_cover"] = round(latest["days_to_cover"], 2) if latest.get("days_to_cover") else None
        if len(interest) >= 2 and interest[1].get("short_interest"):
            metrics["si_change_vs_prior_report_pct"] = round(
                100 * (latest["short_interest"] / interest[1]["short_interest"] - 1), 1)
        if len(interest) >= 4 and interest[3].get("short_interest"):
            metrics["si_change_vs_3_reports_ago_pct"] = round(
                100 * (latest["short_interest"] / interest[3]["short_interest"] - 1), 1)
    ratios = [r["short_volume_ratio"] for r in volume if r.get("short_volume_ratio") is not None]
    if len(ratios) >= 10:
        recent, before = ratios[:5], ratios[5:25]
        metrics["short_vol_ratio_5d_pct"] = round(sum(recent) / len(recent), 1)
        metrics["short_vol_ratio_prior_pct"] = round(sum(before) / len(before), 1)
        metrics["short_vol_ratio_shift_pts"] = round(metrics["short_vol_ratio_5d_pct"]
                                                     - metrics["short_vol_ratio_prior_pct"], 1)
    lines = [f"- {r.get('settlement_date')}: {r.get('short_interest'):,} shares short, "
             f"{r.get('days_to_cover')} days to cover" for r in interest[:4] if r.get("short_interest")]
    return Block(title, True, metrics, lines,
                 note="short-volume ratio counts off-exchange short sales, market makers' included; "
                      "read its change, not its level")


# --------------------------------------------------------- wire & tape rail

def rail_from_dossier(d) -> dict:
    """Structured Massive panel for the HTML card: news, deals, peers, short structure.

    Reads blocks the desk already collected — no extra API calls.
    """
    news_m = d.m("massive_news") if hasattr(d, "m") else {}
    peers_m = d.m("peers") if hasattr(d, "m") else {}
    short_m = d.m("short_flow") if hasattr(d, "m") else {}
    yahoo_short = d.m("short") if hasattr(d, "m") else {}
    price_m = d.m("price") if hasattr(d, "m") else {}
    sec_m = d.m("sec") if hasattr(d, "m") else {}
    profile_m = d.m("profile") if hasattr(d, "m") else {}

    stories = list(news_m.get("stories") or [])
    deals = list(news_m.get("deals") or [])
    # SEC offering filings reinforce dilution / offering deals even without a headline hit.
    offering_n = int(sec_m.get("offering_filings") or 0)
    if offering_n and not any("Offering" in (s.get("tags") or []) for s in deals):
        deals = [{
            "date": "", "publisher": "SEC", "title": f"{offering_n} offering-related filing(s) in window",
            "description": "Registration / prospectus activity on EDGAR", "tone": "unrated",
            "reason": "", "url": "", "kind": "wire", "tickers": 1, "tags": ["Offering"],
        }, *deals][:12]

    available = bool(news_m.get("articles") or peers_m.get("peers") or short_m or offering_n)
    return {
        "available": available,
        "articles": news_m.get("articles") or 0,
        "net_tone": news_m.get("net_tone"),
        "wire_count": news_m.get("wire_count") or 0,
        "media_count": news_m.get("media_count") or 0,
        "days": news_m.get("days") or 14,
        "stories": stories[:12],
        "deals": deals[:8],
        "peers": peers_m.get("peer_rows") or [
            {"ticker": t, "ret_5d_pct": None, "ret_20d_pct": None} for t in (peers_m.get("peers") or [])
        ],
        "vs_peers_5d_pts": peers_m.get("vs_peers_5d_pts"),
        "vs_peers_20d_pts": peers_m.get("vs_peers_20d_pts"),
        "peer_median_5d_pct": peers_m.get("peer_median_5d_pct"),
        "short_interest": short_m.get("short_interest"),
        "days_to_cover": short_m.get("days_to_cover") or yahoo_short.get("days_to_cover"),
        "si_change_vs_prior_report_pct": short_m.get("si_change_vs_prior_report_pct"),
        "short_vol_ratio_5d_pct": short_m.get("short_vol_ratio_5d_pct"),
        "short_vol_ratio_shift_pts": short_m.get("short_vol_ratio_shift_pts"),
        "short_pct_float": yahoo_short.get("short_pct_float"),
        "float_shares": profile_m.get("float") or yahoo_short.get("float"),
        "ret_1d_pct": price_m.get("ret_1d_pct"),
        "ret_5d_pct": price_m.get("ret_5d_pct"),
        "volume_vs_20d_avg": price_m.get("volume_vs_20d_avg"),
        "offering_filings": offering_n,
    }
