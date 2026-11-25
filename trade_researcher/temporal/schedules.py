"""Temporal Schedule specs for Denver weekday desk slots (R4)."""

from __future__ import annotations

from trade_researcher.desk.schedule import SLOTS


def denver_slot_specs() -> list[dict]:
    """Mon–Fri calendar times matching ``schedule.SLOTS`` (launchd / Temporal)."""
    return [
        {
            "hour": hour,
            "minute": minute,
            "timezone": "America/Denver",
            "days_of_week": [1, 2, 3, 4, 5],
        }
        for hour, minute in SLOTS
    ]
