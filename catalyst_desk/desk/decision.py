"""The final decision on a stock, computed in code: the sentiment board, the two-week chance and the setup.

The sentiment board reads every source the desk collected and says which way it
points (up, down or neither), how strongly, and why, in one line each. The board
nets out to a sentiment score from -100 to +100.

The two-week chance that the stock is higher starts from its own base rate (how
often it rose over 10 sessions after past weeks like this one), then moves in
log-odds for the sentiment board and for the judge's one-to-two-week call, each
as one input among several. It is held between 25% and 80% until the track record
can calibrate it.

The decision reads the chance, the evidence and how many sources agree:

* Bullish setup: 60% or more, the evidence at least solid (50+), two or more sources up.
* Bearish setup: 40% or less, the same, two or more sources down.
* No edge: between 45% and 55%.
* Wait for confirmation: anything else, a lean the evidence does not yet back.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# How much each source counts toward the net sentiment.
WEIGHTS = {"News": 0.20, "Option bets": 0.20, "Insiders": 0.15, "Price trend": 0.15, "Short sellers": 0.10,
           "StockTwits": 0.10, "Consumers": 0.10, "Reddit": 0.0, "X": 0.0}
P_MIN, P_MAX = 25, 80
MARKET_UP_PCT = 54  # share of two-week windows a typical stock ends higher, when its own history is missing


@dataclass
class Reading:
    source: str
    direction: int  # +1 up, -1 down, 0 neither (or loudness only)
    strength: float  # 0 to 1
    detail: str
    has_data: bool = True

    @property
    def arrow(self) -> str:
        return "↑" if self.direction > 0 else "↓" if self.direction < 0 else "→"

    @property
    def counts(self) -> bool:
        """Whether it points somewhere firmly enough to count as agreeing."""
        return self.direction != 0 and self.strength >= 0.2


@dataclass
class Decision:
    setup: str
    p_up: int
    prior: int
    prior_source: str
    sentiment: int
    agree_up: int
    agree_down: int
    confidence: str
    low: float | None = None
    high: float | None = None
    typical: float | None = None
    board: list[Reading] = field(default_factory=list)
    reasons_for: list[str] = field(default_factory=list)
    reasons_against: list[str] = field(default_factory=list)
    changes_it: str = ""

    @property
    def side(self) -> str:
        return "up" if self.p_up >= 55 else "down" if self.p_up <= 45 else "none"

    @property
    def strength(self) -> int:
        """For sorting: setups first, then by how far the chance sits from a coin flip."""
        rank = {"Bullish setup": 3, "Bearish setup": 3, "Wait for confirmation": 1, "No edge": 0}[self.setup]
        return rank * 100 + abs(self.p_up - 50)

    def chance_text(self) -> str:
        return f"{self.p_up}% higher" if self.p_up >= 50 else f"{100 - self.p_up}% lower"

    def range_text(self) -> str:
        if self.low is None:
            return "—"
        return f"{self.low:+.1f}% to {self.high:+.1f}%"


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def _sign(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def _money(v: float) -> str:
    return f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K"


# ---------------------------------------------------------------- the board

def board(d) -> list[Reading]:
    """One reading per source, from the metrics the desk already collected."""
    out = []
    news = d.m("massive_news")
    n, tone = news.get("articles") or 0, news.get("net_tone")
    if n and tone is not None:
        direction = _sign(tone) if abs(tone) >= 0.2 and n >= 2 else 0
        out.append(Reading("News", direction, _clip(abs(tone)) * _clip(n / 8),
                           f"{n} articles this week, tone {tone:+.2f} "
                           f"({'mostly positive' if tone >= 0.2 else 'mostly negative' if tone <= -0.2 else 'mixed'})"))
    else:
        out.append(Reading("News", 0, 0, f"{n} articles this week" if n else "no news this week", bool(n)))

    st = d.m("stocktwits")
    bull, pace = st.get("bull_share_labelled"), st.get("msgs_per_day") or 0
    if bull is not None and pace:
        # The crowd there leans bullish by habit; only a clear tilt on real volume counts.
        direction = 1 if bull >= 0.75 else -1 if bull <= 0.45 else 0
        shift = st.get("bull_share_shift")
        out.append(Reading("StockTwits", direction, _clip(abs(bull - 0.6) / 0.4) * _clip(pace / 100),
                           f"{pace:,.1f} messages a day, {round(100 * bull)}% bullish"
                           + (f" ({'+' if shift > 0 else ''}{round(100 * shift)} pts lately)" if shift else "")
                           + (f", #{d.trending['rank']} trending" if d.trending else "")))
    else:
        out.append(Reading("StockTwits", 0, 0, "barely discussed", False))

    rd = d.m("reddit")
    out.append(Reading("Reddit", 0, 0, f"{rd.get('posts', 0)} posts" + (
        f", {rd['total_comments']:,} comments" if rd.get("total_comments") else "") + " (how loud, not which way)",
        bool(rd.get("posts"))))
    x = d.m("x")
    if x:
        out.append(Reading("X", 0, 0, f"{x.get('posts_per_day') or x.get('posts', 0)} posts a day "
                                      "(how loud, not which way)", bool(x.get("posts"))))

    opt = d.m("options")
    total, calls = opt.get("unusual_premium_usd") or 0, opt.get("unusual_call_premium_usd") or 0
    if total >= 250_000:
        share = calls / total
        direction = 1 if share >= 0.65 else -1 if share <= 0.35 else 0
        out.append(Reading("Option bets", direction, _clip(abs(share - 0.5) * 2) * _clip(total / 2e6),
                           f"{_money(total)} in big new bets, {round(100 * share)}% on a rise (calls)"))
    elif opt.get("put_call_volume_ratio") is not None:
        pcr = opt["put_call_volume_ratio"]
        direction = 1 if pcr <= 0.5 else -1 if pcr >= 1.5 else 0
        out.append(Reading("Option bets", direction, 0.25 if direction else 0,
                           f"no big new bets; put/call volume {pcr}"))
    else:
        out.append(Reading("Option bets", 0, 0, "no options data", False))

    ins = d.m("insiders")
    buys, sales = ins.get("open_market_buys") or 0, ins.get("sales") or 0
    if buys:
        value = ins.get("buy_value_usd") or 0
        out.append(Reading("Insiders", 1, _clip(0.3 + value / 2e6), f"{buys} open-market buys ({_money(value)})"
                           + (f", {sales} sales" if sales else "")))
    elif sales:
        value = ins.get("sale_value_usd") or 0
        # Insiders sell for many reasons; only heavy selling with no buying leans down.
        out.append(Reading("Insiders", -1 if value >= 5e6 else 0, _clip(value / 5e7),
                           f"{sales} sales ({_money(value)}), no buys"))
    else:
        out.append(Reading("Insiders", 0, 0, "no insider trades", bool(ins)))

    short = d.m("short")
    change = short.get("short_change_vs_prior_month_pct")
    if change is None:
        change = d.m("short_flow").get("si_change_vs_prior_report_pct")
    if change is not None:
        direction = -1 if change >= 15 else 1 if change <= -15 else 0
        out.append(Reading("Short sellers", direction, _clip(abs(change) / 60),
                           f"short interest {change:+.0f}% vs the month before"
                           + (f", {short['short_pct_float']}% of float" if short.get("short_pct_float") else "")))
    else:
        out.append(Reading("Short sellers", 0, 0, "no short-interest change", False))

    price = d.m("price")
    r20, above = price.get("ret_20d_pct"), price.get("above_50d_avg")
    if r20 is not None and above is not None:
        direction = 1 if above and r20 > 0 else -1 if not above and r20 < 0 else 0
        normal = (price.get("normal_week_pct") or 5) * 2  # about a normal month
        out.append(Reading("Price trend", direction, _clip(abs(r20) / normal),
                           f"{r20:+.1f}% over 20 sessions, {'above' if above else 'below'} its 50-day average"))
    else:
        out.append(Reading("Price trend", 0, 0, "no price trend", False))

    wiki = d.m("wikipedia")
    if d.consumer_score >= 30:
        out.append(Reading("Consumers", 1, _clip(d.consumer_score / 80),
                           f"consumer interest up (score {d.consumer_score}/100"
                           + (f", Wikipedia views {wiki['surge_7d']}x usual" if wiki.get("surge_7d") else "") + ")"))
    else:
        out.append(Reading("Consumers", 0, 0, f"no consumer pickup (score {d.consumer_score}/100)",
                           bool(d.consumer)))
    return out


def net_sentiment(readings: list[Reading]) -> int:
    """-100 (every weighted source firmly down) to +100 (firmly up)."""
    weighted = [(WEIGHTS.get(r.source, 0), r) for r in readings if r.has_data and WEIGHTS.get(r.source, 0)]
    total = sum(w for w, _ in weighted)
    if not total:
        return 0
    return round(100 * sum(w * r.direction * r.strength for w, r in weighted) / total)


# ---------------------------------------------------------------- the decision

def _logit(p: float) -> float:
    p = min(max(p, 1), 99) / 100
    return math.log(p / (1 - p))


def _prob(x: float) -> float:
    return 100 / (1 + math.exp(-x))


def two_week_chance(prior: float, sentiment: int, judge_up: float | None) -> int:
    """The chance (%) it is higher in two weeks: the base rate, moved by the board and by the judge."""
    x = _logit(prior) + 1.0 * sentiment / 100
    if judge_up is not None:
        x += 0.5 * (_logit(judge_up) - _logit(50))
    return round(min(max(_prob(x), P_MIN), P_MAX))


def _judge_up(call: dict, k: dict) -> float | None:
    near = (call or {}).get("near_term")
    if not near:
        return None
    p = k.get("near_probability_pct") or near.get("probability_pct") or 50
    return p if near["direction"] == "up" else 100 - p if near["direction"] == "down" else 50


def decide(d, call: dict, k: dict, evidence: int) -> Decision:
    price = d.m("price")
    if price.get("similar_10d_n"):
        prior, source = price["similar_10d_up_pct"], (f"rose {price['similar_10d_up_pct']}% of the time over two "
                                                       f"weeks after the {price['similar_10d_n']} past weeks like this")
    else:
        prior, source = MARKET_UP_PCT, "no history for this stock; a typical stock is higher two weeks later 54% of the time"
    readings = board(d)
    sentiment = net_sentiment(readings)
    p_up = two_week_chance(prior, sentiment, _judge_up(call, k))
    up = [r for r in readings if r.counts and r.direction > 0]
    down = [r for r in readings if r.counts and r.direction < 0]
    if p_up >= 60 and evidence >= 50 and len(up) >= 2:
        setup = "Bullish setup"
    elif p_up <= 40 and evidence >= 50 and len(down) >= 2:
        setup = "Bearish setup"
    elif 45 < p_up < 55:
        setup = "No edge"
    else:
        setup = "Wait for confirmation"
    agreeing = up if p_up >= 50 else down
    confidence = ("High" if setup.endswith("setup") and len(agreeing) >= 3 and evidence >= 70
                  else "Medium" if setup.endswith("setup") or (len(agreeing) >= 2 and evidence >= 50) else "Low")

    def key(r):
        return WEIGHTS.get(r.source, 0) * r.strength

    favour, oppose = (up, down) if p_up >= 50 else (down, up)
    reasons_for = [f"{r.source}: {r.detail}" for r in sorted(favour, key=key, reverse=True)[:3]]
    reasons_for.append(f"Its history: {source}")
    reasons_against = [f"{r.source}: {r.detail}" for r in sorted(oppose, key=key, reverse=True)[:2]]
    near = (call or {}).get("near_term")
    if near and near.get("why"):
        reasons_for.append(f"The desk's read: {near['why']}")
    return Decision(
        setup=setup, p_up=p_up, prior=prior, prior_source=source, sentiment=sentiment,
        agree_up=len(up), agree_down=len(down), confidence=confidence,
        low=price.get("similar_10d_p25_pct"), high=price.get("similar_10d_p75_pct"),
        typical=price.get("similar_10d_median_pct"), board=readings, reasons_for=reasons_for,
        reasons_against=reasons_against, changes_it=(call or {}).get("invalidation", ""),
    )


def lines(dec: Decision) -> list[str]:
    """The decision in a few plain lines: the call, the range, why, against, what would change it."""
    out = [f"{dec.setup}: {dec.chance_text()} two weeks from now ({dec.confidence.lower()} confidence).",
           f"Usual range over two weeks: {dec.range_text()}" + (f", typical {dec.typical:+.1f}%" if dec.typical is not None
                                                                  else "") + ".",
           f"Starting point: {dec.prior_source}."]
    out += [f"For: {r}" for r in dec.reasons_for]
    out += [f"Against: {r}" for r in dec.reasons_against]
    if dec.changes_it:
        out.append(f"Would change it: {dec.changes_it}")
    return out


def board_lines(dec: Decision) -> list[str]:
    rows = [f"{r.arrow} {r.source}: {r.detail}" for r in dec.board if r.has_data or r.source in ("News", "Insiders")]
    lean = "leans up" if dec.sentiment >= 15 else "leans down" if dec.sentiment <= -15 else "mixed"
    return rows + [f"Overall {dec.sentiment:+d} ({lean}): {dec.agree_up} source(s) up, {dec.agree_down} down."]
