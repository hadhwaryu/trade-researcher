"""The judge's typed call, and the figures the code derives from it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Scenario(BaseModel):
    name: str = Field(description="Short label, e.g. 'Earnings beat extends breakout'")
    direction: Literal["up", "down", "flat"]
    probability_pct: int = Field(ge=0, le=100, description="Chance this scenario plays out within the horizon")
    move_pct: float = Field(description="Signed % price move from the last close if it plays out, e.g. 8 or -12")
    trigger: str = Field(description="The observable event that would set it off or confirm it")
    drivers: str = Field(
        default="",
        description="What must differ for this case (growth, flow, event, crowding) — short, concrete",
    )


class NearTerm(BaseModel):
    sessions: int = Field(ge=1, le=10, description="Trading sessions this covers, usually 5 to 10 (one to two weeks)")
    direction: Literal["up", "down", "flat"]
    probability_pct: int = Field(ge=0, le=100, description="Chance the stock moves that way over those sessions")
    move_low_pct: float = Field(description="Signed % move at the small end of the likely range, e.g. 2 or -3")
    move_high_pct: float = Field(description="Signed % move at the large end of the likely range, e.g. 7 or -9")
    why: str = Field(description="One or two sentences: the momentum, flow or event behind it, citing the base rate "
                                 "of what this stock did after its past big days when the data has it")


class CatalystCall(BaseModel):
    headline: str | None = Field(default=None, description="The catalyst in one plain line, e.g. 'Vaxcyte raises "
                                                           "$1B a day after its Phase 3 win'")
    blip: str = Field(description="Two or three plain sentences: what is going on, what is being missed, "
                                  "and what you think happens next and by when")
    whats_happening: str = Field(description="The current story in the data, with its key figures")
    under_the_radar: str = Field(description="What matters but is not being discussed, and what it could cause; "
                                             "'nothing material' if so")
    primary_catalyst: str = Field(description="The single event most likely to move the price in the horizon")
    catalyst_date: str = Field(description="YYYY-MM-DD of that event, or 'unscheduled'")
    horizon_days: int = Field(ge=1, le=120, description="Calendar days this call covers, chosen from the catalyst")
    horizon_reason: str = Field(description="Why this horizon")
    scenarios: list[Scenario] = Field(min_length=2, max_length=4)
    near_term: NearTerm | None = Field(default=None, description="The next one to two weeks: higher or lower by "
                                                                 "then, how likely, and by how much?")
    conviction: int = Field(ge=0, le=100, description="How strongly the evidence supports the skew of the scenarios")
    watch: list[str] = Field(min_length=1, max_length=5, description="Concrete things to watch, each checkable")
    invalidation: str = Field(description="What would prove this call wrong")


def derive(call: dict, coverage: float, implied_move: float | None) -> dict:
    """Figures computed from the judge's scenarios, so the arithmetic is never the model's.

    Probabilities are scaled to sum to 100. The expected move is the
    probability-weighted move; the expected size is the same with every move
    taken as positive, to compare with what options price. Confidence discounts
    the judge's conviction by the share of sources that answered.
    """
    scenarios = call.get("scenarios") or []
    total = sum(max(s.get("probability_pct", 0), 0) for s in scenarios)
    if not scenarios or total <= 0:
        return {}
    weights = [max(s.get("probability_pct", 0), 0) / total for s in scenarios]
    moves = [float(s.get("move_pct") or 0) for s in scenarios]
    expected = sum(w * m for w, m in zip(weights, moves, strict=True))
    size = sum(w * abs(m) for w, m in zip(weights, moves, strict=True))
    p_up = sum(w for w, s in zip(weights, scenarios, strict=True) if s.get("direction") == "up")
    p_down = sum(w for w, s in zip(weights, scenarios, strict=True) if s.get("direction") == "down")
    skew = _skew(expected, size, p_up, p_down)
    out = {
        "probabilities_normalized": round(total) != 100,
        "scenario_probabilities": [round(100 * w) for w in weights],
        "expected_move_pct": round(expected, 1),
        "expected_size_pct": round(size, 1),
        "p_up_pct": round(100 * p_up),
        "p_down_pct": round(100 * p_down),
        "skew": skew,
        "confidence": round((call.get("conviction") or 0) * (0.5 + 0.5 * coverage)),
    }
    if implied_move:
        out["options_implied_move_pct"] = implied_move
        out["size_vs_options"] = round(size / implied_move, 2)
    near = call.get("near_term")
    if near:
        out["near_direction"] = near.get("direction")
        out["near_probability_pct"] = near.get("probability_pct")
    return out


def _skew(expected: float, size: float, p_up: float, p_down: float) -> str:
    if expected >= 1.5 and p_up > p_down:
        return "Bullish"
    if expected <= -1.5 and p_down > p_up:
        return "Bearish"
    return "Two-sided" if size >= 4 else "Neutral"


_AVERAGED = ("expected_move_pct", "expected_size_pct", "p_up_pct", "p_down_pct", "confidence")


def consensus(calls: list[dict], coverage: float, implied_move: float | None) -> tuple[dict, dict]:
    """Several judge runs on the same evidence, read as one: (the representative call, the averaged figures).

    A model gives different odds on the same data from run to run; averaging the
    runs steadies the figures. The odds, expected move and next-sessions
    probability are averaged in code; the text and scenarios come from the run
    closest to that average. ``split`` is set when the runs lean opposite ways
    (one bullish, one bearish), or call the next sessions in opposite directions.
    """
    derived = [(c, derive(c, coverage, implied_move)) for c in calls]
    derived = [(c, k) for c, k in derived if k]
    if not derived:
        return (calls[0] if calls else {}), {}
    if len(derived) == 1:
        return derived[0][0], {**derived[0][1], "judge_runs": 1}
    mean = {key: sum(k[key] for _, k in derived) / len(derived) for key in _AVERAGED}

    def distance(item):
        k = item[1]
        return sum(abs(k[key] - mean[key]) for key in ("p_up_pct", "p_down_pct", "expected_move_pct"))

    chosen, base = min(derived, key=distance)
    out = {**base, **{key: round(v) if key.startswith(("p_", "conf")) else round(v, 1) for key, v in mean.items()}}
    out["skew"] = _skew(mean["expected_move_pct"], mean["expected_size_pct"], mean["p_up_pct"], mean["p_down_pct"])
    leans = [k["p_down_pct"] - k["p_up_pct"] for _, k in derived]
    skews = {k["skew"] for _, k in derived}
    nears = [(k.get("near_direction"), k.get("near_probability_pct")) for _, k in derived if k.get("near_direction")]
    out.update({
        "judge_runs": len(derived),
        "judge_skews": [k["skew"] for _, k in derived],
        "lean_spread_pts": max(leans) - min(leans),
        "split": {"Bullish", "Bearish"} <= skews or len({d for d, _ in nears} - {"flat"}) > 1,
    })
    if nears:
        same = [p for d, p in nears if d == base.get("near_direction")]
        out["near_probability_pct"] = round(sum(same) / len(same)) if same else base.get("near_probability_pct")
        out["near_directions"] = [d for d, _ in nears]
    return chosen, out
