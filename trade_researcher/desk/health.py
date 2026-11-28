"""A live check of every source Trade Researcher reads, for setting up and verifying keys.

Each check makes one small real request and reports ok, failed or off (a keyed
source with no key). Keys are only ever named, never shown. The X check reads
10 posts, which count against an X plan's monthly read quota; the model checks
send one short prompt to each tier.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.sources import (
    consumer,
    events,
    flow,
    hype as hype_src,
    massive,
    social,
    street,
)
from trade_researcher.llm_clients import create_tier_client, tier_provider
from trade_researcher.llm_clients.api_key_env import get_api_key_env


@dataclass
class Check:
    source: str
    status: str  # "ok", "failed" or "off"
    detail: str


def _model(config: dict, tier: str) -> Check:
    name = f"LLM {tier} ({config[f'{tier}_think_llm']})"
    provider = tier_provider(config, tier)
    env = get_api_key_env(provider)
    if env and not os.getenv(env):
        return Check(name, "failed", f"{env} is not set for provider {provider}")
    started = time.monotonic()
    reply = create_tier_client(config, tier).get_llm().invoke("Reply with the single word OK.").content
    return Check(name, "ok", f"{provider} answered in {time.monotonic() - started:.1f}s: {str(reply).strip()[:20]!r}")


def _stocktwits() -> Check:
    feed = social.fetch_stocktwits("SPY", get_current_date(), pages=1)
    if not feed.available:
        return Check("StockTwits stream", "failed", feed.note)
    return Check("StockTwits stream", "ok", f"{feed.metrics.get('messages', 0)} messages for $SPY")


def _trending() -> Check:
    rows = social.stocktwits_trending()
    return Check("StockTwits trending", "ok" if rows else "failed",
                 f"{len(rows)} trending symbols" if rows else "no answer")


def _reddit_api() -> Check:
    if not social.reddit_api_configured():
        return Check("Reddit API", "off", "set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET "
                                          "(free script app at reddit.com/prefs/apps) for search and comments")
    try:
        listing = social.reddit_api_get("/r/stocks/hot", {"limit": 3})
        n = len(listing["data"]["children"])
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return Check("Reddit API", "failed", social.describe_failure(exc))
    return Check("Reddit API", "ok", f"token accepted; read {n} posts from r/stocks")


def _reddit_keyless() -> Check:
    # Public hot RSS is retired (404); a 429 still waits Retry-After once, as a run does.
    posts = social._hot_via_rss(retry=True)
    if posts is None:
        return Check("Reddit hot posts (keyless)", "failed", social.reddit_keyless_unavailable_note())
    return Check("Reddit hot posts (keyless)", "ok", f"{len(posts)} hot posts")


def _street() -> Check:
    view = street.fetch("AAPL")
    name = "Street / analyst (Yahoo)"
    if not view.get("available"):
        return Check(name, "failed", view.get("note") or "no answer")
    return Check(name, "ok", view.get("note") or "answered")


def _x() -> Check:
    if not social.x_configured():
        return Check("X API", "off", "set X_BEARER_TOKEN (paid X API plan) for X posts")
    try:
        data = social._get_json(social._X_SEARCH, params={"query": "$SPY -is:retweet", "max_results": 10},
                                headers={"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"})
    except Exception as exc:  # noqa: BLE001
        return Check("X API", "failed", social.describe_failure(exc))
    return Check("X API", "ok", f"read {len(data.get('data') or [])} posts for $SPY (10 counted against the plan's quota)")


def _wikipedia() -> Check:
    pages, source = consumer.pages_for("NKE", "Nike, Inc.")
    if not pages:
        return Check("Wikipedia brands + pageviews", "failed", source)
    views = consumer.pageviews(pages[0].title, get_current_date(), days=7)
    return Check("Wikipedia brands + pageviews", "ok",
                 f"{len(pages)} pages for NKE; '{pages[0].title}' {sum(views):,} views in 7 days")


def _app_store() -> Check:
    chart = consumer.app_chart()
    if not chart:
        return Check("App Store chart", "failed", "chart unreachable")
    return Check("App Store chart", "ok", f"{len(chart)} apps; #1 {chart[0]['name']}")


def _apewisdom() -> Check:
    board = hype_src.fetch_apewisdom(use_cache=False)
    if not board.available:
        return Check("ApeWisdom mentions", "failed", board.note or "no answer")
    top = max(board.rows.values(), key=lambda r: r.mentions)
    return Check("ApeWisdom mentions", "ok",
                 f"{len(board.rows)} tickers; top {top.ticker} with {top.mentions} mentions")


def _youtube() -> Check:
    if not hype_src.youtube_configured():
        return Check("YouTube", "off", "set YOUTUBE_API_KEY (free YouTube Data API v3 key) for video pace")
    yt = hype_src.fetch_youtube("AAPL")
    if not yt.get("available"):
        return Check("YouTube", "failed", yt.get("note") or "no answer")
    return Check("YouTube", "ok", f"{yt.get('videos_7d', 0)} videos naming AAPL in 7 days")


def _massive() -> list[Check]:
    """One request per Massive endpoint the desk uses, so a plan's gaps show one by one."""
    if not massive.configured():
        return [Check("Massive", "off", "set MASSIVE_API_KEY (free plan at massive.com) for news sentiment, "
                                        "peers and FINRA short data")]
    today = get_current_date()
    probes = (
        ("Massive company profile", "/v3/reference/tickers/AAPL", {}),
        ("Massive news + sentiment", "/v2/reference/news", {"ticker": "AAPL", "limit": 1}),
        ("Massive related companies", "/v1/related-companies/AAPL", {}),
        ("Massive short interest", "/stocks/v1/short-interest", {"ticker": "AAPL", "limit": 1}),
        ("Massive short volume", "/stocks/v1/short-volume", {"ticker": "AAPL", "limit": 1, "date.lte": today}),
    )
    out = []
    for name, path, params in probes:
        try:
            results = massive.get(path, params).get("results") or []
            n = 1 if isinstance(results, dict) else len(results)
            out.append(Check(name, "ok", f"answered ({n} row{'s' if n != 1 else ''})"))
        except Exception as exc:  # noqa: BLE001
            out.append(Check(name, "failed", social.describe_failure(exc)))
    return out


def _block(name: str, fetch: Callable[[], events.Block]) -> Callable[[], Check]:
    def run() -> Check:
        block = fetch()
        if not block.available:
            return Check(name, "failed", block.note)
        shown = "; ".join(f"{k}={v}" for k, v in list(block.metrics.items())[:3])
        return Check(name, "ok", shown or "answered")
    return run


def _sec() -> Check:
    check = _block("SEC filings", lambda: events.sec_filings("AAPL", get_current_date()))()
    if check.status == "ok" and not os.getenv("SEC_EDGAR_USER_AGENT"):
        check.detail += " (placeholder contact; set SEC_EDGAR_USER_AGENT to your name and email)"
    return check


def _options() -> Check:
    today = get_current_date()
    frame = flow.prices("SPY", today)
    spot = float(frame["Close"].iloc[-1]) if frame is not None and not frame.empty else None
    return _block("Options chains", lambda: flow.options("SPY", today, spot, None))()


def run_checks(config: dict) -> list[Check]:
    """Every check, side by side; a check that raises is reported as failed."""
    today = get_current_date()
    checks: list[Callable[[], Check]] = [
        lambda: _model(config, "quick"),
        lambda: _model(config, "deep"),
        _stocktwits, _trending, _reddit_api, _reddit_keyless, _x, _wikipedia, _app_store,
        _apewisdom, _youtube,
        _block("Prices", lambda: flow.price_action("SPY", flow.prices("SPY", today), None)),
        _options,
        _block("News", lambda: events.news("SPY", today)),
        _street,
        _block("Earnings calendar", lambda: events.earnings("AAPL", today, None)),
        _block("Insider trades", lambda: events.insiders("AAPL", today)),
        _block("Quarterly revenue (SEC)", lambda: events.revenue("AAPL", today)),
        _sec,
        _block("Prediction markets", lambda: events.prediction_markets("Fed", today)),
    ]
    names = ["LLM quick", "LLM deep", "StockTwits stream", "StockTwits trending", "Reddit API",
             "Reddit hot posts (keyless)", "X API", "Wikipedia brands + pageviews", "App Store chart",
             "ApeWisdom mentions", "YouTube", "Prices",
             "Options chains", "News", "Street / analyst (Yahoo)", "Earnings calendar", "Insider trades",
             "Quarterly revenue (SEC)", "SEC filings", "Prediction markets"]

    def safe(name, check):
        try:
            return check()
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, "response", None) is not None:
                return Check(name, "failed", social.describe_failure(exc))
            return Check(name, "failed", f"{type(exc).__name__}: {str(exc)[:160]}")

    with ThreadPoolExecutor(max_workers=8) as pool:
        massive_checks = pool.submit(_massive)
        results = list(pool.map(safe, names, checks))
        try:
            results += massive_checks.result()
        except Exception as exc:  # noqa: BLE001
            results.append(Check("Massive", "failed", f"{type(exc).__name__}: {str(exc)[:160]}"))
        return results
