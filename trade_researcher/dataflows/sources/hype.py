"""Cross-platform hype counts: ApeWisdom mention boards (with saved baselines) and YouTube.

ApeWisdom (no key) ranks about 900 tickers by Reddit + 4chan mentions, each with
the count from 24 hours earlier. Every fetch saves a daily snapshot under the
cache so each ticker builds its own 7- and 30-day baseline; until history exists,
the 24h-ago count is the baseline.

YouTube (free ``YOUTUBE_API_KEY``) counts new videos about a ticker in the last
7 days and their views. The free quota covers about 100 searches a day, so only
shortlisted tickers are searched and results are cached for the day.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from trade_researcher.dataflows.config import get_config
from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.files import replace_file
from trade_researcher.dataflows.sources.social import UA, describe_failure

logger = logging.getLogger(__name__)

_APE = "https://apewisdom.io/api/v1.0/filter"
# Per-filter boards for Reddit-by-sub clarity (Trading News parity + options/4chan).
_COMMUNITIES = ("wallstreetbets", "stocks", "investing", "StockMarket", "Daytrading", "options", "4chan")
# Short labels for the report table.
SUB_LABELS = {
    "wallstreetbets": "WSB", "stocks": "stocks", "investing": "investing",
    "StockMarket": "StockMarket", "Daytrading": "Daytrading", "options": "options", "4chan": "4chan",
}
_YT = "https://www.googleapis.com/youtube/v3/search"
_TIMEOUT = 15
_PAGES_CAP = 12  # all-stocks is ~10 pages; keep a hard stop
_lock = threading.Lock()
_board_cache: tuple[float, ApeBoard] | None = None


@dataclass
class ApeRow:
    ticker: str
    name: str = ""
    mentions: int = 0
    mentions_24h_ago: int = 0
    upvotes: int = 0
    rank: int = 0
    rank_24h_ago: int | None = None
    communities: list[str] = field(default_factory=list)
    by_community: dict[str, int] = field(default_factory=dict)

    @property
    def change_x(self) -> float | None:
        """Mentions now as a multiple of 24h ago; None when there is no prior count."""
        if self.mentions_24h_ago <= 0:
            return None if self.mentions <= 0 else float(self.mentions)
        return round(self.mentions / self.mentions_24h_ago, 2)


@dataclass
class ApeBoard:
    as_of: str
    rows: dict[str, ApeRow] = field(default_factory=dict)
    note: str = ""

    @property
    def available(self) -> bool:
        return bool(self.rows)


def _cache_dir() -> Path:
    return Path(get_config()["data_cache_dir"]) / "hype"


def _get_json(url: str, *, params=None, timeout=_TIMEOUT):
    response = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _parse_row(raw: dict) -> ApeRow | None:
    ticker = (raw.get("ticker") or "").upper()
    if not ticker:
        return None
    return ApeRow(
        ticker=ticker,
        name=(raw.get("name") or "").replace("&amp;", "&"),
        mentions=int(raw.get("mentions") or 0),
        mentions_24h_ago=int(raw.get("mentions_24h_ago") or 0),
        upvotes=int(raw.get("upvotes") or 0),
        rank=int(raw.get("rank") or 0),
        rank_24h_ago=int(raw["rank_24h_ago"]) if raw.get("rank_24h_ago") is not None else None,
    )


def _fetch_filter(name: str) -> list[ApeRow]:
    """Every page of one ApeWisdom filter."""
    out, page = [], 1
    while page <= _PAGES_CAP:
        data = _get_json(f"{_APE}/{name}/page/{page}")
        batch = [r for raw in (data.get("results") or []) if (r := _parse_row(raw))]
        out.extend(batch)
        pages = int(data.get("pages") or 1)
        if page >= pages or not batch:
            break
        page += 1
    return out


def fetch_apewisdom(as_of: str | None = None, *, use_cache: bool = True) -> ApeBoard:
    """The full all-stocks board plus which communities each ticker appears in.

    Cached in memory for ten minutes and snapshotted to disk once per calendar day.
    """
    global _board_cache
    day = as_of or get_current_date()
    with _lock:
        if use_cache and _board_cache and _board_cache[1].as_of == day and time_fresh(_board_cache[0]):
            return _board_cache[1]
    try:
        rows = {r.ticker: r for r in _fetch_filter("all-stocks")}
        for community in _COMMUNITIES:
            try:
                for r in _fetch_filter(community):
                    if r.ticker not in rows:
                        continue
                    if community not in rows[r.ticker].communities:
                        rows[r.ticker].communities.append(community)
                    rows[r.ticker].by_community[community] = r.mentions
            except (requests.RequestException, ValueError, TypeError) as exc:
                logger.warning("ApeWisdom %s unavailable: %s", community, describe_failure(exc))
        board = ApeBoard(day, rows)
    except (requests.RequestException, ValueError, TypeError) as exc:
        logger.warning("ApeWisdom unavailable: %s", describe_failure(exc))
        return ApeBoard(day, note=describe_failure(exc))
    save_snapshot(board)
    with _lock:
        _board_cache = (datetime.now(UTC).timestamp(), board)
    return board


def time_fresh(started: float, seconds: float = 600) -> bool:
    return datetime.now(UTC).timestamp() - started < seconds


def snapshot_path(as_of: str) -> Path:
    return _cache_dir() / "apewisdom" / f"{as_of}.json"


def save_snapshot(board: ApeBoard) -> Path | None:
    """Write today's board once; later runs the same day leave the first snapshot alone."""
    if not board.rows:
        return None
    path = snapshot_path(board.as_of)
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "as_of": board.as_of,
        "saved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "rows": {t: {"mentions": r.mentions, "mentions_24h_ago": r.mentions_24h_ago,
                     "upvotes": r.upvotes, "rank": r.rank, "communities": r.communities,
                     "by_community": r.by_community}
                 for t, r in board.rows.items()},
    }
    text = json.dumps(payload)
    replace_file(path, lambda temp: Path(temp).write_text(text, encoding="utf-8"))
    return path


def load_snapshots(days: int = 30) -> list[dict]:
    """Saved daily boards, newest first, up to ``days`` of them."""
    folder = _cache_dir() / "apewisdom"
    if not folder.exists():
        return []
    paths = sorted(folder.glob("????-??-??.json"), reverse=True)[:days]
    out = []
    for path in paths:
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            logger.warning("hype snapshot %s unreadable: %s", path.name, exc)
    return out


def baseline(ticker: str, board: ApeBoard | None = None, days: int = 7) -> dict:
    """This ticker's usual daily mentions and how unusual today is.

    Prefers the saved snapshot history. Until that exists, falls back to the
    board's mentions_24h_ago count.
    """
    ticker = ticker.upper()
    board = board or fetch_apewisdom()
    row = board.rows.get(ticker)
    now = row.mentions if row else 0
    history = []
    for snap in load_snapshots(max(days, 30)):
        if snap.get("as_of") == board.as_of:
            continue  # today's live count is ``now``, not a prior day
        entry = (snap.get("rows") or {}).get(ticker)
        if entry and entry.get("mentions") is not None:
            history.append(int(entry["mentions"]))
    history = history[:days]
    if history:
        normal = max(1, round(sum(history) / len(history)))
        source = f"{len(history)}-day average"
    elif row and row.mentions_24h_ago > 0:
        normal, source = row.mentions_24h_ago, "24h ago (no history yet)"
    else:
        normal, source = 1, "no baseline"
    multiple = round(now / normal, 2) if normal else None
    by_sub = dict(row.by_community) if row else {}
    return {
        "mentions": now,
        "mentions_24h_ago": row.mentions_24h_ago if row else 0,
        "upvotes": row.upvotes if row else 0,
        "rank": row.rank if row else None,
        "communities": list(row.communities) if row else [],
        "by_subreddit": {SUB_LABELS.get(k, k): v for k, v in by_sub.items()},
        "baseline": normal,
        "baseline_source": source,
        "baseline_days": len(history),
        "multiple": multiple,
        "change_24h_x": row.change_x if row else None,
        "on_board": row is not None,
    }


# ---------------------------------------------------------------- YouTube

def youtube_configured() -> bool:
    return bool(os.getenv("YOUTUBE_API_KEY"))


def _yt_cache_path(ticker: str, as_of: str) -> Path:
    return _cache_dir() / "youtube" / f"{as_of}_{ticker.upper()}.json"


def fetch_youtube(ticker: str, as_of: str | None = None) -> dict:
    """New videos naming ``ticker`` in the last 7 days, with a 2-day vs prior-5 split.

    Returns a metrics dict; ``available`` is False when there is no key or the
    request failed. Results are cached for the calendar day.
    """
    day = as_of or get_current_date()
    ticker = ticker.upper()
    if not youtube_configured():
        return {"available": False, "note": "set YOUTUBE_API_KEY (free YouTube Data API v3 key)"}
    path = _yt_cache_path(ticker, day)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    published_after = (datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=UTC) - timedelta(days=7)).isoformat().replace(
        "+00:00", "Z")
    try:
        data = _get_json(_YT, params={
            "part": "snippet", "q": f"${ticker} OR {ticker} stock", "type": "video",
            "order": "date", "publishedAfter": published_after, "maxResults": 50,
            "key": os.environ["YOUTUBE_API_KEY"],
        })
    except (requests.RequestException, ValueError, KeyError) as exc:
        return {"available": False, "note": describe_failure(exc)}
    items = data.get("items") or []
    cutoff = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=UTC) - timedelta(days=2)
    recent = prior = 0
    titles = []
    for item in items:
        snip = item.get("snippet") or {}
        published = snip.get("publishedAt") or ""
        try:
            when = datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            continue
        if when >= cutoff:
            recent += 1
        else:
            prior += 1
        if len(titles) < 3:
            titles.append(snip.get("title") or "")
    # Views need a second endpoint and more quota; count videos only for now.
    out = {
        "available": True,
        "videos_7d": len(items),
        "videos_last_2d": recent,
        "videos_prior_5d": prior,
        "pace_x": round(recent / max(prior / 2.5, 1), 2) if (recent or prior) else None,
        "top_titles": titles,
        "note": "",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out)
    replace_file(path, lambda temp: Path(temp).write_text(text, encoding="utf-8"))
    return out


def apewisdom_for(ticker: str, as_of: str | None = None) -> dict:
    """One ticker's ApeWisdom reading as a metrics dict for the dossier."""
    board = fetch_apewisdom(as_of)
    if not board.available:
        return {"available": False, "note": board.note or "ApeWisdom unreachable"}
    reading = baseline(ticker, board)
    return {"available": True, "note": "", **reading}
