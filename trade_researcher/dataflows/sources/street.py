"""Street / analyst view: Yahoo mean target and recent upgrades/downgrades.

Used as a light context layer on the catalyst board — not the main setup call.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import yfinance as yf

from trade_researcher.dataflows.errors import VendorUnavailableError
from trade_researcher.dataflows.sources.social import _clip
from trade_researcher.dataflows.vendors.yahoo.common import yf_retry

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


def _float_or_none(raw) -> float | None:
    try:
        if raw is None or str(raw).strip() in ("", "nan", "None"):
            return None
        return round(float(raw), 2)
    except (TypeError, ValueError):
        return None


def _unavailable(note: str) -> dict:
    return {"available": False, "note": note[:160], "actions": [], "rating_news": []}


def fetch(ticker: str, price: float | None = None, *, limit: int = 8) -> dict:
    """Mean target, upside, and recent rating actions from Yahoo when available."""
    ticker = ticker.upper()

    def _load():
        # Fresh Ticker each attempt: yfinance caches a failed info fetch on the object.
        yt = yf.Ticker(ticker)
        info = yt.info or {}
        try:
            frame = yt.upgrades_downgrades
        except Exception as exc:  # noqa: BLE001 — treat missing upgrades as empty, not outage
            logger.debug("Yahoo upgrades_downgrades failed: %s", exc)
            frame = None
        return info, frame

    try:
        loaded = yf_retry(_load)
    except VendorUnavailableError as exc:
        logger.warning("Yahoo street info failed for %s: %s", ticker, exc)
        return _unavailable(str(exc))
    except Exception as exc:  # noqa: BLE001 — yfinance raises many types
        logger.warning("Yahoo street info failed for %s: %s", ticker, exc)
        return _unavailable(str(exc))

    if loaded is None:
        return _unavailable("Yahoo street data unavailable")

    info, frame = loaded
    name = info.get("shortName") or info.get("longName") or ticker
    target = info.get("targetMeanPrice") or info.get("targetMean")
    n = info.get("numberOfAnalystOpinions")
    close = price if price and price > 0 else info.get("currentPrice") or info.get("regularMarketPrice")
    rec_key = _rec_key(info.get("recommendationKey"))
    rec_mean = info.get("recommendationMean")
    try:
        rec_mean = round(float(rec_mean), 2) if rec_mean is not None else None
    except (TypeError, ValueError):
        rec_mean = None
    high = info.get("targetHighPrice")
    low = info.get("targetLowPrice")
    try:
        high = round(float(high), 2) if high is not None else None
    except (TypeError, ValueError):
        high = None
    try:
        low = round(float(low), 2) if low is not None else None
    except (TypeError, ValueError):
        low = None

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

    actions = _upgrades_from_frame(frame, limit=limit)
    up_n = sum(1 for a in actions if a["direction"] > 0)
    down_n = sum(1 for a in actions if a["direction"] < 0)

    available = bool(target) or bool(actions) or bool(rec_key) or bool(n)
    note = ""
    if rec_key and n:
        note = f"{rec_key} · {n} analysts, Yahoo"
    elif target and n:
        note = f"{n} analysts, Yahoo mean target"
    elif target:
        note = "Yahoo mean target"
    elif actions:
        note = f"{len(actions)} recent rating action(s)"
    else:
        note = "No analyst target or recent actions on Yahoo"

    pill = _pill(label, upside, target, up_n, down_n, rec_key=rec_key, n_analysts=n)
    return {
        "available": available,
        "name": name,
        "label": label,
        "value": value if available else None,
        "target": round(float(target), 2) if target else None,
        "target_text": f"${float(target):,.2f}" if target else "—",
        "target_high": high,
        "target_low": low,
        "target_high_text": f"${high:,.2f}" if high is not None else "",
        "target_low_text": f"${low:,.2f}" if low is not None else "",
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


def _rec_key(raw) -> str:
    if not raw:
        return ""
    key = str(raw).strip().replace("_", " ")
    if not key or key.lower() in ("none", "nan"):
        return ""
    return key.title()


def _pill(label: str, upside: float | None, target, up_n: int, down_n: int,
          *, rec_key: str = "", n_analysts=None) -> str:
    action_bits = []
    if up_n:
        action_bits.append(f"{up_n} upgrade{'s' if up_n != 1 else ''}")
    if down_n:
        action_bits.append(f"{down_n} cut{'s' if down_n != 1 else ''}")
    action_txt = " / ".join(action_bits)
    if target and upside is not None:
        arrow = "↑" if label == "Bullish" else "↓" if label == "Bearish" else "→"
        base = f"Street {arrow} · {upside:+.0f}% to ${float(target):,.0f}"
        return f"{base} · {action_txt}" if action_txt else base
    if action_txt:
        return action_txt
    if rec_key and n_analysts:
        return f"{rec_key} · {n_analysts} analysts"
    if rec_key:
        return rec_key
    return "Street —"


def _upgrades_from_frame(frame, *, limit: int = 8) -> list[dict]:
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
        pt_raw = (row.get("currentPriceTarget") or row.get("CurrentPriceTarget")
                  or row.get("PriceTarget") or row.get("priceTarget")
                  or row.get("TargetPrice") or row.get("targetPrice"))
        prior_raw = (row.get("priorPriceTarget") or row.get("PriorPriceTarget")
                     or row.get("PreviousPriceTarget") or row.get("previousPriceTarget"))
        pt_action = str(row.get("priceTargetAction") or row.get("PriceTargetAction") or "").strip()
        price_target = _float_or_none(pt_raw)
        prior_target = _float_or_none(prior_raw)
        out.append({
            "date": when.strftime("%Y-%m-%d") if when else str(idx)[:10],
            "firm": firm,
            "action": action,
            "to": to_grade,
            "from": from_grade,
            "direction": direction,
            "price_target": price_target,
            "prior_target": prior_target,
            "pt_action": pt_action,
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
