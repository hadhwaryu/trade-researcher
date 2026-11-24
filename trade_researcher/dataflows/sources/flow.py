"""How the market is already reacting: price, volume, options positioning and short interest.

All figures are computed here from Yahoo data. Options and short interest are
snapshots of today, so a past ``as_of`` leaves them out rather than mixing
today's positioning into an old date.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime

import pandas as pd
import yfinance as yf

from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.vendors.yahoo.ohlcv import load_ohlcv

from .events import Block

logger = logging.getLogger(__name__)


def prices(ticker: str, as_of: str) -> pd.DataFrame | None:
    try:
        return load_ohlcv(ticker, as_of, fill_gaps=False)
    except Exception as exc:  # noqa: BLE001 - reported as a gap by the callers
        logger.warning("Price history unavailable for %s: %s", ticker, exc)
        return None


def _ret(close: pd.Series, n: int) -> float | None:
    return round(100 * (close.iloc[-1] / close.iloc[-1 - n] - 1), 2) if len(close) > n else None


def price_action(ticker: str, frame: pd.DataFrame | None, benchmark: pd.DataFrame | None) -> Block:
    """Returns, gaps, volume shock, volatility and range position, as of the last settled bar."""
    title = "Price and volume"
    if frame is None or len(frame) < 30:
        return Block(title, False, note="not enough price history")
    close, volume = frame["Close"].astype(float), frame["Volume"].astype(float)
    high, low, open_ = frame["High"].astype(float), frame["Low"].astype(float), frame["Open"].astype(float)

    prev_close = close.shift(1)
    true_range = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    atr14 = true_range.tail(14).mean()
    daily = close.pct_change().dropna()
    vol20, vol60 = volume.iloc[-21:-1], volume.iloc[-61:-1]
    z = (volume.iloc[-1] - vol20.mean()) / vol20.std() if vol20.std() else None
    year = close.tail(252)

    metrics = {
        "last_bar": pd.Timestamp(frame["Date"].iloc[-1]).strftime("%Y-%m-%d"),
        "close": round(close.iloc[-1], 2),
        "ret_1d_pct": _ret(close, 1),
        "ret_5d_pct": _ret(close, 5),
        "ret_20d_pct": _ret(close, 20),
        "ret_60d_pct": _ret(close, 60),
        "gap_today_pct": round(100 * (open_.iloc[-1] / close.iloc[-2] - 1), 2),
        "volume_vs_20d_avg": round(volume.iloc[-1] / vol20.mean(), 2) if vol20.mean() else None,
        "volume_vs_prior": round(float(volume.iloc[-1] / volume.iloc[-2]), 2)
        if len(volume) >= 2 and volume.iloc[-2] else None,
        "volume_z_20d": round(z, 2) if z is not None else None,
        "volume_5d_vs_60d": round(volume.tail(5).mean() / vol60.mean(), 2) if vol60.mean() else None,
        "high": round(float(high.iloc[-1]), 2),
        "low": round(float(low.iloc[-1]), 2),
        "atr14_pct": round(100 * atr14 / close.iloc[-1], 2),
        "realized_vol_20d_ann_pct": round(100 * daily.tail(20).std() * math.sqrt(252), 1),
        "from_52w_high_pct": round(100 * (close.iloc[-1] / year.max() - 1), 1),
        "from_52w_low_pct": round(100 * (close.iloc[-1] / year.min() - 1), 1),
        "above_50d_avg": bool(close.iloc[-1] > close.tail(50).mean()),
        "above_200d_avg": bool(close.iloc[-1] > close.tail(200).mean()) if len(close) >= 200 else None,
    }
    if benchmark is not None and len(benchmark) > 20:
        bench = benchmark["Close"].astype(float)
        for n in (5, 20):
            mine, theirs = _ret(close, n), _ret(bench, n)
            if mine is not None and theirs is not None:
                metrics[f"vs_benchmark_{n}d_pct"] = round(mine - theirs, 2)
    # Big days in the last month: a dated list says when the market already reacted to something.
    big = daily.tail(22)
    threshold = max(2.5 * daily.tail(120).std(), 0.03)
    dates = pd.to_datetime(frame["Date"]).iloc[-len(big):]
    shocks = [(d, r, v) for d, r, v in zip(dates, big, volume.tail(len(big)), strict=True) if abs(r) >= threshold]
    lines = [f"- {d:%Y-%m-%d}: {100 * r:+.1f}% on {v / vol20.mean():.1f}x average volume" for d, r, v in shocks]
    if lines:
        lines.insert(0, f"Days in the last month moving more than {100 * threshold:.1f}% (2.5 sd):")
    timeline = [{"at": f"{d:%Y-%m-%d}", "kind": "market", "source": "Price",
                 "text": f"{100 * r:+.1f}% on {v / vol20.mean():.1f}x average volume"} for d, r, v in shocks[-4:]]
    # A big day in the last five sessions: a 3% move, or a 1.5% move on twice the usual volume (the
    # market reacting to news). The base rate is matched to its size: a 9% drop is compared with past
    # drops of 7% or more, even when the stock is so volatile that 9% is not a 2.5-sd day.
    moves = daily.tail(5)
    heavy = (volume / volume.shift(1).rolling(20).mean()).reindex(moves.index)
    events = moves[(moves.abs() >= 0.03) | ((moves.abs() >= 0.015) & (heavy >= 2))]
    match = max(0.015, min(threshold, 0.8 * float(events.abs().max()))) if not events.empty else threshold
    base = followthrough(close, match)
    for key in ("last_big_move_pct", "last_big_move_sessions_ago"):
        base.pop(key, None)
    if not events.empty:
        base["last_big_move_pct"] = round(100 * float(events.iloc[-1]), 1)
        base["last_big_move_sessions_ago"] = len(moves) - 1 - list(moves.index).index(events.index[-1])
    metrics.update(base)
    metrics.update(move_stage(close))
    metrics.update(similar_weeks(close))
    if metrics.get("stage_text"):
        lines.append(f"Move so far: {metrics['stage_text']}")
    for h, label in ((5, "5 sessions"), (21, "a month (21 sessions)")):
        if metrics.get(f"similar_{h}d_n"):
            lines.append(f"After the {metrics[f'similar_{h}d_n']} past weeks most like this one, over the next {label} "
                         f"the stock rose {metrics[f'similar_{h}d_up_pct']}% of the time, median "
                         f"{metrics[f'similar_{h}d_median_pct']:+.1f}%, middle half "
                         f"{metrics[f'similar_{h}d_p25_pct']:+.1f}% to {metrics[f'similar_{h}d_p75_pct']:+.1f}%")
    for side in ("up", "down"):
        if base.get(f"after_big_{side}_n"):
            lines.append(f"After its {base[f'after_big_{side}_n']} big {side} days (over {100 * match:.1f}%) in "
                         f"the last {len(close) // 252 or 1} years, the next 3 sessions went the same way "
                         f"{base[f'after_big_{side}_3d_same_pct']}% of the time, averaging "
                         f"{base[f'after_big_{side}_3d_avg_pct']:+.1f}% (5 sessions: "
                         f"{base[f'after_big_{side}_5d_avg_pct']:+.1f}%)")
    return Block(title, True, metrics, lines, timeline=timeline)


def move_stage(close: pd.Series) -> dict:
    """How far the move has gone, in this stock's own terms: quiet, just started, moving or already extended.

    A move is measured against the stock's normal day, week and month (the
    standard deviation of its returns over the last year), so 5% is a lot for a
    utility and nothing for a small biotech.
    """
    daily = close.pct_change().dropna().iloc[:-5].tail(250)  # the baseline leaves out the move being measured
    if len(daily) < 60 or len(close) < 22:
        return {}
    sd1 = float(daily.std())
    sd5, sd20 = sd1 * math.sqrt(5), sd1 * math.sqrt(20)
    r1, r5, r20 = (float(close.iloc[-1] / close.iloc[-1 - n] - 1) for n in (1, 5, 20))
    week = abs(r5) / sd5 if sd5 else 0
    pct = lambda r: f"{100 * r:+.1f}%"  # noqa: E731
    if abs(r20) >= 2 * sd20 or week >= 2.5:
        stage, text = "extended", (f"already moved: {pct(r5)} in 5 days, {pct(r20)} in 20 "
                                   f"(about {week:.0f}x a normal week for this stock)")
    elif abs(r1) >= 2 * sd1:
        stage, text = "started", f"just started: {pct(r1)} in the last session ({abs(r1) / sd1:.1f}x a normal day)"
    elif week >= 1:
        stage, text = "moving", f"moving: {pct(r5)} in 5 days ({week:.1f}x a normal week), {pct(r20)} in 20"
    else:
        stage, text = "quiet", (f"nothing unusual yet: {pct(r5)} in 5 days is within a normal week for this stock "
                                f"(±{100 * sd5:.1f}%); {pct(r20)} in 20")
    return {"stage": stage, "stage_text": text, "normal_week_pct": round(100 * sd5, 1)}


def similar_weeks(close: pd.Series, horizons: tuple[int, ...] = (2, 5, 10, 21, 42, 126), min_n: int = 30) -> dict:
    """What this stock did after past weeks like this one: the base rate for several horizons.

    "Like this one" means a 5-session return within half a standard deviation of
    the latest (widened to a full one when that gives fewer than ``min_n``). For
    each horizon (2 days, ~1 week, 2 weeks, ~1 month, ~2 months, ~6 months): the
    share of those days followed by a rise, and the median and middle half
    (25th to 75th percentile) of the return. Overlapping days count separately,
    so ``n`` overstates the independent cases.
    """
    r5 = close / close.shift(5) - 1
    now, sd = r5.iloc[-1], r5.std()
    if len(close) < 120:
        return {"similar_short_history_days": len(close)}
    if pd.isna(now) or not sd:
        return {}
    out: dict = {"similar_history_years": round(len(close) / 252, 1)}
    for h in horizons:
        fwd = close.shift(-h) / close - 1
        for width in (0.5, 1.0):
            sample = fwd[((r5 - now).abs() <= width * sd) & fwd.notna()]
            if len(sample) >= min_n:
                break
        if len(sample) < min_n:
            continue
        out[f"similar_{h}d_n"] = len(sample)
        out[f"similar_{h}d_up_pct"] = round(100 * float((sample > 0).mean()))
        out[f"similar_{h}d_median_pct"] = round(100 * float(sample.median()), 1)
        out[f"similar_{h}d_p25_pct"] = round(100 * float(sample.quantile(0.25)), 1)
        out[f"similar_{h}d_p75_pct"] = round(100 * float(sample.quantile(0.75)), 1)
    return out


def followthrough(close: pd.Series, threshold: float, min_days: int = 4) -> dict:
    """What this stock did after its own big days: the base rate for "does it keep going?".

    For every day moving more than ``threshold`` (before the last five sessions,
    so each has its full five sessions after), the 3- and 5-session return from
    that close; reported per direction when there are at least ``min_days``.
    ``*_same_pct`` is the share of 3-session returns in the big day's direction.
    """
    daily = close.pct_change()
    out: dict = {}
    for side, sign in (("up", 1), ("down", -1)):
        days = [i for i in range(1, len(close) - 5) if sign * daily.iloc[i] >= threshold]
        if len(days) < min_days:
            continue
        r3 = [close.iloc[i + 3] / close.iloc[i] - 1 for i in days]
        r5 = [close.iloc[i + 5] / close.iloc[i] - 1 for i in days]
        out[f"after_big_{side}_n"] = len(days)
        out[f"after_big_{side}_3d_same_pct"] = round(100 * sum(sign * r > 0 for r in r3) / len(r3))
        out[f"after_big_{side}_3d_avg_pct"] = round(100 * float(sum(r3)) / len(r3), 1)
        out[f"after_big_{side}_5d_avg_pct"] = round(100 * float(sum(r5)) / len(r5), 1)
    last = daily.tail(5)
    hit = last[last.abs() >= threshold]
    if not hit.empty:
        out["last_big_move_pct"] = round(100 * float(hit.iloc[-1]), 1)
        out["last_big_move_sessions_ago"] = len(last) - 1 - list(last.index).index(hit.index[-1])
    return out


def _mid(row) -> float | None:
    bid, ask, last = row.get("bid"), row.get("ask"), row.get("lastPrice")
    if bid and ask and ask >= bid > 0:
        return (bid + ask) / 2
    return last if last and last > 0 else None


def options(ticker: str, as_of: str, spot: float | None, earnings_date: str | None) -> Block:
    """Put/call balance, the move priced into the nearest expiries, and unusual contracts."""
    title = "Options positioning (today's snapshot)"
    if as_of != get_current_date():
        return Block(title, False, note="options are a live snapshot; left out of a past-dated run")
    try:
        t = yf.Ticker(ticker)
        expiries = list(t.options)
    except Exception as exc:  # noqa: BLE001
        return Block(title, False, note=f"options unavailable ({type(exc).__name__})")
    if not expiries or not spot:
        return Block(title, False, note="no listed options")

    today = datetime.strptime(as_of, "%Y-%m-%d").date()
    future = [e for e in expiries if (datetime.strptime(e, "%Y-%m-%d").date() - today).days >= 1]
    chosen = future[:3]
    # The first expiry after the next report holds the earnings move.
    earnings_expiry = next((e for e in future if e > earnings_date[:10]), None) if earnings_date else None
    if earnings_expiry and (datetime.strptime(earnings_expiry, "%Y-%m-%d").date() - today).days > 60:
        earnings_expiry = None
    if earnings_expiry and earnings_expiry not in chosen:
        chosen.append(earnings_expiry)

    call_vol = put_vol = call_oi = put_oi = 0.0
    lines, unusual = [], []
    metrics: dict = {}
    for i, expiry in enumerate(chosen):
        try:
            chain = t.option_chain(expiry)
        except Exception as exc:  # noqa: BLE001
            lines.append(f"- {expiry}: chain unavailable ({type(exc).__name__})")
            continue
        calls, puts = chain.calls.fillna(0), chain.puts.fillna(0)
        if i < 3:
            call_vol += calls["volume"].sum()
            put_vol += puts["volume"].sum()
            call_oi += calls["openInterest"].sum()
            put_oi += puts["openInterest"].sum()
        days = (datetime.strptime(expiry, "%Y-%m-%d").date() - today).days
        strike = min(set(calls["strike"]) & set(puts["strike"]), key=lambda k: abs(k - spot), default=None)
        if strike is not None:
            call = calls[calls["strike"] == strike].iloc[0]
            put = puts[puts["strike"] == strike].iloc[0]
            c, p = _mid(call), _mid(put)
            iv = (call["impliedVolatility"] + put["impliedVolatility"]) / 2
            if c and p:
                move = 100 * (c + p) / spot
                tag = " (holds the next earnings report)" if expiry == earnings_expiry else ""
                lines.append(f"- {expiry} ({days}d): ATM {strike:g} straddle prices a ±{move:.1f}% move, "
                             f"ATM IV {100 * iv:.0f}%{tag}")
                metrics.setdefault("implied_move_nearest_pct", round(move, 1))
                metrics.setdefault("implied_move_nearest_days", days)
                metrics.setdefault("atm_iv_nearest_pct", round(100 * iv, 1))
                if tag:
                    metrics["implied_move_through_earnings_pct"] = round(move, 1)
        for kind, frame in (("C", calls), ("P", puts)):
            hot = frame[(frame["volume"] >= 500) & (frame["volume"] > 2 * frame["openInterest"])]
            for _, r in hot.iterrows():
                # Premium paid today, at the last price: the size of the bet ("whale" when large).
                premium = int(r["volume"] * (r.get("lastPrice") or 0) * 100)
                unusual.append((premium, int(r["volume"]), kind,
                                f"{expiry} {r['strike']:g}{kind}: volume {int(r['volume']):,} vs open interest "
                                f"{int(r['openInterest']):,}, IV {100 * r['impliedVolatility']:.0f}%, about "
                                f"${premium:,} in premium"))

    if call_vol + put_vol == 0 and not lines:
        return Block(title, False, note="option chains returned nothing")
    metrics.update({
        "expiries_read": len(chosen),
        "call_volume": int(call_vol),
        "put_volume": int(put_vol),
        "put_call_volume_ratio": round(put_vol / call_vol, 2) if call_vol else None,
        "put_call_oi_ratio": round(put_oi / call_oi, 2) if call_oi else None,
        "unusual_contracts": len(unusual),
        "unusual_premium_usd": sum(u[0] for u in unusual),
        "unusual_call_premium_usd": sum(u[0] for u in unusual if u[2] == "C"),
        "largest_unusual_premium_usd": max((u[0] for u in unusual), default=0),
    })
    unusual.sort(reverse=True)
    if unusual:
        lines.append("Unusual contracts (volume ≥ 500 and over twice open interest, i.e. new positions), "
                     "largest premium first:")
        lines.extend(f"- {u[3]}" for u in unusual[:8])
    timeline = []
    if unusual:
        calls = metrics["unusual_call_premium_usd"]
        timeline.append({"at": as_of, "kind": "market", "source": "Options",
                         "text": f"${metrics['unusual_premium_usd']:,} in new positions "
                                 f"({round(100 * calls / max(metrics['unusual_premium_usd'], 1))}% calls); largest: "
                                 f"{unusual[0][3].split(': volume')[0]} about ${unusual[0][0]:,}"})
    return Block(title, True, metrics, lines, timeline=timeline)


def short_interest(ticker: str, as_of: str) -> tuple[Block, dict]:
    """Short interest and the company's identity; the info dict is returned for reuse."""
    title = "Short interest (latest report)"
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception as exc:  # noqa: BLE001
        return Block(title, False, note=f"unavailable ({type(exc).__name__})"), {}
    if as_of != get_current_date():
        return Block(title, False, note="a live snapshot; left out of a past-dated run"), info
    short, prior = info.get("sharesShort"), info.get("sharesShortPriorMonth")
    metrics = {
        "short_pct_float": round(100 * info["shortPercentOfFloat"], 1) if info.get("shortPercentOfFloat") else None,
        "days_to_cover": info.get("shortRatio"),
        "short_change_vs_prior_month_pct": round(100 * (short / prior - 1), 1) if short and prior else None,
        "float_shares_m": round(info["floatShares"] / 1e6, 1) if info.get("floatShares") else None,
        "market_cap_bn": round(info["marketCap"] / 1e9, 2) if info.get("marketCap") else None,
    }
    if not any(v is not None for v in metrics.values()):
        return Block(title, False, note="not reported for this symbol"), info
    return Block(title, True, metrics), info
