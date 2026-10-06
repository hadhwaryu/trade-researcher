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

from catalyst_desk.dataflows.date_window import get_current_date
from catalyst_desk.dataflows.vendors.yahoo.ohlcv import load_ohlcv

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
        "volume_z_20d": round(z, 2) if z is not None else None,
        "volume_5d_vs_60d": round(volume.tail(5).mean() / vol60.mean(), 2) if vol60.mean() else None,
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
    lines = [f"- {d:%Y-%m-%d}: {100 * r:+.1f}% on {v / vol20.mean():.1f}x average volume"
             for d, r, v in zip(dates, big, volume.tail(len(big)), strict=True) if abs(r) >= threshold]
    if lines:
        lines.insert(0, f"Days in the last month moving more than {100 * threshold:.1f}% (2.5 sd):")
    return Block(title, True, metrics, lines)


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
            unusual.extend((int(r["volume"]), f"{expiry} {r['strike']:g}{kind}: volume {int(r['volume']):,} vs "
                            f"open interest {int(r['openInterest']):,}, IV {100 * r['impliedVolatility']:.0f}%")
                           for _, r in hot.iterrows())

    if call_vol + put_vol == 0 and not lines:
        return Block(title, False, note="option chains returned nothing")
    metrics.update({
        "expiries_read": len(chosen),
        "call_volume": int(call_vol),
        "put_volume": int(put_vol),
        "put_call_volume_ratio": round(put_vol / call_vol, 2) if call_vol else None,
        "put_call_oi_ratio": round(put_oi / call_oi, 2) if call_oi else None,
        "unusual_contracts": len(unusual),
    })
    unusual.sort(reverse=True)
    if unusual:
        lines.append("Unusual contracts (volume ≥ 500 and over twice open interest, i.e. new positions):")
        lines.extend(f"- {text}" for _, text in unusual[:8])
    return Block(title, True, metrics, lines)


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
