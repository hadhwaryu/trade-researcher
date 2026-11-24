"""Consumer detectors: a product catching on with the public before Wall Street notices.

* App Store: an app climbing the US top-100 free chart (into it, or up 15 places
  or more) against the last saved chart from 1 to 10 days before. Each scan saves
  the day's chart, so this needs one earlier run to compare with.
* Wikipedia: a brand or company article read far more than usual yesterday (3x
  its 90-day median day, or a week at 2x). Two lists are read: yesterday's 1,000
  most-read English articles (big spikes anywhere), and the brand pages the desk
  already knows (``brands.json`` and every ticker it has looked up before), which
  catches smaller brands that never reach the top 1,000.

An app or article is tied to a ticker by its publisher's or title's company name
(as SEC lists it), or by the brand lists. Nothing here needs a key.
"""

from __future__ import annotations

import json
import logging
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import requests

from trade_researcher.dataflows.sources import consumer as cs
from trade_researcher.dataflows.vendors import sec_edgar

from .triggers import Trigger

logger = logging.getLogger(__name__)

APP_SOURCE, WIKI_SOURCE = "App Store climb", "Wikipedia spike"
_TOP = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{day:%Y/%m/%d}"
# App publishers whose name is not the listed company's.
_PUBLISHERS = {"google": "GOOGL", "youtube": "GOOGL", "instagram": "META", "whatsapp": "META",
               "linkedin": "MSFT", "amazon mobile": "AMZN", "amazon.com services": "AMZN", "temu": "PDD",
               "pdd": "PDD", "whaleco": "PDD", "snap": "SNAP", "spotify": "SPOT", "booking.com": "BKNG"}
_LEGAL_TITLE = (" inc", " inc.", " corporation", " corp", " corp.", " company", " plc", " holdings", " group",
                " ltd", " ltd.", " co.", " n.v.", " s.a.", " se", " ag")
_MIN_CLIMB = 15
_MIN_SPIKE, _MIN_SURGE = 3.0, 2.0
_MIN_VIEWS = 1_000
_MAX_WATCHED = 150

_companies: dict[str, str] | None = None


def _key(name: str) -> str:
    return " ".join(w.strip(".") for w in cs.core_words(name))


def companies() -> dict[str, str]:
    """Normalized company name -> ticker, from SEC's map (the first listing per filer)."""
    global _companies
    if _companies is None:
        try:
            table = sec_edgar._cached_json(sec_edgar._TICKERS_URL, "company_tickers.json")
        except Exception as exc:  # noqa: BLE001 - no map, no matches
            logger.warning("SEC ticker map unavailable: %s", exc)
            return {}
        _companies = {}
        for entry in table.values():
            key = _key(entry.get("title") or "")
            if key:
                _companies.setdefault(key, entry["ticker"].upper())
    return _companies


def publisher_ticker(artist: str) -> str | None:
    key = _key(artist)
    if not key:
        return None
    for alias, ticker in _PUBLISHERS.items():
        if key == alias or key.startswith(alias + " "):
            return ticker
    return companies().get(key)


def brands() -> dict[str, str]:
    """Wikipedia title -> ticker for every brand page the desk knows: brands.json, then earlier lookups."""
    out: dict[str, str] = {}
    for ticker, titles in cs._overrides().items():
        for t in titles:
            out.setdefault(t, ticker)
    for path in sorted(Path(cs._cache_path("")).glob("pages_*.json")):
        try:
            pages = json.loads(path.read_text(encoding="utf-8"))["pages"]
        except (OSError, ValueError, KeyError):
            continue
        ticker = path.stem.removeprefix("pages_")
        for p in pages:
            out.setdefault(p["title"], ticker)
    return out


# ------------------------------------------------------------------ App Store

def _earlier_chart(today: str) -> tuple[str, list[dict]] | None:
    base = datetime.strptime(today, "%Y-%m-%d")
    for back in range(1, 11):
        day = f"{base - timedelta(days=back):%Y-%m-%d}"
        chart = cs._chart_on(day)
        if chart:
            return day, chart
    return None


def app_store(today: str) -> list[Trigger]:
    chart = cs.app_chart()  # also saves today's chart for the next comparison
    earlier = _earlier_chart(today)
    if not chart or not earlier:
        if chart:
            logger.info("App Store: no saved chart from the last 10 days to compare with yet")
        return []
    return app_triggers(chart, *earlier, today, brands())


def app_triggers(chart: list[dict], day: str, old: list[dict], today: str, brand_map: dict[str, str]) -> list[Trigger]:
    before = {a["name"]: a["rank"] for a in old}
    by_brand = {t.split(" (")[0].lower(): k for t, k in brand_map.items() if len(t) >= 4}
    out, seen = [], set()
    for app in chart:
        was = before.get(app["name"])
        climbed = was is None or was - app["rank"] >= _MIN_CLIMB
        if not climbed:
            continue
        title = app["name"].lower()
        ticker = publisher_ticker(app["artist"]) or next(
            (k for b, k in by_brand.items() if title == b or title.startswith((b + " ", b + ":"))), None)
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        move = f"up from #{was} on {day}" if was else f"new in the top 100 (not there on {day})"
        out.append(Trigger(ticker, APP_SOURCE, f"{app['name']} ({app['artist']}) #{app['rank']} in US free apps, {move}",
                           f"app:{app['name']}:{today}"))
    return out


# ------------------------------------------------------------------ Wikipedia

def _top_articles(today: str) -> list[dict]:
    """Yesterday's most-read English articles (the day before, when yesterday is not out yet)."""
    base = datetime.strptime(today, "%Y-%m-%d")
    for back in (1, 2):
        try:
            items = cs._get(_TOP.format(day=base - timedelta(days=back)), retry=False).get("items") or []
            return items[0]["articles"] if items else []
        except (requests.RequestException, ValueError, KeyError, IndexError):
            continue
    return []


def _company_title(title: str, index: dict[str, str]) -> str | None:
    """The ticker of an article titled as a company ('Nike, Inc.'), not a word that shares its name."""
    lower = title.lower().replace(",", "")
    if not lower.endswith(_LEGAL_TITLE):
        return None
    return index.get(_key(title))


def spike(series: list[int]) -> dict | None:
    """Yesterday against the 90-day median day, and the week's surge; None when too thin to judge."""
    if len(series) < 30:
        return None
    base = statistics.median(series[-91:-1]) or 0
    if base <= 0:
        return None
    week = cs.trend_metrics(series)
    return {"yesterday": series[-1], "median": round(base), "spike": round(series[-1] / base, 1),
            "surge_7d": week["surge_7d"], "avg_7d": week["avg_daily_7d"]}


def is_spike(s: dict | None) -> bool:
    return bool(s) and ((s["spike"] >= _MIN_SPIKE and s["yesterday"] >= _MIN_VIEWS)
                        or ((s["surge_7d"] or 0) >= _MIN_SURGE and s["avg_7d"] >= _MIN_VIEWS))


def wikipedia(today: str) -> list[Trigger]:
    brand_map, index = brands(), companies()
    candidates: dict[str, str] = {}
    for a in _top_articles(today):
        title = a["article"].replace("_", " ")
        ticker = brand_map.get(title) or _company_title(title, index)
        if ticker:
            candidates[title] = ticker
    for title, ticker in list(brand_map.items())[:_MAX_WATCHED]:
        candidates.setdefault(title, ticker)

    def read(item):
        try:
            return item, spike(cs.pageviews(item[0], today))
        except (requests.RequestException, ValueError) as exc:
            logger.debug("pageviews failed for %s: %s", item[0], exc)
            return item, None

    with ThreadPoolExecutor(max_workers=4) as pool:
        found = [(t, k, s) for (t, k), s in pool.map(read, candidates.items()) if is_spike(s)]
    out, seen = [], set()
    for title, ticker, s in sorted(found, key=lambda r: -r[2]["spike"]):
        if ticker in seen:
            continue
        seen.add(ticker)
        out.append(Trigger(ticker, WIKI_SOURCE,
                           f"'{title}' read {s['yesterday']:,} times yesterday, {s['spike']}x its 90-day median day "
                           f"({s['median']:,}); last 7 days {s['surge_7d']}x", f"wiki:{title}:{today}"))
    return out
