"""Consumer attention: what shoppers and users look at, as against what traders talk about.

The social layer reads the finance crowd (StockTwits, investing subreddits, X
cashtags): people who already think of the company as a stock. This layer reads
the public, the way Chris Camillo's "social arbitrage" does: a product or brand
catching on with consumers before Wall Street has noticed, then showing up in
the next report. The edge is the gap between the two.

* Brands: the company's Wikipedia article, found by name; the brands,
  subsidiaries and products its Wikidata entry lists (owner of, subsidiary,
  product); and the brands its business description names ("under the Crocs
  and HEYDUDE brands"), each kept only when its article's introduction names
  the company. Cached for 30 days. ``brands.json`` (see ``brands_file`` in the
  config) overrides the list per ticker with Wikipedia titles.
* Wikipedia pageviews: daily views of each of those articles for 120 days
  before the analysis date, a stand-in for search interest. No key, and
  historical, so a past-dated run reads what was known then.
* App Store: Apple's US top-100 free apps chart, today only. Each day's chart
  is kept on disk so the rank change over a week shows once the desk has run
  a week earlier.
* Reddit outside the investing subreddits: with the Reddit API keys, a week of
  sitewide search for the leading brand, for the agents to read what people
  say about the product. Not scored: a brand name can mean other things.

Every count and ratio is computed here, in code.
"""

from __future__ import annotations

import json
import logging
import os
import re
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import requests

from trade_researcher import __version__
from trade_researcher.dataflows.config import get_config
from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.files import replace_file
from trade_researcher.dataflows.sources import social
from trade_researcher.dataflows.sources.social import Feed, describe_failure

logger = logging.getLogger(__name__)

_TIMEOUT = 15
_WIKI_API = "https://en.wikipedia.org/w/api.php"
_WIKIDATA_API = "https://www.wikidata.org/w/api.php"
_PAGEVIEWS = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
              "{title}/daily/{start}/{end}")
_APP_CHART = "https://rss.marketingtools.apple.com/api/v2/us/apps/top-free/100/apps.json"
_APP_CHART_LEGACY = "https://itunes.apple.com/us/rss/topfreeapplications/limit=100/json"

_BRANDS_TTL = 30 * 86400
_HISTORY_DAYS = 120
_MAX_PAGES = 30
# Wikidata properties: owner of, subsidiary, product or material produced.
_OWNS, _SUBSIDIARY, _PRODUCT = "P1830", "P355", "P1056"
_SUBCLASS_OF = "P279"
_LEGAL = {"inc", "corp", "corporation", "co", "ltd", "plc", "holdings", "group", "company", "sa", "nv", "ag",
          "the", "class", "a", "llc", "lp", "limited", "international", "technologies", "brands"}


# Wikimedia asks for a User-Agent with contact details and throttles anonymous
# bursts with 429, so its requests are paced and a 429 is retried once.
_WIKIMEDIA_GAP = 0.2
_pace_lock = threading.Lock()
_last_request = 0.0


def _headers(url: str = "") -> dict:
    if "apple.com" in url:
        return {"User-Agent": social.UA}  # Apple's feeds refuse a User-Agent carrying an address (403)
    contact = os.getenv("SEC_EDGAR_USER_AGENT", "").strip() or "contact@example.com"
    return {"User-Agent": f"TradeResearcher/{__version__} (personal research; {contact})"}


def _get(url: str, params: dict | None = None, retry: bool = True) -> dict:
    global _last_request
    if "apple.com" not in url:
        with _pace_lock:
            wait = _last_request + _WIKIMEDIA_GAP - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _last_request = time.monotonic()
    response = requests.get(url, params=params, headers=_headers(url), timeout=_TIMEOUT)
    if response.status_code == 429 and retry:
        time.sleep(min(float(response.headers.get("Retry-After") or 5), 15))
        return _get(url, params, retry=False)
    response.raise_for_status()
    return response.json()


def core_words(name: str) -> list[str]:
    """A company name without punctuation and legal suffixes: 'Nike, Inc.' -> ['nike']."""
    return [w for w in re.findall(r"[a-z0-9.&'-]+", name.lower().replace(",", " "))
            if w.strip(".") not in _LEGAL and len(w.strip(".")) >= 2]


# ---------------------------------------------------------------- brand lookup

@dataclass
class Page:
    title: str
    kind: str  # "company", "brand", "subsidiary", "product", "named" (in the description) or "listed" (brands.json)


def _cache_path(name: str) -> Path:
    return Path(get_config()["data_cache_dir"]) / "consumer" / name


def _overrides() -> dict:
    path = get_config().get("brands_file")
    if not path or not os.path.exists(path):
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("brands file %s unreadable: %s", path, exc)
        return {}
    return {k.upper(): v for k, v in data.items() if isinstance(v, list)}


def company_article(name: str) -> tuple[str, str] | None:
    """(Wikipedia title, Wikidata id) of the company, found by name, or None."""
    words = core_words(name)
    if not words:
        return None
    data = _get(_WIKI_API, {"action": "query", "generator": "search", "gsrsearch": name, "gsrlimit": 5,
                            "prop": "pageprops", "ppprop": "wikibase_item", "format": "json"})
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for page in pages:
        title, item = page.get("title", ""), (page.get("pageprops") or {}).get("wikibase_item")
        if item and words[0] in title.lower():
            return title, item
    return None


def _claim_ids(entity: dict, prop: str) -> list[str]:
    out = []
    for claim in (entity.get("claims") or {}).get(prop, []):
        value = (claim.get("mainsnak") or {}).get("datavalue", {}).get("value")
        if isinstance(value, dict) and value.get("id"):
            out.append(value["id"])
    return out


def _entities(ids: list[str], props: str) -> dict:
    found = {}
    for i in range(0, len(ids), 50):
        data = _get(_WIKIDATA_API, {"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]), "props": props,
                                    "sitefilter": "enwiki", "format": "json"})
        found.update(data.get("entities") or {})
    return found


def brand_pages(item: str) -> list[Page]:
    """The brands, subsidiaries and products a Wikidata entry lists that have an English article.

    A listed product that is a class ('Footwear', 'Software') is generic and left
    out; an owned brand is kept even when Wikidata models it as a class.
    """
    company = _entities([item], "claims").get(item) or {}
    wanted = [(i, "brand") for i in _claim_ids(company, _OWNS)]
    wanted += [(i, "subsidiary") for i in _claim_ids(company, _SUBSIDIARY)]
    wanted += [(i, "product") for i in _claim_ids(company, _PRODUCT)]
    if not wanted:
        return []
    found = _entities(list(dict.fromkeys(i for i, _ in wanted)), "sitelinks|claims")
    pages, seen = [], set()
    for i, kind in wanted:
        entity = found.get(i) or {}
        title = ((entity.get("sitelinks") or {}).get("enwiki") or {}).get("title")
        if not title or title in seen:
            continue
        if kind == "product" and _SUBCLASS_OF in (entity.get("claims") or {}):
            continue
        seen.add(title)
        pages.append(Page(title, kind))
    return pages


# "under the Crocs and HEYDUDE Brands", "under CELSIUS, Alani Nu, and Rockstar brand names",
# "brands: Celsius, Alani Nu, and Rockstar Energy", "brands such as X and Y".
# A list item may hold a dot inside a word or after a single letter ("e.l.f. Skin"); any
# other dot closes the sentence.
_ITEMS = r"((?:[^.;:]|\.(?=\S)|(?<=\b\w)\.)+?)"
_BRAND_LISTS = (
    re.compile(rf"\bunder (?:the )?{_ITEMS} brands?(?: names?)?\b", re.IGNORECASE),
    re.compile(rf"\bbrands?(?: names?)?:\s*{_ITEMS}(?:\.(?!\S)|;|$)", re.IGNORECASE),
    re.compile(rf"\bbrands?(?: names?)?,? (?:including|such as|like) {_ITEMS}(?:\.(?!\S)|;|$)", re.IGNORECASE),
)


def description_brands(text: str, name: str) -> list[str]:
    """Brand names a business description lists, without the company's own name."""
    own = " ".join(core_words(name))
    found = []
    for pattern in _BRAND_LISTS:
        for match in pattern.finditer(text or ""):
            for item in re.split(r",\s*(?:and\s+|or\s+)?|\s+and\s+|\s+or\s+", match.group(1)):
                item = re.sub(r"^(?:the|its|our)\s+", "", item.strip(), flags=re.IGNORECASE).strip()
                words = item.split()
                if not words or len(words) > 4 or not (item[0].isupper() or "." in words[0]):
                    continue
                if " ".join(core_words(item)) == own or item in found:
                    continue
                found.append(item)
    return found[:8]


# Words a brand name may add to its article's title.
_GENERIC = {"skin", "skincare", "cosmetics", "beauty", "energy", "drink", "drinks", "brand", "brands", "foods",
            "beverages", "apparel", "shoes", "footwear", "games", "app", "inc", "co"}


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def named_brand_pages(brands: list[str], name: str) -> list[Page]:
    """The Wikipedia article of each named brand, kept only when its introduction names the company."""
    words = core_words(name)
    if not words:
        return []
    phrase = " ".join(words)
    pages = []
    for brand in brands:
        data = _get(_WIKI_API, {"action": "query", "generator": "search", "gsrsearch": f"{brand} {words[0]}",
                                "gsrlimit": 3, "prop": "extracts|pageprops", "exintro": 1, "explaintext": 1, "exlimit": 3,
                                "format": "json"})
        found = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        key = _squash(brand)
        for page in found:
            if "disambiguation" in (page.get("pageprops") or {}):
                continue
            # The whole brand name, or the title plus a generic word: "Rockstar Energy" finds
            # "Rockstar Energy Drink", "Rhode Skin" finds "Rhode (brand)"; "Alani Nu" never finds "Alani".
            title = _squash(re.sub(r"\s*\(.*\)$", "", page.get("title", "")))
            same = len(key) >= 3 and (key in title or (len(title) >= 4 and key.startswith(title)
                                                       and key[len(title):] in _GENERIC))
            intro = (page.get("extract") or "").lower()
            names_company = phrase in intro or (len(words[0]) >= 5 and words[0] in intro)
            if same and names_company:
                pages.append(Page(page["title"], "named"))
                break
    return pages


def pages_for(ticker: str, name: str, description: str = "") -> tuple[list[Page], str]:
    """The articles to read for ``ticker`` and where the list came from; cached for 30 days."""
    listed = _overrides().get(ticker.upper())
    if listed:
        return [Page(t, "listed") for t in listed], "brands file"
    path = _cache_path(f"pages_{ticker.upper()}.json")
    if path.exists() and time.time() - path.stat().st_mtime < _BRANDS_TTL:
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            return [Page(**p) for p in cached["pages"]], cached["source"]
        except (ValueError, KeyError, TypeError):
            pass  # a damaged cache is a miss
    found = company_article(name)
    if not found:
        pages, source = [], "no Wikipedia article found by name"
    else:
        title, item = found
        pages = [Page(title, "company")] + [p for p in brand_pages(item) if p.title != title]
        source = f"Wikipedia '{title}' and its Wikidata entry {item}"
    named = [p for p in named_brand_pages(description_brands(description, name), name)
             if p.title not in {q.title for q in pages}]
    if named:
        pages += named
        source += f"; {len(named)} brand{'s' if len(named) > 1 else ''} named in the business description"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"pages": [vars(p) for p in pages], "source": source}
    replace_file(path, lambda temp: Path(temp).write_text(json.dumps(payload), encoding="utf-8"))
    return pages, source


# ------------------------------------------------------------ Wikipedia views

def pageviews(title: str, as_of: str, days: int = _HISTORY_DAYS) -> list[int]:
    """Daily human views of ``title`` for the ``days`` days before ``as_of`` (the day itself left out).

    Days with no record count as zero; an article with no record at all gives all zeros.
    Past days' counts do not change, so each series is kept on disk for its date.
    """
    path = _cache_path(f"views/{as_of}/{re.sub(r'[^A-Za-z0-9._-]', '_', title)}_{days}.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    series = _fetch_views(title, as_of, days)
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(path, lambda temp: Path(temp).write_text(json.dumps(series), encoding="utf-8"))
    return series


def _fetch_views(title: str, as_of: str, days: int) -> list[int]:
    end = datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    url = _PAGEVIEWS.format(title=quote(title.replace(" ", "_"), safe=""), start=f"{start:%Y%m%d}",
                            end=f"{end:%Y%m%d}")
    try:
        items = _get(url).get("items") or []
    except requests.HTTPError as exc:
        if getattr(exc.response, "status_code", None) == 404:
            items = []
        else:
            raise
    by_day = {item["timestamp"][:8]: int(item.get("views") or 0) for item in items}
    return [by_day.get(f"{start + timedelta(days=i):%Y%m%d}", 0) for i in range(days)]


def trend_metrics(series: list[int]) -> dict:
    """Surge, trend and spikiness of a daily series ending yesterday.

    * surge_7d: the last 7 days' average against the median day of the 90 before.
    * trend_4w: the last 28 days against the 56 before, per day.
    * peak_day_share_7d: the busiest day's share of the last 7 days; near 1/7 is
      steady interest, 0.4 and above is one day of news.
    """
    last7, base = series[-7:], series[-97:-7]
    baseline = statistics.median(base) if base else 0
    avg7 = sum(last7) / len(last7) if last7 else 0
    last28, prior56 = sum(series[-28:]), sum(series[-84:-28])
    out = {
        "avg_daily_7d": round(avg7),
        "baseline_daily_90d": round(baseline),
        "surge_7d": round(avg7 / baseline, 2) if baseline else None,
        "trend_4w": round(last28 / (prior56 / 2), 2) if prior56 else None,
        "peak_day_share_7d": round(max(last7) / sum(last7), 2) if sum(last7) else None,
    }
    # Oldest week first.
    weeks = [sum(series[len(series) - 7 * (w + 1):len(series) - 7 * w]) for w in range(7, -1, -1)]
    out["weekly_views_8w"] = weeks
    return out


def wikipedia(ticker: str, name: str, as_of: str, description: str = "") -> Feed:
    """Wikipedia pageviews of the company's article and its brands, summed and one by one."""
    label = "Wikipedia pageviews (consumer attention)"
    try:
        pages, source = pages_for(ticker, name, description)
    except (requests.RequestException, ValueError) as exc:
        return Feed(label, False, note=f"brand lookup failed: {describe_failure(exc)}")
    if not pages:
        return Feed(label, False, note=f"no articles to read ({source}); list them in the brands file")
    pages = pages[:_MAX_PAGES]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda p: _safe_views(p.title, as_of), pages))
    read = [(p, s) for p, s in zip(pages, results, strict=True) if s is not None]
    if not read:
        return Feed(label, False, note="Wikimedia pageviews unreachable")
    total = [sum(day) for day in zip(*(s for _, s in read), strict=True)]
    metrics = {"pages_read": len(read), **trend_metrics(total)}
    rows = sorted(((p, trend_metrics(s)) for p, s in read), key=lambda r: -r[1]["avg_daily_7d"])
    movers = [(p, m) for p, m in rows if m["baseline_daily_90d"] >= 100 and m["surge_7d"]]
    if movers:
        p, m = max(movers, key=lambda r: r[1]["surge_7d"])
        metrics["top_mover"] = f"{p.title} {m['surge_7d']}x"
    company_share = sum(m["avg_daily_7d"] for p, m in rows if p.kind == "company")
    if metrics["avg_daily_7d"]:
        metrics["company_page_share_7d"] = round(company_share / metrics["avg_daily_7d"], 2)
    lines = [f"- {p.title} ({p.kind}): {m['avg_daily_7d']:,}/day last 7d vs 90d median {m['baseline_daily_90d']:,}"
             f" (surge {m['surge_7d']}x); 4-week trend {m['trend_4w']}x; busiest day "
             f"{m['peak_day_share_7d']} of the week" for p, m in rows[:10] if m["avg_daily_7d"] or m["baseline_daily_90d"]]
    note = (f"pages from {source}; views to {as_of} (that day left out). The company's own article also "
            "draws investors and news readers; brand and product pages are closer to consumer interest")
    return Feed(label, True, metrics, lines, note=note)


def _safe_views(title: str, as_of: str) -> list[int] | None:
    try:
        return pageviews(title, as_of)
    except (requests.RequestException, ValueError) as exc:
        logger.warning("pageviews failed for %s: %s", title, exc)
        return None


# ------------------------------------------------------------------ App Store

_chart_lock = threading.Lock()
_chart_cache: tuple[float, list[dict] | None] | None = None


def app_chart() -> list[dict] | None:
    """Today's US top-100 free apps as [{rank, name, artist}], saved to disk once a day; None when unreachable."""
    global _chart_cache
    with _chart_lock:
        if _chart_cache and time.time() - _chart_cache[0] < 3600:
            return _chart_cache[1]
        try:
            results = _get(_APP_CHART)["feed"]["results"]
            chart = [{"rank": i + 1, "name": r.get("name") or "", "artist": r.get("artistName") or ""}
                     for i, r in enumerate(results)]
        except (requests.RequestException, ValueError, KeyError) as exc:
            logger.warning("App Store chart failed (%s); trying the iTunes feed", exc)
            chart = _legacy_chart()
        if chart:
            path = _cache_path(f"appstore/{get_current_date()}.json")
            path.parent.mkdir(parents=True, exist_ok=True)
            replace_file(path, lambda temp: Path(temp).write_text(json.dumps(chart), encoding="utf-8"))
        _chart_cache = (time.time(), chart)
        return chart


def _legacy_chart() -> list[dict] | None:
    """The same chart from Apple's older iTunes feed."""
    try:
        entries = _get(_APP_CHART_LEGACY)["feed"]["entry"]
        return [{"rank": i + 1, "name": e["im:name"]["label"], "artist": e["im:artist"]["label"]}
                for i, e in enumerate(entries)]
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        logger.warning("iTunes chart failed: %s", exc)
        return None


def _chart_on(day: str) -> list[dict] | None:
    path = _cache_path(f"appstore/{day}.json")
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except ValueError:
        return None


def _week_ago_chart(as_of: str) -> tuple[str, list[dict]] | None:
    """The saved chart closest to a week before ``as_of`` (5 to 10 days back)."""
    base = datetime.strptime(as_of, "%Y-%m-%d")
    for back in (7, 6, 8, 5, 9, 10):
        day = f"{base - timedelta(days=back):%Y-%m-%d}"
        chart = _chart_on(day)
        if chart:
            return day, chart
    return None


def app_matches(chart: list[dict], name: str, brands: list[str]) -> list[dict]:
    """Apps published by the company (by name) or named after one of its brands."""
    words = core_words(name)
    first = words[0] if words else ""
    titles = [re.sub(r"\s*\(.*\)$", "", b).lower() for b in brands]
    out = []
    for app in chart:
        artist, title = app["artist"].lower(), app["name"].lower()
        by_artist = len(first) >= 3 and re.search(rf"\b{re.escape(first)}\b", artist)
        by_brand = any(len(t) >= 4 and (title == t or title.startswith(t + " ") or title.startswith(t + ":"))
                       for t in titles)
        if by_artist or by_brand:
            out.append(app)
    return out


def app_store(ticker: str, name: str, as_of: str, description: str = "") -> Feed:
    label = "App Store US top 100 free"
    if as_of != get_current_date():
        return Feed(label, False, note="a live chart; left out of a past-dated run")
    chart = app_chart()
    if chart is None:
        return Feed(label, False, note="chart unreachable")
    try:
        brands = [p.title for p in pages_for(ticker, name, description)[0]]
    except (requests.RequestException, ValueError):
        brands = []
    mine = app_matches(chart, name, brands)
    metrics: dict = {"apps_in_top100": len(mine)}
    if mine:
        metrics["best_rank"] = min(a["rank"] for a in mine)
    lines = [f"- #{a['rank']} {a['name']} ({a['artist']})" for a in mine]
    earlier = _week_ago_chart(as_of)
    if earlier:
        day, old = earlier
        old_mine = {a["name"]: a["rank"] for a in app_matches(old, name, brands)}
        changes = []
        for a in mine:
            before = old_mine.get(a["name"])
            changes.append(a["rank"] - before if before else None)
            lines.append(f"  {a['name']}: #{before} on {day}" if before else f"  {a['name']}: not in the top 100 on {day}")
        climbs = [-c for c in changes if c is not None]
        metrics["best_climb_vs_week"] = max(climbs) if climbs else None
        metrics["new_entries_vs_week"] = sum(1 for c in changes if c is None)
        metrics["compared_with"] = day
        note = ""
    else:
        note = "no saved chart from about a week ago yet, so no rank change; it builds up as the desk runs daily"
    return Feed(label, True, metrics, lines, note=note)


# ---------------------------------------------------------------- Reddit, consumer side

_FINANCE_SUBS = {s.lower() for s in social.HOT_SUBREDDITS} | {
    "stockmarket", "investing", "securityanalysis", "valueinvesting", "dividends", "options", "daytrading",
    "swingtrading", "wallstreetbetselite", "smallstreetbets", "robinhood", "finance", "economics", "trading",
}


def lead_term(name: str, pages: list[Page], views: Feed | None) -> str:
    """The brand to search for: the most-viewed brand page, else the company's first name word."""
    if views is not None and views.available:
        for line in views.posts:
            match = re.match(r"- (.+?) \((brand|product|subsidiary|named|listed)\):", line)
            if match:
                return re.sub(r"\s*\(.*\)$", "", match.group(1))
    words = core_words(name)
    return words[0].title() if words else name


def reddit_consumer(term: str, as_of: str) -> Feed:
    """A week of sitewide Reddit posts naming ``term`` outside the investing subreddits (API keys needed)."""
    label = f"Reddit outside investing subs (\"{term}\")"
    if not social.reddit_api_configured():
        return Feed(label, False, note="needs REDDIT_CLIENT_ID/REDDIT_CLIENT_SECRET")
    if as_of != get_current_date():
        return Feed(label, False, note="Reddit search reaches back from today only; left out of a past-dated run")
    try:
        listing = social.reddit_api_get("/search", {"q": f'"{term}"', "sort": "top", "t": "week", "limit": 100})
    except (requests.RequestException, ValueError, KeyError) as exc:
        return Feed(label, False, note=f"search failed: {describe_failure(exc)}")
    posts = [c["data"] for c in listing["data"]["children"]
             if (c["data"].get("subreddit") or "").lower() not in _FINANCE_SUBS]
    subs = {}
    for p in posts:
        subs[p.get("subreddit")] = subs.get(p.get("subreddit"), 0) + 1
    metrics = {"posts": len(posts), "subreddits": len(subs),
               "top_subreddits": [f"{s}({n})" for s, n in sorted(subs.items(), key=lambda x: -x[1])[:8]]}
    lines = [f"- r/{p.get('subreddit')} · score {p.get('score')} · {p.get('num_comments')} comments: "
             f"{social._clip(p.get('title'), 160)}" for p in posts[:12]]
    note = ("capped at 100 posts; a brand name can mean other things, so judge each post's relevance: "
            "these counts are not scored")
    return Feed(label, True, metrics, lines, note=note)


def collect(ticker: str, name: str, as_of: str, description: str = "") -> dict[str, Feed]:
    """Every consumer source for one ticker; ``description`` is the business summary that may name brands."""
    views = wikipedia(ticker, name, as_of, description)
    apps = app_store(ticker, name, as_of, description)
    try:
        pages = pages_for(ticker, name, description)[0]
    except (requests.RequestException, ValueError):
        pages = []
    return {"wikipedia": views, "app_store": apps,
            "reddit_consumer": reddit_consumer(lead_term(name, pages, views), as_of)}
