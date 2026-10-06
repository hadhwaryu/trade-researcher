"""The Catalyst Judge's typed call, and the figures the code derives from it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Scenario(BaseModel):
    name: str = Field(description="Short label, e.g. 'Earnings beat extends breakout'")
    direction: Literal["up", "down", "flat"]
    probability_pct: int = Field(ge=0, le=100, description="Chance this scenario plays out within the horizon")
    move_pct: float = Field(description="Signed % price move from the last close if it plays out, e.g. 8 or -12")
    trigger: str = Field(description="The observable event that would set it off or confirm it")


class CatalystCall(BaseModel):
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
    if expected >= 1.5 and p_up > p_down:
        skew = "Bullish"
    elif expected <= -1.5 and p_down > p_up:
        skew = "Bearish"
    else:
        skew = "Two-sided" if size >= 4 else "Neutral"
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
    return out
