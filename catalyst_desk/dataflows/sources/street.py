"""Street / analyst view: Yahoo mean target and recent upgrades/downgrades.

Used as a light context layer on the catalyst board — not the main setup call.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import yfinance as yf

from catalyst_desk.dataflows.sources.social import _clip

logger = logging.getLogger(__name__)

_ACTION_UP = ("upgrade", "upgraded", "initiates", "initiated", "raise", "raised", "overweight", "outperform", "buy")
_ACTION_DOWN = ("downgrade", "downgraded", "cut", "underweight", "underperform", "sell")


def _direction_from_action(action: str) -> int:
    a = (action or "").lower()
    if any(w in a for w in _ACTION_UP) and not any(w in a for w in ("downgrade", "cut", "under")):
        return 1
    if any(w in a for w in _ACTION_DOWN):
        return -1
    return 0


def _money(v) -> str:
    return f"${float(v):,.2f}"


def _rec_key(raw) -> str:
    """Normalize Yahoo recommendationKey to a short display label."""
    if not raw:
        return ""
    key = str(raw).strip().lower().replace("_", " ").replace("-", " ")
    aliases = {
        "strong buy": "Strong buy", "buy": "Buy", "overweight": "Buy",
        "hold": "Hold", "neutral": "Hold", "underperform": "Sell",
        "sell": "Sell", "strong sell": "Strong sell",
    }
    return aliases.get(key, key.title())


def fetch(ticker: str, price: float | None = None, *, limit: int = 8) -> dict:
    """Mean target, consensus lean, and recent rating actions from Yahoo when available."""
    ticker = ticker.upper()
    try:
        yt = yf.Ticker(ticker)
        info = yt.info or {}
    except Exception as exc:  # noqa: BLE001 — yfinance raises many types
        logger.warning("Yahoo street info failed for %s: %s", ticker, exc)
        return {"available": False, "note": str(exc)[:120], "actions": [], "rating_news": []}

    name = info.get("shortName") or info.get("longName") or ticker
    target = info.get("targetMeanPrice") or info.get("targetMean")
    high = info.get("targetHighPrice")
    low = info.get("targetLowPrice")
    n = info.get("numberOfAnalystOpinions")
    rec_key = _rec_key(info.get("recommendationKey"))
    rec_mean = info.get("recommendationMean")
    try:
        rec_mean = round(float(rec_mean), 2) if rec_mean is not None else None
    except (TypeError, ValueError):
        rec_mean = None
    close = price if price and price > 0 else info.get("currentPrice") or info.get("regularMarketPrice")

    upside = None
    label, value = "Neutral", 0
    if target and close and float(close) > 0:
        upside = round((float(target) / float(close) - 1.0) * 100, 1)
        if upside > 15:
            label, value = "Bullish", 1
        elif upside < 0:
            label, value = "Bearish", -1
        else:
            label, value = "Neutral", 0
    # Consensus key can sharpen Neutral when there is no useful target lean.
    if value == 0 and rec_key:
        if "buy" in rec_key.lower() and "sell" not in rec_key.lower():
            label, value = "Bullish", 1
        elif "sell" in rec_key.lower():
            label, value = "Bearish", -1

    actions = _upgrades(yt, limit=limit)
    up_n = sum(1 for a in actions if a["direction"] > 0)
    down_n = sum(1 for a in actions if a["direction"] < 0)

    available = bool(target) or bool(actions) or bool(rec_key) or bool(n)
    note_bits = []
    if n:
        note_bits.append(f"{n} analysts")
    if rec_key:
        note_bits.append(f"Yahoo {rec_key}")
    elif target:
        note_bits.append("Yahoo mean target")
    if actions and not note_bits:
        note_bits.append(f"{len(actions)} recent rating action(s)")
    note = ", ".join(note_bits) if note_bits else "No analyst target or recent actions on Yahoo"

    pill = _pill(label, upside, target, up_n, down_n, rec_key=rec_key, n_analysts=n)
    return {
        "available": available,
        "name": name,
        "label": label,
        "value": value if available else None,
        "target": round(float(target), 2) if target else None,
        "target_text": _money(target) if target else "—",
        "target_high": round(float(high), 2) if high else None,
        "target_low": round(float(low), 2) if low else None,
        "target_high_text": _money(high) if high else "—",
        "target_low_text": _money(low) if low else "—",
        "upside": upside,
        "upside_text": f"{upside:+.1f}%" if upside is not None else "—",
        "n_analysts": int(n) if n is not None else None,
        "recommendation_key": rec_key,
        "recommendation_mean": rec_mean,
        "actions": actions,
        "upgrades": up_n,
        "downgrades": down_n,
        "pill": pill,
        "note": note,
        "rating_news": [],  # filled by caller from Massive when present
    }


def _pill(label: str, upside: float | None, target, up_n: int, down_n: int, *,
          rec_key: str = "", n_analysts: int | None = None) -> str:
    """Lean + target when present; upgrades append, never replace the lean."""
    action_bits = []
    if up_n:
        action_bits.append(f"{up_n} upgrade{'s' if up_n != 1 else ''}")
    if down_n:
        action_bits.append(f"{down_n} cut{'s' if down_n != 1 else ''}")
    action = " / ".join(action_bits)

    if target and upside is not None:
        arrow = "↑" if label == "Bullish" else "↓" if label == "Bearish" else "→"
        base = f"Street {arrow} · {upside:+.0f}% to ${float(target):,.0f}"
        return f"{base} · {action}" if action else base
    if rec_key and n_analysts:
        base = f"{rec_key} · {n_analysts} analysts"
        return f"{base} · {action}" if action else base
    if rec_key:
        return f"{rec_key} · {action}" if action else rec_key
    if action:
        return action
    return "Street —"


def _upgrades(yt, *, limit: int = 8) -> list[dict]:
    try:
        frame = yt.upgrades_downgrades
    except Exception as exc:  # noqa: BLE001
        logger.debug("Yahoo upgrades_downgrades failed: %s", exc)
        return []
    if frame is None or getattr(frame, "empty", True):
        return []
    out = []
    # Index is often the date; columns vary by yfinance version.
    try:
        recent = frame.sort_index(ascending=False).head(limit)
    except Exception:  # noqa: BLE001
        recent = frame.head(limit)
    cutoff = datetime.now() - timedelta(days=90)
    for idx, row in recent.iterrows():
        try:
            when = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else datetime.fromisoformat(str(idx)[:10])
        except (ValueError, TypeError):
            when = None
        if when and when.replace(tzinfo=None) < cutoff:
            continue
        action = str(row.get("Action") or row.get("action") or "")
        firm = str(row.get("Firm") or row.get("firm") or row.get("Company") or "?")
        to_grade = str(row.get("ToGrade") or row.get("toGrade") or row.get("To Grade") or "")
        from_grade = str(row.get("FromGrade") or row.get("fromGrade") or row.get("From Grade") or "")
        direction = _direction_from_action(f"{action} {to_grade}")
        out.append({
            "date": when.strftime("%Y-%m-%d") if when else str(idx)[:10],
            "firm": firm,
            "action": action,
            "to": to_grade,
            "from": from_grade,
            "direction": direction,
            "url": "",  # Yahoo frame usually has no article URL
            "text": _clip(f"{firm}: {action} {to_grade}".strip(), 120),
        })
    return out


def related_links(ticker: str) -> dict[str, str]:
    """Click-out links for the report Related strip."""
    t = ticker.upper()
    return {
        "stocktwits": f"https://stocktwits.com/symbol/{t}",
        "reddit": f"https://www.reddit.com/search/?q=%24{t}&sort=new",
        "apewisdom": f"https://apewisdom.io/stocks/{t}/",
        "x_search": f"https://x.com/search?q=%24{t}&f=live",
        "yahoo": f"https://finance.yahoo.com/quote/{t}/analysis",
    }
