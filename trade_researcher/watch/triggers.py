"""Where a catalyst first shows: each detector polls one source and names the tickers it points at.

* Hype spike: ApeWisdom tickers whose Reddit/4chan mentions are at least 3× their
  own baseline (with a floor count), ranked by hype score not raw volume.
* StockTwits: a symbol entering the top 15 trending.
* Reddit: a symbol named in three or more of the trading subreddits' hot posts.
* Massive movers: today's top gainers and losers, real listed stocks over $5 with volume.
* Massive news: a company's own press release on a wire, or two or more articles in two hours.
* SEC: an 8-K with a material item, from EDGAR's live feed.
* Trump: new posts on Truth Social (through the trumpstruth.org archive feed, since
  Truth Social blocks direct reads); a quick model names the tickers a post concerns.
* X: new posts from followed accounts (``x_accounts.json``), with ``X_BEARER_TOKEN``.
* Consumers: App Store climbers and Wikipedia brand spikes (``consumer.py``).

Each detector returns :class:`Trigger` objects with a key; the loop alerts on a
key once. A detector that fails returns nothing and logs why, so one dead
source never stops the loop.
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import defusedxml.ElementTree as ET
import requests
from pydantic import BaseModel, Field

from trade_researcher.dataflows.config import get_config
from trade_researcher.dataflows.sources import massive, social
from trade_researcher.dataflows.sources.events import ITEMS_8K
from trade_researcher.dataflows.vendors import sec_edgar
from trade_researcher.desk import discover
from trade_researcher.desk.structured import NO_EXTERNAL_TOOLS, bind_structured, invoke_structured

logger = logging.getLogger(__name__)


@dataclass
class Trigger:
    ticker: str
    source: str
    headline: str
    key: str
    at: datetime = field(default_factory=lambda: datetime.now(UTC))
    url: str = ""
    # A post's claimed effect, when a model read it: "up", "down" or "unclear".
    direction: str = ""
    # Optional ranking weight (e.g. a hype score); higher goes first in the shortlist.
    weight: int = 0


# --------------------------------------------------------------- symbol lists

_valid: set[str] | None = None
_by_cik: dict[str, str] | None = None
_names: dict[str, str] | None = None


def valid_tickers() -> set[str]:
    """US-listed operating companies (SEC's ticker map), plus the common sector and index ETFs."""
    global _valid
    if _valid is None:
        _valid = discover._sec_tickers() | ETFS
    return _valid


def company_name(ticker: str) -> str:
    """The filer's name for ``ticker`` from SEC's map, or '' when unknown."""
    global _names
    if _names is None:
        try:
            table = sec_edgar._cached_json(sec_edgar._TICKERS_URL, "company_tickers.json")
            _names = {e["ticker"].upper(): e.get("title") or "" for e in table.values()}
        except Exception:  # noqa: BLE001
            _names = {}
    return _names.get(ticker.upper(), "")


def ticker_for_cik(cik: str) -> str | None:
    global _by_cik
    if _by_cik is None:
        try:
            table = sec_edgar._cached_json(sec_edgar._TICKERS_URL, "company_tickers.json")
            _by_cik = {}
            for entry in table.values():  # the first listing per filer is its main class
                _by_cik.setdefault(str(int(entry["cik_str"])), entry["ticker"].upper())
        except Exception as exc:  # noqa: BLE001
            logger.warning("SEC ticker map unavailable: %s", exc)
            return None
    return _by_cik.get(str(int(cik)))


ETFS = set("""SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLY XLP XLU XLB XLRE XLC SMH SOXX XBI IBB KRE KBE XRT XHB ITB
GDX GDXJ SLV GLD USO UNG TLT HYG LQD EEM FXI KWEB EWJ EWZ EWW INDA ARKK JETS TAN ICLN LIT URA COPX""".split())  # noqa: SIM905 - a symbol list reads best as text


# --------------------------------------------------------------- Hype spikes

HYPE_SOURCE = "Hype spike"
# Mentions at least this multiple of the stock's own baseline, with a floor count.
HYPE_MIN_X = 3.0
HYPE_MIN_MENTIONS = 8


def hype_spikes(min_x: float = HYPE_MIN_X, min_mentions: int = HYPE_MIN_MENTIONS) -> list[Trigger]:
    """Tickers whose Reddit/4chan talk is unusual for them, from ApeWisdom.

    Ranked by how large the multiple is (and the absolute count), not by raw
    volume, so a small cap at 35× outranks a mega-cap at 1.1×.
    """
    from trade_researcher.dataflows.sources import hype as hype_src

    board = hype_src.fetch_apewisdom()
    if not board.available:
        return []
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    valid = valid_tickers()
    out = []
    for ticker, row in board.rows.items():
        if ticker not in valid or row.mentions < min_mentions:
            continue
        reading = hype_src.baseline(ticker, board)
        multiple = reading.get("multiple") or 0
        if multiple < min_x:
            continue
        # Velocity-led weight: a 35× name beats a 3× name even with fewer raw mentions.
        breadth = min(len(reading.get("communities") or []), 3)
        weight = min(100, int(50 * min(multiple, 20) / 20) + min(row.mentions, 40) + breadth * 5)
        communities = ", ".join(reading.get("communities") or []) or "Reddit/4chan"
        out.append(Trigger(
            ticker, HYPE_SOURCE,
            f"{multiple}× its usual talk ({row.mentions} mentions vs {reading['baseline']} "
            f"{reading['baseline_source']}; {communities})",
            f"hy:{ticker}:{today}", weight=weight,
        ))
    out.sort(key=lambda t: (-t.weight, t.ticker))
    return out[:40]


# --------------------------------------------------------------- StockTwits

def stocktwits(top: int = 15) -> list[Trigger]:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    out = []
    for row in social.stocktwits_trending()[:top]:
        symbol = row.get("symbol") or ""
        if row.get("instrument_class") not in (None, "Stock", "ETF") or symbol not in valid_tickers():
            continue
        why = row.get("summary") or "no summary given"
        out.append(Trigger(symbol, "StockTwits trending", f"#{row['rank']} trending: {social._clip(why, 200)}",
                           f"st:{symbol}:{today}"))
    return out


# ------------------------------------------------------------------- Reddit

def reddit(min_posts: int = 3) -> list[Trigger]:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    counts = discover.reddit_mentions(valid_tickers())
    return [Trigger(t, "Reddit hot posts", f"named in {n} hot posts across the trading subreddits", f"rd:{t}:{today}")
            for t, n in counts.most_common(15) if n >= min_posts]


# ------------------------------------------------------------ Massive movers

def movers(min_move: float = 8.0, min_price: float = 5.0, min_volume: float = 500_000) -> list[Trigger]:
    if not massive.configured():
        return []
    out = []
    for side in ("gainers", "losers"):
        try:
            rows = massive.get(f"/v2/snapshot/locale/us/markets/stocks/{side}").get("tickers") or []
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Massive %s unavailable: %s", side, social.describe_failure(exc))
            continue
        for r in rows:
            ticker, day = r.get("ticker") or "", r.get("day") or {}
            change, price, volume = r.get("todaysChangePerc") or 0, day.get("c") or 0, day.get("v") or 0
            if ticker not in valid_tickers() or abs(change) < min_move or price < min_price or volume < min_volume:
                continue
            stamp = datetime.fromtimestamp((r.get("updated") or 0) / 1e9, tz=UTC).strftime("%Y-%m-%d")
            prev = (r.get("prevDay") or {}).get("v") or 0
            rel = f", {volume / prev:.1f}x yesterday's volume" if prev else ""
            out.append(Trigger(ticker, "Massive movers", f"{change:+.1f}% at ${price:,.2f} on {volume:,.0f} shares{rel}",
                               f"mv:{ticker}:{stamp}"))
    return out


# -------------------------------------------------------------- Massive news

_WIRES = ("globenewswire", "pr newswire", "business wire", "accesswire", "newsfile")
# Law firms advertising class actions fill the wires; none of it is a catalyst.
_LAW_FIRM_SPAM = re.compile(r"class action|securities fraud|investors? (?:who|that) (?:lost|purchased)|shareholder "
                            r"alert|investor alert|law firm|lead plaintiff|application deadline|investigation on "
                            r"behalf|reminds investors|encourages investors|esq\.", re.IGNORECASE)
# Calendar notices: a date for a report or a conference slot is not news.
_ROUTINE = re.compile(r"\bto (?:release|report|announce|host|hold|present|participate|webcast)\b.*\b(?:results|"
                      r"earnings|call|conference|webcast|summit)\b|\bconference call\b|\bto present at\b|"
                      r"\bdeclares? (?:quarterly|monthly|regular) (?:cash )?dividend", re.IGNORECASE)


def news(window_hours: int = 2) -> list[Trigger]:
    """A company's own press release, or a ticker in two or more articles, in the last ``window_hours``."""
    if not massive.configured():
        return []
    since = datetime.now(UTC) - timedelta(hours=window_hours)
    try:
        articles = massive.get("/v2/reference/news", {
            "order": "desc", "sort": "published_utc", "limit": 200,
            "published_utc.gte": since.strftime("%Y-%m-%dT%H:%M:%SZ")}).get("results") or []
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Massive news unavailable: %s", social.describe_failure(exc))
        return []
    return news_triggers(articles, valid_tickers())


def news_triggers(articles: list[dict], valid: set[str]) -> list[Trigger]:
    by_ticker: dict[str, list[dict]] = defaultdict(list)
    for a in articles:
        if _LAW_FIRM_SPAM.search(a.get("title") or "") or _ROUTINE.search(a.get("title") or ""):
            continue
        tickers = [t for t in a.get("tickers") or [] if t in valid]
        if 1 <= len(tickers) <= 4:  # a roundup naming a dozen companies is about none of them
            for t in tickers:
                by_ticker[t].append(a)
    out = []
    for ticker, items in by_ticker.items():
        wire = next((a for a in items if _is_own_release(a, ticker)), None)
        publishers = {(a.get("publisher") or {}).get("name") for a in items}
        if not wire and (len(items) < 2 or len(publishers) < 2):
            continue
        lead = wire or items[0]
        tone = next((i.get("sentiment") for i in lead.get("insights") or [] if i.get("ticker") == ticker), None)
        label = "press release" if wire else f"{len(items)} articles from {len(publishers)} publishers"
        out.append(Trigger(ticker, "Massive news", f"{label}: {social._clip(lead.get('title'), 180)}"
                           + (f" (tone {tone})" if tone else ""), f"nw:{ticker}:{lead.get('id') or lead.get('title')}",
                           url=lead.get("article_url") or ""))
    return out


def _is_own_release(article: dict, ticker: str) -> bool:
    """A wire release by the company itself: its name opens the title (Massive tags others' releases too)."""
    publisher = ((article.get("publisher") or {}).get("name") or "").lower()
    if not any(w in publisher for w in _WIRES) or len(article.get("tickers") or []) > 2:
        return False
    from trade_researcher.dataflows.sources.consumer import core_words

    words = core_words(company_name(ticker))
    return bool(words) and words[0].strip(".") in (article.get("title") or "").lower()


# ------------------------------------------------------------------- SEC 8-K

_SEC_FEED = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&company=&dateb=&owner=include"
             "&start=0&count=100&output=atom")
_ATOM = {"a": "http://www.w3.org/2005/Atom"}
# Blank-check companies file "material agreement" 8-Ks as a matter of course while their price sits at the trust value.
_SPAC = re.compile(r"\bacquisition (?:corp|corporation|co|company|inc)\b|\bspac\b|\bblank check\b", re.IGNORECASE)
# 8-K items that usually move a stock on their own. Left out because they are mostly routine
# when alone: 2.03 new debt, 3.02 unregistered sale, 4.01 auditor change, 5.02 officer change,
# 8.01 other events; a run on a ticker still reads them.
TRIGGER_ITEMS = {"1.01", "1.02", "1.03", "1.05", "2.01", "2.02", "2.04", "2.06", "3.01", "4.02", "5.01"}


def sec_8k() -> list[Trigger]:
    try:
        response = requests.get(_SEC_FEED, headers={"User-Agent": sec_edgar._user_agent()}, timeout=20)
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.RequestException, ET.ParseError) as exc:
        logger.warning("SEC live feed unavailable: %s", exc)
        return []
    return sec_triggers(root)


def sec_triggers(root: ET.Element) -> list[Trigger]:
    out = []
    for entry in root.findall("a:entry", _ATOM):
        title = entry.findtext("a:title", "", _ATOM)
        match = re.search(r"^(8-K\S*) - (.+?) \((\d{10})\)", title)
        if not match:
            continue
        ticker = ticker_for_cik(match.group(3))
        summary = html.unescape(entry.findtext("a:summary", "", _ATOM))
        items = re.findall(r"Item (\d\.\d\d)", summary)
        material = [i for i in items if i in TRIGGER_ITEMS]
        if not ticker or not material or _SPAC.search(match.group(2)):
            continue
        link = entry.find("a:link", _ATOM)
        what = "; ".join(f"{i} {ITEMS_8K.get(i, '')}" for i in material)
        out.append(Trigger(ticker, "SEC 8-K", f"{match.group(1)} by {match.group(2)}: {what}",
                           f"sec:{entry.findtext('a:id', title, _ATOM)}",
                           url=link.get("href") if link is not None else ""))
    return out


# ------------------------------------------------- posts that move markets

class PostImpact(BaseModel):
    market_moving: bool = Field(description="Whether the post could plausibly move specific US-listed stocks")
    tickers: list[str] = Field(default_factory=list, max_length=6,
                               description="US tickers most directly affected (companies named, or the sector ETF "
                                           "for a sector-wide policy); empty if none")
    direction: str = Field(description="'up', 'down' or 'unclear' for the named tickers")
    why: str = Field(description="One sentence: what the post says that matters to these stocks")


def read_post(llm, author: str, text: str) -> PostImpact | None:
    """The tickers a post concerns, as a quick model reads it; None when the model gives no answer."""
    prompt = (f"A post by {author} was just published:\n\n\"{text}\"\n\n"
              "Does it name or clearly target companies, products, sectors or policies (tariffs, contracts, "
              "approvals, investigations, deals) that could move specific US-listed stocks in the next days? "
              "Name only tickers the post itself makes plausible; for a sector-wide policy use the sector ETF "
              "(e.g. XLV for pharma, SMH for chips). Political commentary with no market target is not "
              f"market-moving. {NO_EXTERNAL_TOOLS}")
    return invoke_structured(bind_structured(llm, PostImpact, "Post reader"), prompt, "Post reader")


def _post_triggers(llm, author: str, source: str, posts: list[tuple[str, str, str]]) -> list[Trigger]:
    """``posts`` as (id, text, url); a post that names no valid ticker gives nothing."""
    out = []
    for post_id, text, url in posts:
        tagged = [t for t in re.findall(r"\$([A-Z]{1,5})\b", text) if t in valid_tickers()]
        impact = read_post(llm, author, text) if llm is not None else None
        named = [t.upper() for t in (impact.tickers if impact and impact.market_moving else [])]
        for ticker in dict.fromkeys(tagged + [t for t in named if t in valid_tickers()]):
            why = impact.why if impact and impact.market_moving else "cashtag in the post"
            out.append(Trigger(ticker, source, f"{why} — \"{social._clip(text, 220)}\"", f"post:{post_id}:{ticker}",
                               url=url, direction=impact.direction if impact else ""))
    return out


# --------------------------------------------------------------------- Trump

_TRUMP_FEED = "https://www.trumpstruth.org/feed"


def trump_posts(since: datetime) -> list[tuple[str, str, str]]:
    """Trump's Truth Social posts published after ``since``, as (id, text, url), oldest first."""
    response = requests.get(_TRUMP_FEED, headers={"User-Agent": social.UA}, timeout=20)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    posts = []
    for item in root.iter("item"):
        when = parsedate_to_datetime(item.findtext("pubDate") or "")
        text = re.sub(r"<[^>]+>", " ", html.unescape(item.findtext("description") or item.findtext("title") or ""))
        text = " ".join(text.split())
        if when > since and len(text) >= 20:  # a bare link or image carries nothing to read
            posts.append((item.findtext("guid") or item.findtext("link") or text[:40], text, item.findtext("link") or ""))
    return list(reversed(posts))


def trump(llm, since: datetime) -> list[Trigger]:
    try:
        posts = trump_posts(since)
    except (requests.RequestException, ET.ParseError, TypeError, ValueError) as exc:
        logger.warning("Trump feed unavailable: %s", exc)
        return []
    return _post_triggers(llm, "Donald Trump on Truth Social", "Trump (Truth Social)", posts)


# ------------------------------------------------------------- X accounts

DEFAULT_X_ACCOUNTS = ["realDonaldTrump", "elonmusk", "WhiteHouse", "DeItaone", "FirstSquawk", "unusual_whales",
                      "zerohedge", "LiveSquawk", "Fxhedgers", "BillAckman", "chamath", "CathieDWood"]


def x_accounts() -> list[str]:
    """The accounts to follow: ``x_accounts.json`` (a list of handles) beside the brands file, else the defaults."""
    path = Path(get_config().get("brands_file") or "").with_name("x_accounts.json")
    try:
        handles = json.loads(path.read_text(encoding="utf-8"))
        return [h.lstrip("@") for h in handles if isinstance(h, str)] or DEFAULT_X_ACCOUNTS
    except (OSError, ValueError):
        return DEFAULT_X_ACCOUNTS


def x_posts(since_id: str | None) -> tuple[list[tuple[str, str, str, str]], str | None]:
    """New posts by the followed accounts, as (id, author, text, url), and the newest id seen."""
    query = " OR ".join(f"from:{h}" for h in x_accounts()) + " -is:retweet"
    params = {"query": query, "max_results": 100, "tweet.fields": "created_at,author_id",
              "expansions": "author_id", "user.fields": "username"}
    if since_id:
        params["since_id"] = since_id
    data = social._get_json(social._X_SEARCH, params=params,
                            headers={"Authorization": f"Bearer {os.environ['X_BEARER_TOKEN']}"})
    users = {u["id"]: u.get("username", "?") for u in (data.get("includes") or {}).get("users", [])}
    posts = [(t["id"], users.get(t.get("author_id"), "?"), t.get("text") or "",
              f"https://x.com/{users.get(t.get('author_id'), 'i')}/status/{t['id']}") for t in data.get("data") or []]
    newest = (data.get("meta") or {}).get("newest_id") or since_id
    return list(reversed(posts)), newest


def x_followed(llm, state: dict) -> list[Trigger]:
    if not social.x_configured():
        return []
    try:
        posts, newest = x_posts(state.get("x_since_id"))
    except (requests.RequestException, ValueError, KeyError) as exc:
        logger.warning("X followed accounts unavailable: %s", social.describe_failure(exc))
        return []
    first_poll = not state.get("x_since_id")
    state["x_since_id"] = newest
    if first_poll:
        return []  # the first poll sets the mark; what was posted before the loop started is not news to it
    out = []
    for post_id, author, text, url in posts:
        out += _post_triggers(llm, f"@{author} on X", f"X @{author}", [(post_id, text, url)])
    return out
