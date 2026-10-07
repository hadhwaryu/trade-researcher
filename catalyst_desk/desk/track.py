"""The track record: every call saved, then checked against what the stock actually did two weeks later.

Each run appends its calls to ``<results_dir>/track/calls.jsonl``: the ticker, the
date, the close, the decision, the two-week chance, the catalyst type, the
sentiment and what flagged it. ``review`` scores every call at least ``HORIZON``
sessions old against the close ``HORIZON`` sessions later:

* a hit when the stock went the way the call leaned (higher for a chance of 50%+);
* the hit rate by decision, by catalyst type and by what flagged it;
* calibration: in each band of stated chances, how often the stock really rose,
  and the Brier score (0 is perfect, 0.25 is a coin flip).

A ticker called twice on the same day counts once, at its last call.
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import escape
from pathlib import Path

import pandas as pd

HORIZON = 10
_BANDS = ((0, 40, "under 40%"), (40, 50, "40-49%"), (50, 60, "50-59%"), (60, 101, "60% and up"))


def path(results_dir: str) -> Path:
    return Path(results_dir) / "track" / "calls.jsonl"


def record(results, as_of: str, results_dir: str) -> int:
    """Append each result's call; returns how many were saved."""
    rows = []
    for r in results:
        card = r.outlook
        if card is None or card.decision is None:
            continue
        dec, price = card.decision, r.dossier.m("price")
        rows.append({
            "ticker": r.ticker, "as_of": as_of, "close": price.get("close"), "setup": dec.setup, "p_up": dec.p_up,
            "prior": dec.prior, "sentiment": dec.sentiment, "evidence": card.verified,
            "catalyst_type": card.catalyst_type,
            "sources": r.verification.sources if r.verification is not None else ["by request"],
            "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        })
    if rows:
        target = path(results_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as f:
            f.writelines(json.dumps(row, default=_plain) + "\n" for row in rows)
    return len(rows)


def _plain(value):
    """numpy numbers (from pandas metrics) as plain Python ones."""
    return value.item() if hasattr(value, "item") else str(value)


def load(results_dir: str) -> list[dict]:
    """Every saved call, one per ticker and day (the last one made)."""
    target = path(results_dir)
    if not target.exists():
        return []
    latest: dict[tuple[str, str], dict] = {}
    for line in target.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        latest[(row["ticker"], row["as_of"])] = row
    return list(latest.values())


@dataclass
class Review:
    scored: list[dict] = field(default_factory=list)
    pending: int = 0
    missing: int = 0

    @property
    def hit_rate(self) -> float | None:
        return round(100 * statistics.mean(c["hit"] for c in self.scored)) if self.scored else None

    @property
    def brier(self) -> float | None:
        if not self.scored:
            return None
        return round(statistics.mean((c["p_up"] / 100 - c["rose"]) ** 2 for c in self.scored), 3)

    def by(self, key: str) -> list[tuple[str, int, int]]:
        """(group, calls, hit rate %) for each value of ``key``."""
        groups: dict[str, list[dict]] = defaultdict(list)
        for c in self.scored:
            for value in (c[key] if isinstance(c[key], list) else [c[key]]):
                groups[value].append(c)
        return sorted(((g, len(cs), round(100 * statistics.mean(c["hit"] for c in cs))) for g, cs in groups.items()),
                      key=lambda x: -x[1])

    def calibration(self) -> list[tuple[str, int, int, int]]:
        """(band, calls, average stated chance %, share that rose %) for each band of stated chances."""
        out = []
        for lo, hi, label in _BANDS:
            cs = [c for c in self.scored if lo <= c["p_up"] < hi]
            if cs:
                out.append((label, len(cs), round(statistics.mean(c["p_up"] for c in cs)),
                            round(100 * statistics.mean(c["rose"] for c in cs))))
        return out

    def summary(self) -> str:
        if not self.scored:
            return (f"No call is {HORIZON} sessions old yet ({self.pending} waiting)." if self.pending
                    else "No calls saved yet.")
        return (f"{len(self.scored)} calls checked: {self.hit_rate}% went the way they leaned; Brier score "
                f"{self.brier} (0.25 is a coin flip, lower is better). {self.pending} still waiting.")

    def html(self) -> str:
        if not self.scored:
            return f'<p class="muted">{escape(self.summary())}</p>'

        def table(head: tuple[str, ...], rows) -> str:
            return ('<table class="board"><tr>' + "".join(f"<td><b>{escape(h)}</b></td>" for h in head) + "</tr>"
                    + "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>" for row in rows)
                    + "</table>")

        return (f"<p>{escape(self.summary())}</p>"
                + "<h2>By decision</h2>" + table(("Decision", "Calls", "Went its way %"), self.by("setup"))
                + "<h2>By catalyst type</h2>" + table(("Type", "Calls", "Went its way %"), self.by("catalyst_type"))
                + "<h2>By what flagged it</h2>" + table(("Source", "Calls", "Went its way %"), self.by("sources"))
                + "<h2>Were the chances right?</h2>"
                + table(("Stated chance higher", "Calls", "Average stated", "Actually rose %"), self.calibration()))


def review(results_dir: str, today: str, prices: Callable[[str, str], pd.DataFrame | None]) -> Review:
    """Score every saved call at least ``HORIZON`` sessions old against what the stock did."""
    out = Review()
    frames: dict[str, pd.DataFrame | None] = {}
    for call in load(results_dir):
        if call["ticker"] not in frames:
            frames[call["ticker"]] = prices(call["ticker"], today)
        frame = frames[call["ticker"]]
        if frame is None or frame.empty:
            out.missing += 1
            continue
        dates = pd.to_datetime(frame["Date"]).dt.tz_localize(None).dt.normalize()
        start = int((dates <= pd.Timestamp(call["as_of"])).sum()) - 1
        if start < 0:
            out.missing += 1
            continue
        if start + HORIZON >= len(frame):
            out.pending += 1
            continue
        then, later = float(frame["Close"].iloc[start]), float(frame["Close"].iloc[start + HORIZON])
        rose = later > then
        out.scored.append({**call, "move_pct": round(100 * (later / then - 1), 2), "rose": rose,
                           "hit": rose == (call["p_up"] >= 50)})
    return out
