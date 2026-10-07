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

def news(ticker: str, as_of: str, days: int = 7) -> Block:
    """A week of articles naming ``ticker``, with Massive's sentiment for this ticker in each."""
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
        return Block(title, True, {"articles": 0})

    tones: Counter = Counter()
    lines, timeline = [], []
    for a in articles:
        insight = next((i for i in a.get("insights") or [] if i.get("ticker") == ticker.upper()), None)
        tone = (insight or {}).get("sentiment") or "unrated"
        tones[tone] += 1
        if len(lines) < 15:
            reason = f" — {_clip(insight.get('sentiment_reasoning'), 200)}" if insight else ""
            lines.append(f"- [{(a.get('published_utc') or '')[:10]} · {(a.get('publisher') or {}).get('name', '?')}"
                         f" · {tone}] {_clip(a.get('title'), 160)}{reason}")
        publisher = (a.get("publisher") or {}).get("name") or "?"
        timeline.append({"at": a.get("published_utc") or "", "kind": "wire" if any(w in publisher.lower() for w in WIRES)
                         else "media", "source": publisher, "text": _clip(a.get("title"), 140), "tone": tone,
                         "tickers": len(a.get("tickers") or [])})
    rated = tones["positive"] + tones["negative"] + tones["neutral"]
    metrics = {
        "articles": len(articles),
        "positive": tones["positive"],
        "negative": tones["negative"],
        "neutral": tones["neutral"],
        "net_tone": round((tones["positive"] - tones["negative"]) / rated, 2) if rated else None,
        "publishers": len({(a.get("publisher") or {}).get("name") for a in articles}),
    }
    return Block(title, True, metrics, lines, timeline=timeline)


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
    metrics = {
        "peers": names,
        "peer_median_5d_pct": median5,
        "peer_median_20d_pct": median20,
        "vs_peers_5d_pts": round(mine5 - median5, 1) if mine5 is not None and median5 is not None else None,
        "vs_peers_20d_pts": round(mine20 - median20, 1) if mine20 is not None and median20 is not None else None,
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
