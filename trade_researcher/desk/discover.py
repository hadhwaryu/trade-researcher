"""Finding tickers whose chatter is spiking: StockTwits trending plus Reddit's hot posts.

A Reddit mention counts when it names a real US-listed symbol (checked against
SEC's ticker list): as a cashtag (``$RKLB``) once, as a bare capitalized word
(``RKLB``) only in two or more posts, and never for words that are also common
English or market jargon.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from trade_researcher.dataflows.sources import social
from trade_researcher.dataflows.vendors import sec_edgar

# Capitalized words that are also tickers but almost always mean something else in a post.
_NOT_TICKERS = set("""
A I AM AN AS AT BE BY DO GO HE IF IN IS IT ME MY NO OF OK ON OR SO TO UP US WE
ALL ANY ARE CAN FOR GET HAS NEW NOW ONE OUT SEE THE TWO WAY WHO WHY YOU ALSO BEST EVER GOOD HOLD
JUST LIKE LONG LOVE MOVE NEXT OPEN PLAY REAL SAFE SEE TOP WELL WORK YOLO
AI ATH CEO CFO COO CPI DD EPS ETF EV FDA FED FOMC GDP IMO IPO IRA IV LOL OTC PE PM PT RH SEC SPAC USA
USD WSB EOD EOW DCA ER IRS ITM OTM ATM UK EU TLDR EDIT
""".split())  # noqa: SIM905 - a word list reads best as text


@dataclass
class Candidate:
    ticker: str
    score: float
    why: str


def _sec_tickers() -> set[str]:
    try:
        table = sec_edgar._cached_json(sec_edgar._TICKERS_URL, "company_tickers.json")
    except Exception:  # noqa: BLE001 - without the list, only cashtags are trusted
        return set()
    return {entry.get("ticker", "").upper() for entry in table.values()}


def reddit_mentions(valid: set[str]) -> Counter:
    """Posts naming each symbol among Reddit's hot posts."""
    counts: Counter = Counter()
    bare: Counter = Counter()
    for post in social.reddit_hot_posts() or []:
        text = f"{post.get('title') or ''} {post.get('selftext') or ''}"
        tagged = {m.upper() for m in re.findall(r"\$([A-Za-z]{1,5})\b", text)}
        words = set(re.findall(r"\b([A-Z]{2,5})\b", text)) - tagged
        counts.update(t for t in tagged if not valid or t in valid)
        bare.update(w for w in words if w in valid and w not in _NOT_TICKERS)
    counts.update({t: n for t, n in bare.items() if n >= 2})
    return counts


def discover(limit: int, exclude: set[str] | None = None) -> list[Candidate]:
    """The ``limit`` stocks with the most social momentum right now, best first."""
    exclude = {t.upper() for t in (exclude or set())}
    valid = _sec_tickers()
    scores: dict[str, float] = {}
    why: dict[str, list[str]] = {}
    for row in social.stocktwits_trending():
        symbol = row["symbol"] or ""
        if symbol.endswith(".X") or row.get("instrument_class") not in (None, "Stock") or \
                (valid and symbol not in valid):
            continue
        scores[symbol] = scores.get(symbol, 0) + (31 - row["rank"])
        why.setdefault(symbol, []).append(f"StockTwits trending #{row['rank']}")
    for symbol, n in reddit_mentions(valid).items():
        scores[symbol] = scores.get(symbol, 0) + 6 * n
        why.setdefault(symbol, []).append(f"in {n} Reddit hot post{'s' if n > 1 else ''}")
    ranked = sorted((s for s in scores if s not in exclude), key=lambda s: -scores[s])
    return [Candidate(s, round(scores[s], 1), ", ".join(why[s])) for s in ranked[:limit]]
