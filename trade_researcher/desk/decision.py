"""The final decision on a stock, computed in code: the sentiment board, the two-week chance,
and a Bias · Action label.

The sentiment board reads every source the desk collected and says which way it
points (up, down or neither), how strongly, and why, in one line each. The board
nets out to a sentiment score from -100 to +100.

**Raw** two-week chance (``p_up``) starts from this stock's similar-week base rate,
then moves in log-odds for the sentiment board and the judge's near-term call,
clipped 25–80%. That number is directional math only — evidence / gates / tape /
hype do not enter it.

**Usable** chance (``usable_up``) is the number to act on: raw pulled toward 50%
when quality is weak (missing gates, thin evidence, tape fighting the lean, pump
risk). Strong tape can shave a little off the haircut. Conviction (0–100) is how
hard to press that usable lean.

The label splits stance from tradability:

* **Bias** (Up / Down / Mixed / Flat) — lean from ~2w and ~2m horizon chances.
* **Action** — Chance / Evidence / Sources gates: 3/3 Setup, 2/3 Wait, 0–1/3 No edge.
  Pump → Crowded; Flat → No edge; Mixed → Wait.

Display ``setup`` is ``"{bias} / {action}"``; UI appends ``(n/3)`` via ``display_setup``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from trade_researcher.desk.hype import Hype, measure

# How much each source counts toward the net sentiment.
# ApeWisdom / YouTube / Reddit / X are loudness only (weight 0).
# Statements (Trump / X policy) and Street are light context layers.
WEIGHTS = {"News": 0.18, "Option bets": 0.18, "Insiders": 0.14, "Price trend": 0.14, "Short sellers": 0.09,
           "StockTwits": 0.09, "Consumers": 0.08, "Statements": 0.12, "Street": 0.08,
           "Reddit": 0.0, "X": 0.0, "ApeWisdom": 0.0, "YouTube": 0.0}
P_MIN, P_MAX = 25, 80
MARKET_UP_PCT = 54  # share of two-week windows a typical stock ends higher, when its own history is missing

# (sessions, short label, price metric key prefix) — ~2 weeks / ~2 months / ~6 months
HORIZONS = ((10, "2 weeks", "similar_10d"), (42, "2 months", "similar_42d"), (126, "6 months", "similar_126d"))

# Bias · Action vocabulary (``Decision.setup`` is ``f"{bias} / {action}"``).
BIAS_UP, BIAS_DOWN, BIAS_MIXED, BIAS_FLAT = "Up", "Down", "Mixed", "Flat"
ACTION_SETUP, ACTION_WAIT, ACTION_NO_EDGE, ACTION_CROWDED = "Setup", "Wait", "No edge", "Crowded"


@dataclass
class Gate:
    """One tradability check: Chance, Evidence, or Sources."""
    name: str
    passed: bool
    detail: str

    @property
    def mark(self) -> str:
        return "✓" if self.passed else "✗"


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


def _at_move(close: float | None, pct: float | None) -> float | None:
    """Dollar price after a percent move from ``close``."""
    if close is None or pct is None or close <= 0:
        return None
    return round(close * (1 + pct / 100), 2)


@dataclass
class Horizon:
    sessions: int
    label: str
    p_up: int
    prior: int
    prior_source: str
    low: float | None = None
    high: float | None = None
    typical: float | None = None
    hype_outlook: str = ""  # how the talk may evolve over this horizon
    target: float | None = None
    target_low: float | None = None
    target_high: float | None = None

    @property
    def side(self) -> str:
        return "up" if self.p_up >= 55 else "down" if self.p_up <= 45 else "none"

    def chance_text(self) -> str:
        """Short label: always as chance the price finishes this horizon higher."""
        return f"{self.p_up}% chance up"

    def range_text(self) -> str:
        if self.low is None:
            return "—"
        return f"{self.low:+.1f}% to {self.high:+.1f}%"

    def target_text(self) -> str:
        if self.target is None:
            return "—"
        if self.target_low is None or self.target_high is None:
            return f"${self.target:,.2f}"
        return f"${self.target:,.2f} (${self.target_low:,.2f}–${self.target_high:,.2f})"


@dataclass
class Decision:
    setup: str  # "{bias} · {action}" (e.g. "Up · Setup"); use display_setup for (n/3)
    p_up: int  # chance (%) the stock is higher ~10 sessions later; one of three Action gates
    prior: int
    prior_source: str
    sentiment: int
    agree_up: int
    agree_down: int
    confidence: str
    bias: str = BIAS_FLAT  # Up / Down / Mixed / Flat
    action: str = ACTION_NO_EDGE  # Setup / Wait / No edge / Crowded
    low: float | None = None
    high: float | None = None
    typical: float | None = None
    board: list[Reading] = field(default_factory=list)
    reasons_for: list[str] = field(default_factory=list)
    reasons_against: list[str] = field(default_factory=list)
    changes_it: str = ""
    # Hype is a second read; it can brake Action to Crowded but never flips Bias.
    phase: str = "Quiet"
    hype_verdict: str = "No hype"
    hype_score: int = 0
    velocity: float | None = None
    breadth: int = 0
    horizons: list[Horizon] = field(default_factory=list)
    hype: Hype | None = None
    platforms: list[dict] = field(default_factory=list)
    # Today's close and a ~2-week target from this stock's own typical move after similar weeks.
    close: float | None = None
    target: float | None = None
    target_low: float | None = None
    target_high: float | None = None
    # Honest chance recipe: prior / board / judge deltas and whether clipped.
    chance_recipe: str = ""
    # Street / analyst summary (Yahoo) and related click-outs.
    street: dict = field(default_factory=dict)
    related: dict = field(default_factory=dict)
    reddit_subs: dict = field(default_factory=dict)
    # Busiest Reddit threads with permalinks (for the HTML card).
    top_threads: list[dict] = field(default_factory=list)
    # Trump Truth / X statement triggers for the card rail.
    statements: list[dict] = field(default_factory=list)
    # Tradability checklist: Chance / Evidence / Sources (empty when Flat).
    gates: list[Gate] = field(default_factory=list)
    gate_score: int | None = None  # 0–3 when gates scored; None when Flat
    # Act-on probability: raw p_up haircut toward 50 when quality is weak.
    usable_up: int | None = None
    usable_penalty: int = 0
    usable_reasons: list[str] = field(default_factory=list)
    usable_recipe: str = ""
    tape_vs_lean: str = "mixed"  # support | fight | mixed
    conviction: int = 0  # 0–100 trust in pressing the usable lean

    @property
    def side(self) -> str:
        if self.bias == BIAS_UP:
            return "up"
        if self.bias == BIAS_DOWN:
            return "down"
        return "up" if self.p_up >= 55 else "down" if self.p_up <= 45 else "none"

    @property
    def display_setup(self) -> str:
        """Bias · Action with (n/3) when the tradability gates were scored."""
        if self.gate_score is None:
            return self.setup
        return f"{self.setup} ({self.gate_score}/3)"

    @property
    def act_up(self) -> int:
        """Chance-up to act on (usable when set, else raw)."""
        return self.p_up if self.usable_up is None else self.usable_up

    def usable_text(self) -> str:
        """Short table label for the act-on chance."""
        return f"{self.act_up}% usable up"

    @property
    def strength(self) -> int:
        """For sorting: Setup first, then Crowded, Wait, No edge; then usable extremity + conviction."""
        rank = {ACTION_SETUP: 3, ACTION_CROWDED: 2, ACTION_WAIT: 1, ACTION_NO_EDGE: 0}.get(self.action, 0)
        return rank * 1000 + abs(self.act_up - 50) * 10 + min(self.conviction, 99)

    @property
    def hype_short(self) -> str:
        """Compact hype label for the summary table."""
        if self.hype_verdict.startswith("Real hype"):
            return self.phase if self.phase != "Quiet" else "Real"
        if self.hype_verdict == "Thin hype":
            return "Thin"
        if self.hype_verdict == "Pump risk":
            return "Pump"
        return "Quiet"

    def chance_text(self) -> str:
        """Short table label: always chance the price is up ~10 trading days from now."""
        return f"{self.p_up}% chance up"

    def odds_line(self) -> str:
        """Full sentence for cards and plain words."""
        return (f"{self.p_up}% chance the price is higher in about two weeks "
                f"(~10 trading days)")

    def range_text(self) -> str:
        if self.low is None:
            return "—"
        return f"{self.low:+.1f}% to {self.high:+.1f}%"

    def target_text(self) -> str:
        """Typical ~2-week price from today's close; band is the usual middle half."""
        if self.target is None:
            return "—"
        if self.target_low is None or self.target_high is None:
            return f"${self.target:,.2f}"
        return f"${self.target:,.2f}"

    def target_band_text(self) -> str:
        if self.target is None:
            return "—"
        if self.target_low is None or self.target_high is None:
            return f"${self.target:,.2f}"
        return f"${self.target:,.2f} (usual ${self.target_low:,.2f}–${self.target_high:,.2f})"

    def horizon(self, sessions: int) -> Horizon | None:
        return next((h for h in self.horizons if h.sessions == sessions), None)


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def _sign(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def _money(v: float) -> str:
    return f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K"


# ---------------------------------------------------------------- the board

def _news_reading(d) -> Reading:
    """Massive tone when it scored articles; otherwise Yahoo headlines with no direction.

    Yahoo has no sentiment. A headline count still occupies the News row at
    strength 0, so a missing Massive key does not drop a 0.18-weight source.
    When stories carry a tone, only titles about this company that agree with
    the move can vote. The stored net tone is left as the raw feed.
    """
    # Local import: outlook already imports this module, and the story rule lives with names_company.
    from trade_researcher.desk.outlook import scored_news

    scored = scored_news(d)
    if scored is not None:
        direction, strength, detail = scored
        return Reading("News", direction, strength, detail)
    massive = d.m("massive_news")
    n, tone = massive.get("articles") or 0, massive.get("net_tone")
    if n and tone is not None:
        direction = _sign(tone) if abs(tone) >= 0.2 and n >= 2 else 0
        label = "mostly positive" if tone >= 0.2 else "mostly negative" if tone <= -0.2 else "mixed"
        return Reading("News", direction, _clip(abs(tone)) * _clip(n / 8),
                       f"{n} articles this week, tone {tone:+.2f} ({label})")
    if n:
        return Reading("News", 0, 0, f"{n} articles this week", True)
    yahoo_n = d.m("news").get("articles") or 0
    if yahoo_n:
        noun = "headline" if yahoo_n == 1 else "headlines"
        return Reading("News", 0, 0, f"{yahoo_n} Yahoo {noun} this week, no scored tone", True)
    return Reading("News", 0, 0, "no news this week", False)


def _statement_rows(verification) -> list[dict]:
    """Trump Truth / X followed triggers → card + board rows."""
    if verification is None:
        return []
    out = []
    for t in getattr(verification, "triggers", []) or []:
        src = t.source or ""
        if not (src.startswith("Trump") or src.startswith("X @")):
            continue
        if src.startswith("Trump"):
            tag = "Truth · Trump"
        else:
            tag = f"X · {src.removeprefix('X ').strip()}"
        direction = (t.direction or "").lower()
        out.append({
            "tag": tag, "source": src, "text": t.headline or "",
            "url": getattr(t, "url", "") or "", "direction": direction,
            "at": t.at.isoformat() if getattr(t, "at", None) else "",
        })
    return out


def board(d, verification=None) -> list[Reading]:
    """One reading per source, from the metrics the desk already collected."""
    out = []
    out.append(_news_reading(d))

    statements = _statement_rows(verification)
    if statements:
        dirs = [1 if s["direction"] == "up" else -1 if s["direction"] == "down" else 0 for s in statements]
        lean = sum(dirs)
        direction = 1 if lean > 0 else -1 if lean < 0 else 0
        # A clear claimed effect is a primary statement; unclear still shows as context.
        strength = 0.7 if direction else 0.35
        lead = statements[0]
        out.append(Reading("Statements", direction, strength,
                           f"{lead['tag']}: {lead['text'][:140]}"
                           + (f" (+{len(statements) - 1} more)" if len(statements) > 1 else ""),
                           True))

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

    ape = d.m("apewisdom")
    if ape.get("mentions"):
        mult = ape.get("multiple")
        by_sub = ape.get("by_subreddit") or {}
        sub_bit = ", ".join(f"{k} {v}" for k, v in list(by_sub.items())[:4]) if by_sub else ""
        out.append(Reading("ApeWisdom", 0, 0,
                           f"{ape['mentions']} Reddit/4chan mentions"
                           + (f", {mult}× its usual" if mult else "")
                           + (f" ({sub_bit})" if sub_bit else "")
                           + (f" across {', '.join(ape['communities'])}" if ape.get("communities") and not sub_bit else ""),
                           True))
    else:
        out.append(Reading("ApeWisdom", 0, 0, "not on the mention board", bool(ape.get("available"))))

    rd = d.m("reddit")
    rd_posts = rd.get("posts") or rd.get("hot_posts_mentioning") or 0
    out.append(Reading("Reddit", 0, 0, f"{rd_posts} posts" + (
        f", {rd['total_comments']:,} comments" if rd.get("total_comments") else "") + " (how loud, not which way)",
        bool(rd.get("posts") or rd.get("hot_posts_mentioning"))))
    yt = d.m("youtube")
    if yt.get("available"):
        out.append(Reading("YouTube", 0, 0,
                           f"{yt.get('videos_7d', 0)} videos in 7 days"
                           + (f", last 2 days {yt['pace_x']}× the prior pace" if yt.get("pace_x") else ""),
                           True))
    x = d.m("x")
    if x:
        out.append(Reading("X", 0, 0, f"{x.get('posts_per_day') or x.get('posts', 0)} posts a day "
                                      "(how loud, not which way)", bool(x.get("posts"))))

    street = d.m("street")
    if street.get("available"):
        direction = int(street.get("value") or 0)
        # Consensus alone is soft; recent upgrades/downgrades strengthen the lean.
        actions = (street.get("upgrades") or 0) + (street.get("downgrades") or 0)
        strength = _clip(0.25 + 0.15 * min(actions, 3) + (0.2 if abs(street.get("upside") or 0) >= 15 else 0))
        rec = street.get("recommendation_key") or ""
        n_an = street.get("n_analysts")
        head = f"{rec} · {n_an} analysts" if rec and n_an else (f"{n_an} analysts" if n_an else rec)
        if street.get("target_text") and street.get("upside_text"):
            detail = (f"{head + '; ' if head else ''}{street['label']}: mean target "
                      f"{street['target_text']} ({street['upside_text']})"
                      + (f"; {street['upgrades']} upgrades / {street['downgrades']} cuts"
                         if actions else ""))
        else:
            detail = head or street.get("pill") or street.get("note") or "Street view"
        out.append(Reading("Street", direction if direction or actions else 0, strength if direction or actions else 0.2,
                           detail, True))
    else:
        out.append(Reading("Street", 0, 0, street.get("note") or "no Street data", False))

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
        detail = f"{sales} sales ({_money(value)}), no buys"
        if ins.get("sale_start") and ins.get("sale_end"):
            detail += f", {ins['sale_start']} to {ins['sale_end']}"
        low, high = ins.get("sale_price_low"), ins.get("sale_price_high")
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            detail += f" at ${low:,.2f}" if low == high else f" at ${low:,.2f}–${high:,.2f}"
        out.append(Reading("Insiders", -1 if value >= 5e6 else 0, _clip(value / 5e7), detail))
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


def chance_parts(prior: float, sentiment: int, judge_up: float | None) -> dict:
    """Break the blend into prior → board → judge → clip for the recipe line."""
    after_board = _prob(_logit(prior) + 1.0 * sentiment / 100)
    board_delta = round(after_board - prior)
    x = _logit(prior) + 1.0 * sentiment / 100
    if judge_up is not None:
        x += 0.5 * (_logit(judge_up) - _logit(50))
    raw = _prob(x)
    judge_delta = round(raw - after_board)
    p_up = round(min(max(raw, P_MIN), P_MAX))
    return {
        "prior": round(prior), "board_delta": board_delta, "judge_delta": judge_delta,
        "raw": round(raw), "p_up": p_up, "clipped": p_up != round(raw),
    }


def chance_recipe_text(parts: dict, confidence: str = "") -> str:
    """Plain sentence: history → sources → desk near-term read → final chance."""
    prior = parts["prior"]
    board = parts["board_delta"]
    judge = parts["judge_delta"]
    p_up = parts["p_up"]
    after_board = prior + board
    bits = [f"After similar weeks, this stock was higher {prior}% of the time"]
    if board:
        direction = "up" if board > 0 else "down"
        bits.append(f"Sources leaning {direction} nudged that to {after_board}%")
    else:
        bits.append("Sources did not move that read")
    if judge:
        verb = "pushed" if judge > 0 else "pulled"
        bits.append(f"The desk's near-term read {verb} it to {p_up}%")
    else:
        bits.append(f"Landing at {p_up}%")
    text = ". ".join(bits) + "."
    if parts.get("clipped"):
        text += f" Held inside {P_MIN}–{P_MAX}%."
    if confidence:
        text += f" {confidence} confidence."
    return text


def two_week_chance(prior: float, sentiment: int, judge_up: float | None) -> int:
    """The chance (%) it is higher in two weeks: the base rate, moved by the board and by the judge."""
    return chance_parts(prior, sentiment, judge_up)["p_up"]


def horizon_chance(prior: float, sentiment: int, judge_up: float | None) -> int:
    """Chance (%) higher over any horizon: same blend as the two-week call (no hype nudge)."""
    return two_week_chance(prior, sentiment, judge_up)


def _horizon_lean(p_up: int) -> str:
    """Coarse lean for one horizon chance: up / down / flat."""
    if p_up >= 55:
        return "up"
    if p_up <= 45:
        return "down"
    return "flat"


def classify_bias(p_2w: int, p_2m: int | None) -> str:
    """Stance from ~2w and ~2m chances. Conflicting → Mixed; both flat → Flat."""
    a = _horizon_lean(p_2w)
    b = _horizon_lean(p_2m) if p_2m is not None else a
    if (a == "up" and b == "down") or (a == "down" and b == "up"):
        return BIAS_MIXED
    if a == "up" or b == "up":
        return BIAS_UP
    if a == "down" or b == "down":
        return BIAS_DOWN
    return BIAS_FLAT


def tradability_gates(bias: str, p_up: int, evidence: int, agree_up: int, agree_down: int) -> list[Gate]:
    """Chance / Evidence / Sources for a directional (or Mixed) lean. Empty when Flat."""
    if bias == BIAS_FLAT:
        return []
    if bias == BIAS_DOWN or (bias == BIAS_MIXED and p_up < 50):
        chance_ok = p_up <= 40
        chance_detail = f"{p_up}% ≤ 40" if chance_ok else f"{p_up}% (need ≤40)"
        n_src = agree_down
    else:
        chance_ok = p_up >= 60
        chance_detail = f"{p_up}% ≥ 60" if chance_ok else f"{p_up}% (need ≥60)"
        n_src = agree_up
    ev_ok = evidence >= 50
    src_ok = n_src >= 2
    return [
        Gate("Chance", chance_ok, chance_detail),
        Gate("Evidence", ev_ok, f"{evidence}/100" + (" ≥ 50" if ev_ok else " (need ≥50)")),
        Gate("Sources", src_ok, f"{n_src} agreeing" + ("" if src_ok else " (need ≥2)")),
    ]


def classify_action(bias: str, p_up: int, evidence: int, agree_up: int, agree_down: int,
                    phase: str, hype_verdict: str) -> str:
    """Tradability from the 2-of-3 gate score. Pump-risk → Crowded; never flips Bias.

    ``phase`` is accepted for call-site symmetry with hype measure; Peaking stays in the
    Hype column and does not by itself block Setup.
    """
    _ = phase
    if bias == BIAS_FLAT:
        return ACTION_NO_EDGE
    if hype_verdict == "Pump risk":
        return ACTION_CROWDED
    if bias == BIAS_MIXED:
        return ACTION_WAIT
    n = sum(1 for g in tradability_gates(bias, p_up, evidence, agree_up, agree_down) if g.passed)
    if n >= 3:
        return ACTION_SETUP
    if n >= 2:
        return ACTION_WAIT
    return ACTION_NO_EDGE


def label_setup(bias: str, action: str) -> str:
    """Board / card base string (append (n/3) via Decision.display_setup)."""
    return f"{bias} / {action}"


def _lean_from_bias(bias: str, p_up: int) -> int:
    """+1 up / -1 down / 0 none — for tape-vs-call votes."""
    if bias == BIAS_UP:
        return 1
    if bias == BIAS_DOWN:
        return -1
    if p_up >= 55:
        return 1
    if p_up <= 45:
        return -1
    return 0


def tape_vs_lean(d, lean: int) -> str:
    """Massive wire/shorts/peers vs the call lean → support | fight | mixed.

    Uses blocks already on the dossier (no extra API). Empty tape → mixed.
    """
    if lean == 0 or d is None:
        return "mixed"
    try:
        from trade_researcher.dataflows.sources.massive import rail_from_dossier
        rail = rail_from_dossier(d)
    except Exception:
        return "mixed"
    if not rail.get("available"):
        return "mixed"
    score = 0  # +support / -fight vs lean
    tone = rail.get("net_tone")
    if tone is not None:
        if tone >= 0.15:
            score += 1 if lean > 0 else -1
        elif tone <= -0.15:
            score += 1 if lean < 0 else -1
    chg = rail.get("si_change_vs_prior_report_pct")
    if chg is not None:
        if chg >= 10:
            score += -1 if lean > 0 else 1
        elif chg <= -10:
            score += 1 if lean > 0 else -1
    vs5 = rail.get("vs_peers_5d_pts")
    if vs5 is not None:
        if vs5 >= 2:
            score += 1 if lean > 0 else -1
        elif vs5 <= -2:
            score += -1 if lean > 0 else 1
    if score >= 2:
        return "support"
    if score <= -2:
        return "fight"
    return "mixed"


def usable_chance(p_up: int, evidence: int, gate_score: int | None, hype_verdict: str,
                  tape_kind: str, phase: str = "") -> tuple[int, int, list[str]]:
    """Haircut raw ``p_up`` toward 50 when quality is weak.

    Returns ``(usable_up, applied_penalty_points, reason bits)``. The
    adjustment stops at 50 even when the quality penalties are larger.
    """
    penalty = 0
    reasons: list[str] = []
    if gate_score is None:
        penalty += 8
        reasons.append("no gates (flat)")
    elif gate_score <= 0:
        penalty += 14
        reasons.append("gates 0/3")
    elif gate_score == 1:
        penalty += 10
        reasons.append("gates 1/3")
    elif gate_score == 2:
        penalty += 6
        reasons.append("gates 2/3")
    if evidence < 30:
        penalty += 12
        reasons.append(f"thin evidence {evidence}")
    elif evidence < 50:
        penalty += 8
        reasons.append(f"soft evidence {evidence}")
    elif evidence < 70:
        penalty += 3
        reasons.append(f"fair evidence {evidence}")
    if hype_verdict == "Pump risk":
        penalty += 10
        reasons.append("pump risk")
    elif phase == "Peaking":
        penalty += 4
        reasons.append("hype peaking")
    if tape_kind == "fight":
        penalty += 8
        reasons.append("tape fights lean")
    elif tape_kind == "support" and penalty:
        shave = min(2, penalty)
        penalty -= shave
        reasons.append("tape confirms (−2)")
    penalty = min(penalty, abs(p_up - 50))
    pull = 1 if p_up >= 50 else -1
    usable = int(round(p_up - pull * penalty))
    usable = max(P_MIN, min(P_MAX, usable))
    return usable, penalty, reasons


def usable_recipe_text(p_up: int, usable_up: int, penalty: int, reasons: list[str]) -> str:
    """Plain line: raw → haircut → usable."""
    if usable_up == p_up and not penalty:
        if reasons:
            return f"Usable chance equals raw {p_up}% because it is already neutral."
        return f"Usable chance equals raw {p_up}% — quality did not haircut the lean."
    why = "; ".join(reasons) if reasons else "quality haircut"
    return (f"Raw {p_up}% chance up → usable {usable_up}% "
            f"(pulled {penalty} pts toward a coin flip: {why}).")


def conviction_score(usable_up: int, gate_score: int | None, evidence: int,
                     tape_kind: str, hype_verdict: str) -> int:
    """0–100 trust in pressing the usable lean (extremity × quality)."""
    extremity = abs(usable_up - 50)  # 0–30 inside the clip band
    q = 20
    if gate_score == 3:
        q += 30
    elif gate_score == 2:
        q += 14
    elif gate_score == 1:
        q += 4
    q += min(30, max(0, evidence) // 3)  # 0–30-ish from evidence
    if tape_kind == "support":
        q += 10
    elif tape_kind == "fight":
        q -= 12
    if hype_verdict == "Pump risk":
        q -= 18
    return max(0, min(100, round(extremity * 1.4 + q * 0.55)))


def _judge_up(call: dict, k: dict) -> float | None:
    near = (call or {}).get("near_term")
    if not near:
        return None
    p = k.get("near_probability_pct") or near.get("probability_pct") or 50
    return p if near["direction"] == "up" else 100 - p if near["direction"] == "down" else 50


def _hype_outlook(phase: str, sessions: int, verdict: str = "") -> str:
    """How the talk may evolve; informational only — does not move the chance."""
    if verdict == "Thin hype":
        return "hype is thin"
    if verdict == "No hype" or phase == "Quiet":
        return "no hype to track"
    if phase in ("Emerging", "Building"):
        if sessions <= 10:
            return "hype likely still building"
        return "hype may cool as the story ages"
    if phase == "Peaking":
        if sessions <= 2:
            return "hype near a peak; short burst possible"
        return "give-back risk as hype fades"
    if phase == "Fading":
        return "hype already fading"
    return "unclear"


def _prior_for(price: dict, key: str) -> tuple[int, str]:
    if price.get(f"{key}_n"):
        return (price[f"{key}_up_pct"],
                f"rose {price[f'{key}_up_pct']}% of the time after the {price[f'{key}_n']} past weeks like this")
    if key != "similar_10d" and price.get("similar_10d_n"):
        return (price["similar_10d_up_pct"],
                f"rose {price['similar_10d_up_pct']}% of the time over two weeks after similar weeks "
                f"(no clean sample for this horizon)")
    return MARKET_UP_PCT, "no history for this stock; a typical stock is higher later 54% of the time"


def decide(d, call: dict, k: dict, evidence: int, verification=None) -> Decision:
    hype = measure(d)
    readings = board(d, verification)
    sentiment = net_sentiment(readings)
    judge = _judge_up(call, k)
    price = d.m("price")
    statements = _statement_rows(verification)
    street_m = d.m("street")
    related = street_m.get("related") or {}
    reddit_subs = d.m("apewisdom").get("by_subreddit") or {}
    top_threads = list(d.m("reddit").get("top_threads") or [])[:3]

    # Primary two-week call — original rules, unchanged by hype.
    if price.get("similar_10d_n"):
        prior, source = price["similar_10d_up_pct"], (
            f"rose {price['similar_10d_up_pct']}% of the time over two weeks after the "
            f"{price['similar_10d_n']} past weeks like this")
    else:
        prior, source = MARKET_UP_PCT, (
            "no history for this stock; a typical stock is higher two weeks later 54% of the time")
    parts = chance_parts(prior, sentiment, judge)
    p_up = parts["p_up"]

    up = [r for r in readings if r.counts and r.direction > 0]
    down = [r for r in readings if r.counts and r.direction < 0]

    close = price.get("close")
    low_pct, high_pct = price.get("similar_10d_p25_pct"), price.get("similar_10d_p75_pct")
    typical_pct = price.get("similar_10d_median_pct")

    # Three-horizon outlook: same blend as the two-week call; 10-session row matches p_up.
    horizons = []
    for sessions, label, key in HORIZONS:
        if sessions == 10:
            h_prior, h_source, h_p = prior, source, p_up
            h_low, h_high, h_typ = low_pct, high_pct, typical_pct
        else:
            h_prior, h_source = _prior_for(price, key)
            h_p = horizon_chance(h_prior, sentiment, judge)
            h_low, h_high = price.get(f"{key}_p25_pct"), price.get(f"{key}_p75_pct")
            h_typ = price.get(f"{key}_median_pct")
        horizons.append(Horizon(
            sessions=sessions, label=label, p_up=h_p, prior=h_prior, prior_source=h_source,
            low=h_low, high=h_high, typical=h_typ,
            hype_outlook=_hype_outlook(hype.phase, sessions, hype.verdict),
            target=_at_move(close, h_typ), target_low=_at_move(close, h_low),
            target_high=_at_move(close, h_high),
        ))

    p_2m = next((h.p_up for h in horizons if h.sessions == 42), None)
    bias = classify_bias(p_up, p_2m)
    gates = tradability_gates(bias, p_up, evidence, len(up), len(down))
    gate_score = sum(1 for g in gates if g.passed) if gates else None
    action = classify_action(bias, p_up, evidence, len(up), len(down), hype.phase, hype.verdict)
    setup = label_setup(bias, action)
    lean = _lean_from_bias(bias, p_up)
    tape_kind = tape_vs_lean(d, lean)
    usable_up, usable_penalty, usable_reasons = usable_chance(
        p_up, evidence, gate_score, hype.verdict, tape_kind, hype.phase)
    usable_line = usable_recipe_text(p_up, usable_up, usable_penalty, usable_reasons)
    conviction = conviction_score(usable_up, gate_score, evidence, tape_kind, hype.verdict)
    agreeing = up if bias == BIAS_UP else down if bias == BIAS_DOWN else (up if p_up >= 50 else down)
    confidence = ("High" if action == ACTION_SETUP and len(agreeing) >= 3 and evidence >= 70
                  else "Medium" if action == ACTION_SETUP or (len(agreeing) >= 2 and evidence >= 50)
                  else "Low")
    recipe = chance_recipe_text(parts, confidence)

    def key_fn(r):
        return WEIGHTS.get(r.source, 0) * r.strength

    if bias == BIAS_DOWN:
        favour, oppose = down, up
    elif bias == BIAS_UP:
        favour, oppose = up, down
    else:
        favour, oppose = (up, down) if p_up >= 50 else (down, up)
    reasons_for = [f"{r.source}: {r.detail}" for r in sorted(favour, key=key_fn, reverse=True)[:3]]
    reasons_for.append(f"Its history: {source}")
    reasons_against = [f"{r.source}: {r.detail}" for r in sorted(oppose, key=key_fn, reverse=True)[:2]]
    if hype.verdict == "Pump risk":
        reasons_against = list(dict.fromkeys([*hype.reasons[:2], *reasons_against]))[:3]
    elif hype.phase == "Peaking" and hype.reasons:
        reasons_against = list(dict.fromkeys([*hype.reasons[:1], *reasons_against]))[:3]
    elif hype.score >= 40 and hype.reasons:
        # A real-hype note as context, not as the setup reason.
        reasons_for = list(dict.fromkeys([hype.reasons[0], *reasons_for]))[:4]
    near = (call or {}).get("near_term")
    if near and near.get("why"):
        reasons_for.append(f"The desk's read: {near['why']}")
    street_summary = {
        "pill": street_m.get("pill") or "",
        "label": street_m.get("label") or "",
        "target_text": street_m.get("target_text") or "—",
        "upside_text": street_m.get("upside_text") or "—",
        "target_high_text": street_m.get("target_high_text") or "",
        "target_low_text": street_m.get("target_low_text") or "",
        "n_analysts": street_m.get("n_analysts"),
        "recommendation_key": street_m.get("recommendation_key") or "",
        "recommendation_mean": street_m.get("recommendation_mean"),
        "upgrades": street_m.get("upgrades") or 0,
        "downgrades": street_m.get("downgrades") or 0,
        "note": street_m.get("note") or "",
        "actions": street_m.get("actions") or [],
        "rating_news": street_m.get("rating_news") or [],
        "available": bool(street_m.get("available")),
    }
    return Decision(
        setup=setup, p_up=p_up, prior=prior, prior_source=source, sentiment=sentiment,
        agree_up=len(up), agree_down=len(down), confidence=confidence,
        bias=bias, action=action,
        low=low_pct, high=high_pct, typical=typical_pct, board=readings, reasons_for=reasons_for,
        reasons_against=reasons_against, changes_it=(call or {}).get("invalidation", ""),
        phase=hype.phase, hype_verdict=hype.verdict, hype_score=hype.score,
        velocity=hype.velocity, breadth=hype.breadth, horizons=horizons, hype=hype,
        platforms=hype.platforms_table(), close=close,
        target=_at_move(close, typical_pct), target_low=_at_move(close, low_pct),
        target_high=_at_move(close, high_pct), chance_recipe=recipe,
        street=street_summary, related=related, reddit_subs=reddit_subs,
        top_threads=top_threads, statements=statements,
        gates=gates, gate_score=gate_score,
        usable_up=usable_up, usable_penalty=usable_penalty, usable_reasons=usable_reasons,
        usable_recipe=usable_line, tape_vs_lean=tape_kind, conviction=conviction,
    )


def lines(dec: Decision) -> list[str]:
    """The decision in a few plain lines: the call, target, hype, horizons, why, against."""
    out = [f"{dec.display_setup}: {dec.usable_text()} · raw {dec.p_up}% · conviction {dec.conviction}/100 "
           f"({dec.confidence.lower()} confidence)."]
    if dec.usable_recipe:
        out.append(f"Usable: {dec.usable_recipe.rstrip('.')}.")
    if dec.gates:
        bits = " · ".join(f"{g.mark} {g.name} {g.detail}" for g in dec.gates)
        out.append(f"Gates ({dec.gate_score}/3): {bits}.")
    if dec.chance_recipe:
        out.append(f"Chance recipe: {dec.chance_recipe.rstrip('.')}.")
    if dec.target is not None:
        move = f", typical {dec.typical:+.1f}%" if dec.typical is not None else ""
        out.append(f"About-two-week target: {dec.target_band_text()}{move}.")
    elif dec.low is not None:
        out.append(f"Usual move over two weeks: {dec.range_text()}"
                   + (f", typical {dec.typical:+.1f}%" if dec.typical is not None else "") + ".")
    out += [f"Starting point: {dec.prior_source}.",
            f"Hype: {dec.hype_short} ({dec.hype_verdict.lower()}, score {dec.hype_score}/100"
            + (f", {dec.velocity}× usual" if dec.velocity is not None else "")
            + f", {dec.breadth} platform(s) elevated)."]
    for h in dec.horizons:
        bit = f"Next {h.label}: {h.chance_text()}"
        if h.target is not None:
            bit += f" · target {h.target_text()}"
        elif h.low is not None:
            bit += f" · usual {h.range_text()}"
        bit += f" ({h.hype_outlook})."
        out.append(bit)
    out += [f"For: {r}" for r in dec.reasons_for]
    out += [f"Against: {r}" for r in dec.reasons_against]
    if dec.changes_it:
        out.append(f"Would change it: {dec.changes_it}")
    return out


def board_lines(dec: Decision) -> list[str]:
    rows = [f"{r.arrow} {r.source}: {r.detail}" for r in dec.board if r.has_data or r.source in ("News", "Insiders")]
    lean = "leans up" if dec.sentiment >= 15 else "leans down" if dec.sentiment <= -15 else "mixed"
    return rows + [f"Overall {dec.sentiment:+d} ({lean}): {dec.agree_up} source(s) up, {dec.agree_down} down."]
