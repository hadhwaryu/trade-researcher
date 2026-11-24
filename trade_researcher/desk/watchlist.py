"""Personal ticker watchlist from a local text file."""

from __future__ import annotations

import logging
from pathlib import Path

from trade_researcher.dataflows.symbols import safe_ticker_component

logger = logging.getLogger(__name__)


def load(path: str | Path | None) -> list[str]:
    """Return valid tickers from ``path`` (one per line). Missing/empty → []. Invalid lines skipped."""
    if not path:
        return []
    file = Path(path).expanduser()
    if not file.is_file():
        return []
    try:
        text = file.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("watchlist unreadable %s: %s", file, exc)
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        token = line.split()[0].upper()
        try:
            ticker = safe_ticker_component(token)
        except ValueError:
            logger.warning("watchlist skipped invalid ticker %r", line)
            continue
        if ticker in seen:
            continue
        seen.add(ticker)
        out.append(ticker)
    return out


def merge_into(batch: list[str], watch: list[str]) -> list[str]:
    """Append watchlist names not already in ``batch``, preserving batch order first."""
    seen = {t.upper() for t in batch}
    out = list(batch)
    for t in watch:
        if t.upper() in seen:
            continue
        seen.add(t.upper())
        out.append(t)
    return out
