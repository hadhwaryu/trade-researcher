"""Social chatter for one ticker, with every count and ratio computed in code.

Three platforms, each optional beyond StockTwits:

* StockTwits: the public symbol stream, paged back a few times (30 messages a
  page), and the public trending list. No key.
* Reddit: with ``REDDIT_CLIENT_ID`` and ``REDDIT_CLIENT_SECRET`` (a free "script"
  app at reddit.com/prefs/apps) the official API, which carries scores, comment
  counts and the top comments of the busiest threads. Public hot RSS is retired
  (HTTP 404); without keys the Reddit row is a gap pointing at those env names.
* X: with ``X_BEARER_TOKEN`` (a paid X API plan) the recent-search endpoint.

Each fetch returns a :class:`Feed`: the posts the agents read, the metrics the
code computed from them, and whether the platform could be reached at all. An
unreachable platform is never reported as silence.
"""

from __future__ import annotations

import html
import logging
import math
import os
import re
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import defusedxml.ElementTree as ET
import requests

from trade_researcher.dataflows.date_window import is_historical
from trade_researcher.dataflows.symbols import crypto_base
from trade_researcher.dataflows.vendors import reddit as reddit_rss

logger = logging.getLogger(__name__)

UA = "heman-trading-agents/0.6 catalyst (personal research tool)"
_TIMEOUT = 12


@dataclass
class Feed:
    """One platform's chatter: what was read, what the code computed, and gaps."""

    platform: str
    available: bool
    metrics: dict = field(default_factory=dict)
    posts: list[str] = field(default_factory=list)
    note: str = ""
    # Dated moments for the catalyst timeline: {"at": ISO time or date, "kind", "source", "text"}.
    timeline: list[dict] = field(default_factory=list)
    # Honest-card provenance (filled by desk.provenance.attach).
    source_id: str = ""
    status: str = ""  # ok | empty | unavailable | not_read

    def render(self) -> str:
        if not self.available or self.status in {"unavailable", "not_read", "empty"}:
            label = self.status or ("unavailable" if not self.available else "empty")
            return (f"### {self.platform}\n<{label}: {self.note}; "
                    f"this is not an absence of discussion>")
        lines = [f"### {self.platform}"]
        if self.note:
            lines.append(f"_{self.note}_")
        lines.append("Computed metrics: " + "; ".join(f"{k}={_fmt(v)}" for k, v in self.metrics.items()))
        lines.extend(self.posts)
        return "\n".join(lines)


def _fmt(value) -> str:
    if isinstance(value, float):
        return f"{value:.2f}"
    if isinstance(value, list | tuple):
        return ", ".join(str(v) for v in value) or "none"
    return str(value)


def _get_json(url: str, *, params=None, headers=None, timeout=_TIMEOUT):
    response = requests.get(url, params=params, headers={"User-Agent": UA, **(headers or {})}, timeout=timeout)
    response.raise_for_status()
    return response.json()


_STATUS_MEANING = {
    400: "request rejected (400)",
    401: "credentials rejected (401): check the key",
    403: "forbidden (403): the key's plan lacks this endpoint or operator",
    429: "rate-limited (429)",
}


def describe_failure(exc: Exception) -> str:
    """What a failed request means, by HTTP status where there is one.

    An HTTP error's own text quotes the URL, so only its status is told. Keys
    travel in headers, never in these messages.
    """
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status:
        return _STATUS_MEANING.get(status, f"HTTP {status}")
    return f"{type(exc).__name__}: {str(exc)[:120]}" if str(exc) else type(exc).__name__


# Reddit's search and X's recent search both reach back seven days from today.
_SEARCH_REACH = timedelta(days=7)


def _beyond_search_reach(as_of: str) -> bool:
    end = datetime.strptime(as_of, "%Y-%m-%d").replace(tzinfo=UTC) + timedelta(days=1)
    return end < datetime.now(UTC) - _SEARCH_REACH


def _clip(text: str, n: int) -> str:
    text = " ".join(html.unescape(text or "").split())
    return text if len(text) <= n else text[:n] + "…"


# ---------------------------------------------------------------- word themes

_STOP = set("""
a an the and or but if then so of to in on at by for with from as is are was were be been being it its
this that these those i you he she we they me my our your their them his her what which who whom
not no yes do does did done have has had will would can could should may might must just also very
too more most much many some any all about over under up down out into than there here when where
why how only own same other such again once both each few nor off very s t don now im ive dont its
get got going go gonna like one lol today tomorrow week day still back new know think see want time
stock stocks share shares buy buying sell selling hold calls puts call put market price
last good bad before after next big through hit even run way let lets really right make need said will
been more less still yet ever never every well much going lol lmao guys bro year years month months
""".split())  # noqa: SIM905 - a word list reads best as text
_WORD = re.compile(r"[a-z][a-z'\-]{2,}")


def themes(texts: list[str], exclude: set[str], top: int = 12) -> list[str]:
    """The words and word pairs that recur most across ``texts``, each counted once per post."""
    counts: Counter = Counter()
    for text in texts:
        text = re.sub(r"https?://\S+|\$[A-Za-z.]+", " ", text.lower())
        words = [w for w in _WORD.findall(text) if w not in _STOP and w not in exclude]
        grams = set(words) | {f"{a} {b}" for a, b in zip(words, words[1:], strict=False)}
        counts.update(grams)
    # A pair that recurs says more than either word alone; keep words only when common.
    picked = [g for g, n in counts.most_common(top * 4) if n >= 2]
    pairs = [g for g in picked if " " in g][: top // 2]
    singles = [g for g in picked if " " not in g and not any(g in p.split() for p in pairs)]
    return [f"{g} ({counts[g]})" for g in (pairs + singles)[:top]]


# ------------------------------------------------------------------ StockTwits

_ST_STREAM = "https://api.stocktwits.com/api/2/streams/symbol/{symbol}.json"
_ST_TRENDING = "https://api.stocktwits.com/api/2/trending/symbols.json"


def stocktwits_symbol(ticker: str) -> str:
    base = crypto_base(ticker)
    return f"{base}.X" if base else ticker.strip().upper()


def _st_time(message) -> datetime | None:
    try:
        return datetime.fromisoformat(str(message.get("created_at")).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _rate_per_hour(times: list[datetime]) -> float | None:
    """Messages per hour across ``times`` (newest first); None when they span no time."""
    if len(times) < 2:
        return None
    hours = (times[0] - times[-1]).total_seconds() / 3600
    return (len(times) - 1) / hours if hours > 0 else None


def _day_over_days(times: list[datetime], now: datetime) -> float | None:
    """Messages in the last 24 hours over the daily average before them.

    Whole days only, so the quiet evening and the busy open do not pass for a
    trend. None when the pages do not reach back two days (a busy ticker:
    StockTwits' trending rank measures its momentum instead).
    """
    day_ago = now - timedelta(hours=24)
    older = [t for t in times if t <= day_ago]
    if not older or (day_ago - times[-1]) < timedelta(hours=24):
        return None
    prior_days = (day_ago - times[-1]).total_seconds() / 86400
    return round(sum(1 for t in times if t > day_ago) / (len(older) / prior_days), 2)


def _bull_share(messages) -> tuple[int, int, float | None]:
    tags = [((m.get("entities") or {}).get("sentiment") or {}).get("basic") for m in messages]
    bull, bear = tags.count("Bullish"), tags.count("Bearish")
    return bull, bear, (bull / (bull + bear) if bull + bear else None)


def fetch_stocktwits(ticker: str, as_of: str, pages: int = 4) -> Feed:
    """The newest ``pages`` x 30 StockTwits messages and what they add up to.

    The public stream serves recent messages only, so for a past ``as_of`` the
    messages after it are dropped and what is left may be thin.
    """
    symbol = stocktwits_symbol(ticker)
    messages, cursor = [], None
    try:
        for _ in range(pages):
            data = _get_json(_ST_STREAM.format(symbol=symbol), params={"max": cursor} if cursor else None)
            page = data.get("messages") or []
            messages.extend(page)
            cursor = (data.get("cursor") or {}).get("max")
            if not page or not (data.get("cursor") or {}).get("more"):
                break
    except (requests.RequestException, ValueError) as exc:
        if not messages:
            return Feed("StockTwits", False, note=f"fetch failed ({type(exc).__name__})")
        logger.warning("StockTwits paging for %s stopped early: %s", symbol, exc)

    # ``as_of`` is a local date: a run for today reads up to now, not to UTC midnight.
    cutoff = datetime.strptime(as_of, "%Y-%m-%d").astimezone(UTC) + timedelta(days=1)
    if not is_historical(as_of):
        cutoff = max(cutoff, datetime.now(UTC) + timedelta(minutes=1))
    messages = [m for m in messages if (t := _st_time(m)) and t < cutoff]
    if not messages:
        return Feed("StockTwits", True, {"messages": 0}, note=f"no messages for ${symbol} up to {as_of}")

    times = [_st_time(m) for m in messages]
    half = len(messages) // 2
    _, _, share_new = _bull_share(messages[:half])
    _, _, share_old = _bull_share(messages[half:])
    bull, bear, share = _bull_share(messages)
    authors = Counter((m.get("user") or {}).get("username", "?") for m in messages)
    co_mentions = Counter(
        s.get("symbol") for m in messages for s in (m.get("symbols") or []) if s.get("symbol") != symbol
    )
    likes = [((m.get("likes") or {}).get("total") or 0) for m in messages]
    replies = [((m.get("conversation") or {}).get("replies") or 0) for m in messages]
    span_h = (times[0] - times[-1]).total_seconds() / 3600
    rate = _rate_per_hour(times)

    metrics = {
        "messages": len(messages),
        "span_hours": round(span_h, 1),
        "msgs_per_day": round(rate * 24, 1) if rate else None,
        "last_24h_vs_prior_daily": _day_over_days(times, min(cutoff, datetime.now(UTC))),
        "bullish": bull,
        "bearish": bear,
        "bull_share_labelled": round(share, 2) if share is not None else None,
        "bull_share_shift": round(share_new - share_old, 2) if share_new is not None and share_old is not None else None,
        "unique_authors": len(authors),
        "top5_author_share": round(sum(n for _, n in authors.most_common(5)) / len(messages), 2),
        "likes": sum(likes),
        "replies": sum(replies),
        "co_mentioned": [f"{s}({n})" for s, n in co_mentions.most_common(6)],
        "themes": themes([m.get("body") or "" for m in messages], {symbol.lower(), ticker.lower()}),
    }

    def line(m):
        tag = ((m.get("entities") or {}).get("sentiment") or {}).get("basic") or "no-label"
        who = (m.get("user") or {}).get("username", "?")
        engagement = f" · {(m.get('likes') or {}).get('total') or 0} likes" if (m.get("likes") or {}).get("total") else ""
        return f"- [{m.get('created_at', '')} · @{who} · {tag}{engagement}] {_clip(m.get('body'), 240)}"

    most_liked = sorted(messages, key=lambda m: -((m.get("likes") or {}).get("total") or 0))[:6]
    newest = [m for m in messages if m not in most_liked][:14]
    posts = ["Most-liked messages:", *map(line, most_liked), "Newest messages:", *map(line, newest)]
    hours = Counter(t.strftime("%Y-%m-%dT%H:00Z") for t in times)
    peak, n = hours.most_common(1)[0]
    timeline = [{"at": peak, "kind": "social", "source": "StockTwits",
                 "text": f"busiest hour: {n} of the {len(messages)} messages read"
                         + (f"; {round(100 * share)}% of tagged bullish" if share is not None else "")}]
    if most_liked and ((most_liked[0].get("likes") or {}).get("total") or 0) >= 5:
        top = most_liked[0]
        timeline.append({"at": top.get("created_at", ""), "kind": "social", "source": "StockTwits",
                         "text": f"most-liked post ({(top.get('likes') or {}).get('total')} likes): "
                                 f"{_clip(top.get('body'), 140)}"})
    return Feed("StockTwits", True, metrics, posts, timeline=timeline)


_trending_cache: tuple[float, list[dict]] | None = None
_trending_lock = threading.Lock()


def stocktwits_trending() -> list[dict]:
    """StockTwits' trending symbols, cached for ten minutes; [] when unreachable."""
    global _trending_cache
    with _trending_lock:
        if _trending_cache and time.time() - _trending_cache[0] < 600:
            return _trending_cache[1]
        try:
            symbols = _get_json(_ST_TRENDING).get("symbols") or []
        except (requests.RequestException, ValueError) as exc:
            logger.warning("StockTwits trending unavailable: %s", exc)
            return []
        rows = [{
            "symbol": s.get("symbol"),
            "rank": s.get("rank") or i + 1,
            "score": s.get("trending_score"),
            "title": s.get("title"),
            "instrument_class": s.get("instrument_class"),
            "region": s.get("region"),
            "summary": (s.get("trends") or {}).get("summary") or "",
        } for i, s in enumerate(symbols)]
        _trending_cache = (time.time(), rows)
        return rows


def trending_entry(ticker: str) -> dict | None:
    symbol = stocktwits_symbol(ticker)
    return next((row for row in stocktwits_trending() if row["symbol"] == symbol), None)


# ---------------------------------------------------------------------- Reddit

_REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
_REDDIT_API = "https://oauth.reddit.com"
_reddit_token: tuple[float, str] | None = None
# A refused token is not asked for again for five minutes: wrong keys would
# otherwise cost two failed requests per ticker.
_reddit_refused: tuple[float, Exception] | None = None
_reddit_lock = threading.Lock()


def reddit_api_configured() -> bool:
    return bool(os.getenv("REDDIT_CLIENT_ID") and os.getenv("REDDIT_CLIENT_SECRET"))


def _reddit_bearer() -> str:
    """An app-only OAuth token, reused until shortly before it expires."""
    global _reddit_token, _reddit_refused
    with _reddit_lock:
        if _reddit_token and time.time() < _reddit_token[0]:
            return _reddit_token[1]
        if _reddit_refused and time.time() < _reddit_refused[0]:
            raise _reddit_refused[1]
        try:
            return _new_reddit_token()
        except (requests.RequestException, ValueError) as exc:
            _reddit_refused = (time.time() + 300, exc)
            raise


def _new_reddit_token() -> str:
    global _reddit_token
    response = requests.post(
        _REDDIT_TOKEN_URL,
        auth=(os.environ["REDDIT_CLIENT_ID"], os.environ["REDDIT_CLIENT_SECRET"]),
        data={"grant_type": "client_credentials"},
        headers={"User-Agent": UA},
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    body = response.json()
    if "access_token" not in body:
        # Reddit answers a bad grant with 200 and an error body.
        raise ValueError(f"Reddit token refused: {body.get('error', 'no token in response')}")
    _reddit_token = (time.time() + int(body.get("expires_in", 3600)) - 60, body["access_token"])
    return _reddit_token[1]


def reddit_api_get(path: str, params: dict) -> dict | list:
    return _get_json(f"{_REDDIT_API}{path}", params={**params, "raw_json": 1},
                     headers={"Authorization": f"bearer {_reddit_bearer()}"})


def _reddit_daily(created: list[float], as_of: str) -> list[str]:
    # Local days, like ``as_of`` itself: by UTC days, a US evening's posts land on tomorrow.
    days = Counter(datetime.fromtimestamp(t).strftime("%m-%d") for t in created if t)
    end = datetime.strptime(as_of, "%Y-%m-%d")
    return [f"{(end - timedelta(days=d)).strftime('%m-%d')}:{days.get((end - timedelta(days=d)).strftime('%m-%d'), 0)}"
            for d in range(6, -1, -1)]


def fetch_reddit(ticker: str, as_of: str, subreddits: tuple[str, ...] | None = None, name: str = "") -> Feed:
    """A week of Reddit posts mentioning ``ticker`` through the API when configured, else today's hot posts."""
    subreddits = tuple(subreddits or reddit_rss.subreddits_for(ticker))
    query = crypto_base(ticker) or ticker
    if reddit_api_configured():
        try:
            return _reddit_via_api(query, as_of, subreddits, name)
        except (requests.RequestException, ValueError, KeyError) as exc:
            reason = describe_failure(exc)
            logger.warning("Reddit API failed for %s (%s); using hot posts instead", ticker, reason)
            feed = _reddit_via_rss(query, as_of, subreddits, name)
            feed.note = f"Reddit API failed: {reason}; read today's hot posts instead. {feed.note}".strip()
            return feed
    return _reddit_via_rss(query, as_of, subreddits, name)


def _in_week(created: float | None, as_of: str) -> bool:
    if not created:
        return False
    # ``as_of`` is a local date; a run for today reads up to now, not to UTC midnight.
    end = datetime.strptime(as_of, "%Y-%m-%d").astimezone(UTC) + timedelta(days=1)
    if not is_historical(as_of):
        end = max(end, datetime.now(UTC))
    return end - timedelta(days=7) <= datetime.fromtimestamp(created, tz=UTC) < end


def _reddit_url(p: dict) -> str:
    """Absolute Reddit permalink from an API or RSS post dict."""
    perm = p.get("permalink") or p.get("url") or ""
    if perm.startswith("http"):
        return perm
    return f"https://www.reddit.com{perm}" if perm else ""


def _reddit_via_api(query: str, as_of: str, subreddits: tuple[str, ...], name: str = "") -> Feed:
    if _beyond_search_reach(as_of):
        return Feed("Reddit (API)", False, note=f"Reddit search reaches back 7 days from today, not to {as_of}")
    word = name.split()[0] if name else ""
    q = f'{query} OR "{word}"' if len(word) >= 5 else query
    listing = reddit_api_get(f"/r/{'+'.join(subreddits)}/search",
                             {"q": q, "restrict_sr": 1, "sort": "new", "t": "week", "limit": 100})
    # Search matches loosely; keep the posts that name the symbol or the company.
    posts = [c["data"] for c in listing["data"]["children"]
             if _in_week(c["data"].get("created_utc"), as_of)
             and mentions(query.upper(), f"{c['data'].get('title') or ''} {c['data'].get('selftext') or ''}", name)]
    label = ", ".join(f"r/{s}" for s in subreddits)
    if not posts:
        return Feed("Reddit (API)", True, {"posts": 0}, note=f"no posts naming {query} across {label} this week")

    authors = Counter(p.get("author") for p in posts)
    metrics = {
        "posts": len(posts),
        "posts_per_day": _reddit_daily([p.get("created_utc") for p in posts], as_of),
        "total_score": sum(p.get("score") or 0 for p in posts),
        "total_comments": sum(p.get("num_comments") or 0 for p in posts),
        "median_upvote_ratio": round(sorted(p.get("upvote_ratio") or 0 for p in posts)[len(posts) // 2], 2),
        "unique_authors": len(authors),
        "by_subreddit": [f"{s}({n})" for s, n in Counter(p.get("subreddit") for p in posts).most_common()],
    }
    busiest = sorted(posts, key=lambda p: -(p.get("num_comments") or 0))[:3]
    lines, comment_texts = [], []
    top_threads = []
    for p in busiest:
        url = _reddit_url(p)
        top_threads.append({
            "subreddit": p.get("subreddit") or "", "title": _clip(p.get("title"), 160),
            "score": p.get("score") or 0, "comments": p.get("num_comments") or 0, "url": url,
            "at": datetime.fromtimestamp(p["created_utc"], tz=UTC).strftime("%Y-%m-%d"),
        })
        link = f" {url}" if url else ""
        lines.append(f"- Thread r/{p.get('subreddit')} [{datetime.fromtimestamp(p['created_utc'], tz=UTC):%Y-%m-%d}"
                     f" · score {p.get('score')} · {p.get('num_comments')} comments · "
                     f"{round(100 * (p.get('upvote_ratio') or 0))}% upvoted] {_clip(p.get('title'), 160)}{link}"
                     + (f"\n    body: {_clip(p.get('selftext'), 300)}" if p.get("selftext") else ""))
        try:
            thread = reddit_api_get(f"/comments/{p['id']}", {"sort": "top", "limit": 12, "depth": 1})
            comments = [c["data"] for c in thread[1]["data"]["children"] if c.get("kind") == "t1"]
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            lines.append(f"    <top comments unavailable: {type(exc).__name__}>")
            continue
        for c in comments[:8]:
            comment_texts.append(c.get("body") or "")
            lines.append(f"    · comment (score {c.get('score')}): {_clip(c.get('body'), 220)}")
    others = [p for p in sorted(posts, key=lambda p: -(p.get("score") or 0)) if p not in busiest][:10]
    lines.append("Other top posts by score:")
    lines.extend(f"- [{datetime.fromtimestamp(p['created_utc'], tz=UTC):%Y-%m-%d} · r/{p.get('subreddit')} · "
                 f"score {p.get('score')} · {p.get('num_comments')} comments] {_clip(p.get('title'), 160)}"
                 + (f" {_reddit_url(p)}" if _reddit_url(p) else "")
                 for p in others)
    metrics["themes"] = themes([f"{p.get('title')} {p.get('selftext')}" for p in posts] + comment_texts,
                               {query.lower()})
    metrics["top_threads"] = top_threads
    timeline = [{"at": datetime.fromtimestamp(p["created_utc"], tz=UTC).strftime("%Y-%m-%dT%H:%MZ"), "kind": "social",
                 "source": f"Reddit r/{p.get('subreddit')}",
                 "text": f"{_clip(p.get('title'), 120)} ({p.get('num_comments')} comments)",
                 "url": _reddit_url(p)} for p in busiest[:2]]
    return Feed("Reddit (API)", True, metrics, lines, note=f"searched {label}", timeline=timeline)


# Without API keys the run used to read one hot.rss listing for discovery. Reddit
# now answers that URL with HTTP 404 (Atom "Not Found"), so keyless Reddit is a
# gap pointing at the free script-app keys — not a silent empty board.
HOT_SUBREDDITS = ("wallstreetbets", "stocks", "investing", "options", "StockMarket", "pennystocks")
_HOT_RSS = "https://www.reddit.com/r/{subs}/hot.rss?limit=100"
_REDDIT_RSS_RETIRED_NOTE = (
    "Reddit public RSS is retired; set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET "
    "(free script app at reddit.com/prefs/apps) for search and comments"
)
_REDDIT_RSS_RATE_NOTE = (
    "Reddit listing failed or rate-limited (about 1 request a minute); "
    "set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET for the API"
)
_REDDIT_RSS_FAIL_NOTE = (
    "Reddit listing unreachable; set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET "
    "(free script app at reddit.com/prefs/apps) for search and comments"
)
_hot_lock = threading.Lock()
_hot_cache: tuple[float, list[dict] | None] | None = None
_hot_rss_gap: str | None = None  # "retired" | "rate-limited" | "failed" | None


def reddit_keyless_unavailable_note() -> str:
    """Gap text when hot posts could not be read without the Reddit API."""
    if _hot_rss_gap == "retired":
        return _REDDIT_RSS_RETIRED_NOTE
    if _hot_rss_gap == "rate-limited":
        return _REDDIT_RSS_RATE_NOTE
    return _REDDIT_RSS_FAIL_NOTE


def reddit_hot_posts() -> list[dict] | None:
    """The hot posts across ``HOT_SUBREDDITS`` (API when configured, else RSS); None when unreachable."""
    global _hot_cache
    with _hot_lock:
        if _hot_cache and time.time() - _hot_cache[0] < 900:
            return _hot_cache[1]
        posts = None
        if reddit_api_configured():
            try:
                listing = reddit_api_get(f"/r/{'+'.join(HOT_SUBREDDITS)}/hot", {"limit": 100})
                posts = [{"title": c["data"].get("title") or "", "selftext": c["data"].get("selftext") or "",
                          "created_utc": c["data"].get("created_utc"), "subreddit": c["data"].get("subreddit"),
                          "score": c["data"].get("score"), "num_comments": c["data"].get("num_comments"),
                          "permalink": c["data"].get("permalink") or ""}
                         for c in listing["data"]["children"]]
            except (requests.RequestException, ValueError, KeyError) as exc:
                logger.warning("Reddit API hot listing failed: %s", exc)
        if posts is None:
            posts = _hot_via_rss()
        # Cache successes and permanent RSS retirement; do not pin transient failures
        # for 15 minutes under a stale rate-limit note.
        if posts is not None or _hot_rss_gap == "retired":
            _hot_cache = (time.time(), posts)
        return posts


def _hot_via_rss(retry: bool = True) -> list[dict] | None:
    global _hot_rss_gap
    url = _HOT_RSS.format(subs="+".join(HOT_SUBREDDITS))
    try:
        response = requests.get(url, headers={"User-Agent": UA}, timeout=_TIMEOUT)
        if response.status_code == 404:
            _hot_rss_gap = "retired"
            logger.warning("Reddit hot RSS returned 404 (public RSS retired); not retrying")
            return None
        if response.status_code == 429 and retry:
            wait = min(float(response.headers.get("Retry-After") or 60), 60)
            logger.warning("Reddit hot RSS rate-limited; waiting %.0fs once", wait)
            time.sleep(wait)
            return _hot_via_rss(retry=False)
        if response.status_code == 429:
            _hot_rss_gap = "rate-limited"
            logger.warning("Reddit hot RSS still rate-limited after one retry")
            return None
        response.raise_for_status()
        root = ET.fromstring(response.content[:5_000_000])
    except (requests.RequestException, ET.ParseError, ValueError) as exc:
        _hot_rss_gap = "failed"
        logger.warning("Reddit hot RSS failed: %s", exc)
        return None
    _hot_rss_gap = None
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    posts = []
    for entry in root.findall("atom:entry", ns):
        def text(tag, entry=entry):
            el = entry.find(f"atom:{tag}", ns)
            return (el.text or "") if el is not None else ""
        category = entry.find("atom:category", ns)
        link_el = entry.find("atom:link", ns)
        href = (link_el.get("href") or "") if link_el is not None else ""
        posts.append({
            "title": text("title"),
            "selftext": reddit_rss._strip_html(text("content")),
            "created_utc": reddit_rss._iso_to_timestamp(text("published") or None),
            "subreddit": category.get("term") if category is not None else "",
            "permalink": href,
            "url": href,
        })
    return posts


def mentions(ticker: str, text: str, name: str = "") -> bool:
    """Whether ``text`` names ``ticker`` as a symbol (or the company by its first name word)."""
    if re.search(rf"(?<![A-Za-z0-9])\$?{re.escape(ticker)}(?![A-Za-z0-9])", text):
        return True
    word = name.split()[0] if name else ""
    return len(word) >= 5 and re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE) is not None


def _reddit_via_rss(query: str, as_of: str, subreddits: tuple[str, ...], name: str = "") -> Feed:
    posts = reddit_hot_posts()
    label = "Reddit (hot posts)"
    if posts is None:
        return Feed(label, False, note=reddit_keyless_unavailable_note())
    note = (f"today's {len(posts)} hot posts across {', '.join('r/' + s for s in HOT_SUBREDDITS)}, "
            "not a week of search; no comments")
    if not reddit_api_configured():
        note += " (set REDDIT_CLIENT_ID/REDDIT_CLIENT_SECRET for search, scores and comment threads)"
    hits = [p for p in posts if mentions(query.upper(), f"{p['title']} {p['selftext']}", name)]
    metrics = {
        "hot_posts_mentioning": len(hits),
        "hot_posts_read": len(posts),
        "share_of_hot_pct": round(100 * len(hits) / len(posts), 1) if posts else 0.0,
        "by_subreddit": [f"{s}({n})" for s, n in Counter(p.get("subreddit") for p in hits).most_common()],
    }
    if hits:
        metrics["themes"] = themes([f"{p['title']} {p['selftext']}" for p in hits], {query.lower()})
    busiest = sorted(hits, key=lambda p: -(p.get("num_comments") or p.get("score") or 0))[:3]
    metrics["top_threads"] = [{
        "subreddit": p.get("subreddit") or "", "title": _clip(p.get("title"), 160),
        "score": p.get("score") or 0, "comments": p.get("num_comments") or 0,
        "url": _reddit_url(p),
        "at": (datetime.fromtimestamp(p["created_utc"], tz=UTC).strftime("%Y-%m-%d")
               if p.get("created_utc") else ""),
    } for p in busiest]
    lines = []
    for p in hits[:12]:
        url = _reddit_url(p)
        lines.append(f"- [r/{p.get('subreddit')}] {_clip(p.get('title'), 160)}"
                     + (f" {url}" if url else "")
                     + (f"\n    excerpt: {_clip(p.get('selftext'), 260)}" if p.get("selftext") else ""))
    timeline = [{"at": datetime.fromtimestamp(p["created_utc"], tz=UTC).strftime("%Y-%m-%dT%H:%MZ"), "kind": "social",
                 "source": f"Reddit r/{p.get('subreddit')}", "text": _clip(p.get("title"), 120),
                 "url": _reddit_url(p)}
                for p in busiest[:2] if p.get("created_utc")]
    return Feed(label, True, metrics, lines, note=note, timeline=timeline)


# --------------------------------------------------------------------------- X

_X_SEARCH = "https://api.x.com/2/tweets/search/recent"


def x_configured() -> bool:
    return bool(os.getenv("X_BEARER_TOKEN"))


def fetch_x(ticker: str, as_of: str) -> Feed:
    """The newest 100 posts with the cashtag on X; needs ``X_BEARER_TOKEN`` (a paid API plan)."""
    if not x_configured():
        return Feed("X", False, note="not configured (set X_BEARER_TOKEN; needs a paid X API plan)")
    if _beyond_search_reach(as_of):
        return Feed("X", False, note=f"X recent search reaches back 7 days from today, not to {as_of}")
    symbol = crypto_base(ticker) or ticker.upper()
    params = {
        "query": f"${symbol} -is:retweet lang:en",
        "max_results": 100,
        "tweet.fields": "created_at,public_metrics,author_id",
    }
    if is_historical(as_of):
        end = datetime.strptime(as_of, "%Y-%m-%d").replace(tzinfo=UTC) + timedelta(days=1)
        params["end_time"] = end.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        data = _get_json(_X_SEARCH, params=params,
                         headers={"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"})
    except (requests.RequestException, ValueError) as exc:
        return Feed("X", False, note=f"fetch failed: {describe_failure(exc)}")
    tweets = [t for t in data.get("data") or [] if t.get("created_at")]
    if not tweets:
        return Feed("X", True, {"posts": 0}, note=f"no recent posts with ${symbol}")

    times = sorted((datetime.fromisoformat(t["created_at"].replace("Z", "+00:00")) for t in tweets), reverse=True)
    rate = _rate_per_hour(times)

    def engagement(t):
        m = t.get("public_metrics") or {}
        return (m.get("like_count") or 0) + 2 * (m.get("retweet_count") or 0) + (m.get("reply_count") or 0)

    authors = Counter(t.get("author_id") for t in tweets)
    metrics = {
        "posts": len(tweets),
        "posts_per_day": round(rate * 24, 1) if rate else None,
        "unique_authors": len(authors),
        "top5_author_share": round(sum(n for _, n in authors.most_common(5)) / len(tweets), 2),
        "engagement_total": sum(engagement(t) for t in tweets),
        "themes": themes([t.get("text") or "" for t in tweets], {symbol.lower()}),
    }
    top = sorted(tweets, key=lambda t: -engagement(t))[:12]
    lines = [f"- [{t.get('created_at')} · engagement {engagement(t)}] {_clip(t.get('text'), 240)}" for t in top]
    return Feed("X", True, metrics, lines)


def log_scale(value: float | None, full: float) -> float:
    """``value`` on a 0..1 log scale where ``full`` maps to 1."""
    if not value or value <= 0:
        return 0.0
    return min(1.0, math.log10(1 + value) / math.log10(1 + full))
