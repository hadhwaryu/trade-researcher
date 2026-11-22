"""The track record: every call saved, then checked against what the stock and the hype did later.

Each run appends its calls to ``<results_dir>/track/calls.jsonl``: the ticker, the
date, the close, the hype verdict and phase, mention counts, the three horizon
chances, the catalyst type, the sentiment and what flagged it. ``review`` scores
every call old enough for a horizon against the close that many sessions later:

* a hit when the stock went the way that horizon's chance leaned (higher for 50%+);
* the hit rate by hype verdict, by phase, by catalyst type and by what flagged it;
* calibration per horizon: in each band of stated chances, how often the stock
  really rose, and the Brier score (0 is perfect, 0.25 is a coin flip);
* whether the talk continued, from ApeWisdom snapshots 2 and 10 days later.

A ticker called twice on the same day counts once, at its last call. The primary
numbers (``p_up``, hit rate, Brier) stay on the 10-session / 2-week horizon so
older summaries keep reading the same way.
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
HORIZONS = (10, 42, 126)
LOOKBACK_PRIOR_DAYS = 3
LOOKBACK_SESSIONS = (2, 10)
_BANDS = ((0, 40, "under 40%"), (40, 50, "40-49%"), (50, 60, "50-59%"), (60, 101, "60% and up"))
_VERDICT_LABEL = {"right": "Right", "wrong": "Wrong", "too_soon": "Too soon", "missing": "No price"}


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
        ape = r.dossier.m("apewisdom")
        horizons = {
            str(h.sessions): {"p_up": h.p_up, "prior": h.prior, "hype_outlook": h.hype_outlook}
            for h in getattr(dec, "horizons", []) or []
        }
        rows.append({
            "ticker": r.ticker, "as_of": as_of, "close": price.get("close"),
            "setup": dec.setup, "bias": getattr(dec, "bias", ""),
            "action": getattr(dec, "action", ""),
            "phase": getattr(dec, "phase", ""),
            "hype_verdict": getattr(dec, "hype_verdict", ""),
            "hype_score": getattr(dec, "hype_score", 0),
            "velocity": getattr(dec, "velocity", None),
            "breadth": getattr(dec, "breadth", 0),
            "mentions": ape.get("mentions"),
            "mentions_baseline": ape.get("baseline"),
            "p_up": dec.p_up, "prior": dec.prior, "sentiment": dec.sentiment,
            "evidence": card.verified, "catalyst_type": card.catalyst_type,
            "horizons": horizons,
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


def _p_up_for(call: dict, sessions: int) -> int | None:
    hz = (call.get("horizons") or {}).get(str(sessions))
    if hz and hz.get("p_up") is not None:
        return int(hz["p_up"])
    if sessions == HORIZON and call.get("p_up") is not None:
        return int(call["p_up"])
    return None


def _hype_later(ticker: str, as_of: str, days_later: int) -> dict | None:
    """Mentions from the ApeWisdom snapshot ``days_later`` calendar days after the call, if saved."""
    try:
        from catalyst_desk.dataflows.sources import hype as hype_src
    except ImportError:
        return None
    day = (pd.Timestamp(as_of) + pd.Timedelta(days=days_later)).strftime("%Y-%m-%d")
    for snap in hype_src.load_snapshots(40):
        if snap.get("as_of") == day:
            entry = (snap.get("rows") or {}).get(ticker.upper())
            if entry is not None:
                return {"as_of": day, "mentions": entry.get("mentions")}
    return None


@dataclass
class Review:
    scored: list[dict] = field(default_factory=list)
    pending: int = 0
    missing: int = 0
    # Extra scored rows for the short and long horizons (same call may appear in more than one).
    by_horizon: dict[int, list[dict]] = field(default_factory=lambda: {h: [] for h in HORIZONS})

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
                if value is None or value == "":
                    continue
                groups[str(value)].append(c)
        return sorted(((g, len(cs), round(100 * statistics.mean(c["hit"] for c in cs))) for g, cs in groups.items()),
                      key=lambda x: -x[1])

    def calibration(self, sessions: int = HORIZON) -> list[tuple[str, int, int, int]]:
        """(band, calls, average stated chance %, share that rose %) for each band."""
        rows = self.by_horizon.get(sessions) or (self.scored if sessions == HORIZON else [])
        out = []
        for lo, hi, label in _BANDS:
            cs = [c for c in rows if lo <= c["p_up"] < hi]
            if cs:
                out.append((label, len(cs), round(statistics.mean(c["p_up"] for c in cs)),
                            round(100 * statistics.mean(c["rose"] for c in cs))))
        return out

    def hype_continuation(self) -> list[tuple[str, int, int]]:
        """(window, calls with a later snapshot, share still elevated %) for 2d and 10d."""
        out = []
        for key, label in (("hype_up_2d", "2 days later"), ("hype_up_10d", "10 days later")):
            cs = [c for c in self.scored if c.get(key) is not None]
            if cs:
                out.append((label, len(cs), round(100 * statistics.mean(c[key] for c in cs))))
        return out

    def summary(self) -> str:
        if not self.scored:
            return (f"No call is {HORIZON} sessions old yet ({self.pending} waiting)." if self.pending
                    else "No calls saved yet.")
        return (f"{len(self.scored)} calls checked at 2 weeks: {self.hit_rate}% went the way they leaned; "
                f"Brier score {self.brier} (0.25 is a coin flip, lower is better). {self.pending} still waiting.")

    def decision_record(self) -> str:
        """Plain scorecard for summary.md. Does not recompute a chance, a bias, or an action."""
        if not self.scored:
            return self.summary()
        groups: dict[str, list] = defaultdict(list)
        for call in self.scored:
            label = call.get("action") or call.get("setup") or ""
            if label:
                groups[label].append(call)
        lines = [self.summary()]
        ranked = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
        for label, calls in ranked:
            n = len(calls)
            hit = round(100 * statistics.mean(c["hit"] for c in calls))
            noun = "call" if n == 1 else "calls"
            lines.append(f"- {label}: {n} {noun}, {hit}% went their way")
        return "\n".join(lines)

    def html(self) -> str:
        if not self.scored:
            return f'<p class="muted">{escape(self.summary())}</p>'

        def table(head: tuple[str, ...], rows) -> str:
            return ('<table class="board"><tr>' + "".join(f"<td><b>{escape(h)}</b></td>" for h in head) + "</tr>"
                    + "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>" for row in rows)
                    + "</table>")

        parts = [f"<p>{escape(self.summary())}</p>",
                 "<h2>By decision</h2>" + table(("Decision", "Calls", "Went its way %"), self.by("setup"))]
        if any(c.get("hype_verdict") for c in self.scored):
            parts.append("<h2>By hype verdict</h2>"
                         + table(("Hype", "Calls", "Went its way %"), self.by("hype_verdict")))
        if any(c.get("phase") for c in self.scored):
            parts.append("<h2>By hype phase</h2>" + table(("Phase", "Calls", "Went its way %"), self.by("phase")))
        parts += [
            "<h2>By catalyst type</h2>" + table(("Type", "Calls", "Went its way %"), self.by("catalyst_type")),
            "<h2>By what flagged it</h2>" + table(("Source", "Calls", "Went its way %"), self.by("sources")),
            "<h2>Were the 2-week chances right?</h2>"
            + table(("Stated chance higher", "Calls", "Average stated", "Actually rose %"), self.calibration(10)),
        ]
        for sessions, label in ((2, "2-day"), (42, "2-month")):
            cal = self.calibration(sessions)
            if cal:
                parts.append(f"<h2>Were the {label} chances right?</h2>"
                             + table(("Stated chance higher", "Calls", "Average stated", "Actually rose %"), cal))
        cont = self.hype_continuation()
        if cont:
            parts.append("<h2>Did the talk continue?</h2>"
                         + table(("Later", "Calls with a snapshot", "Still above baseline %"), cont))
        return "".join(parts)


def _score_lookback_call(call: dict, frame: pd.DataFrame | None) -> dict:
    """Score one prior call for the lookback: prefer 2 sessions, else 10, else too soon."""
    base = {
        "ticker": call["ticker"], "as_of": call["as_of"], "setup": call.get("setup") or "",
        "p_up": call.get("p_up"), "sessions": None, "move_pct": None, "rose": None,
        "hit": None, "verdict": "missing",
    }
    if frame is None or frame.empty:
        return base
    dates = pd.to_datetime(frame["Date"]).dt.tz_localize(None).dt.normalize()
    start = int((dates <= pd.Timestamp(call["as_of"])).sum()) - 1
    if start < 0:
        return base
    for sessions in LOOKBACK_SESSIONS:
        p_up = _p_up_for(call, sessions)
        if p_up is None:
            continue
        if start + sessions >= len(frame):
            continue
        then = float(frame["Close"].iloc[start])
        later = float(frame["Close"].iloc[start + sessions])
        rose = later > then
        hit = rose == (p_up >= 50)
        return {
            **base, "p_up": p_up, "sessions": sessions,
            "move_pct": round(100 * (later / then - 1), 2), "rose": rose,
            "hit": hit, "verdict": "right" if hit else "wrong",
        }
    # Prefer showing the nearest horizon we tried to score.
    for sessions in LOOKBACK_SESSIONS:
        p_up = _p_up_for(call, sessions)
        if p_up is not None:
            return {**base, "p_up": p_up, "sessions": sessions, "verdict": "too_soon"}
    return {**base, "verdict": "too_soon"}


@dataclass
class Lookback:
    """Recent prior Catalyst calls for the tickers in the current run."""

    rows: list[dict] = field(default_factory=list)

    def summary(self) -> str:
        if not self.rows:
            return ("No prior-day Catalyst calls for these tickers yet. "
                    "Same-day runs are not graded here — check back after the next session.")
        right = sum(1 for r in self.rows if r["verdict"] == "right")
        wrong = sum(1 for r in self.rows if r["verdict"] == "wrong")
        soon = sum(1 for r in self.rows if r["verdict"] == "too_soon")
        bits = []
        if right or wrong:
            bits.append(f"{right} right, {wrong} wrong")
        if soon:
            bits.append(f"{soon} still too soon")
        checked = right + wrong
        head = f"{len(self.rows)} prior call{'s' if len(self.rows) != 1 else ''}"
        return f"{head}: " + (", ".join(bits) if bits else f"{checked} checked") + "."

    def html(self) -> str:
        if not self.rows:
            return f'<p class="muted">{escape(self.summary())}</p>'
        head = ("Ticker", "Prior date", "Decision", "Chance up", "Horizon", "Move", "Result")
        body = []
        for r in self.rows:
            sessions = r.get("sessions")
            horizon = {10: "2 weeks", 42: "2 months", 126: "6 months"}.get(sessions, "—") if sessions else "—"
            move = f"{r['move_pct']:+.2f}%" if r.get("move_pct") is not None else "—"
            chance = f"{r['p_up']}%" if r.get("p_up") is not None else "—"
            label = _VERDICT_LABEL.get(r["verdict"], r["verdict"])
            cls = {"right": "up", "wrong": "down", "too_soon": "none", "missing": "none"}.get(
                r["verdict"], "none")
            body.append(
                f"<tr><td><b>{escape(r['ticker'])}</b></td>"
                f"<td>{escape(r['as_of'])}</td>"
                f"<td>{escape(r.get('setup') or '—')}</td>"
                f"<td>{escape(chance)}</td>"
                f"<td>{escape(horizon)}</td>"
                f"<td>{escape(move)}</td>"
                f'<td><span class="pill {cls}">{escape(label)}</span></td></tr>'
            )
        return (
            f"<p>{escape(self.summary())}</p>"
            f'<table class="board"><tr>'
            + "".join(f"<td><b>{escape(h)}</b></td>" for h in head)
            + "</tr>" + "".join(body) + "</table>"
        )


def lookback(results_dir: str, tickers: list[str], today: str,
             prices: Callable[[str, str], pd.DataFrame | None], *,
             as_of: str | None = None, prior_days: int = LOOKBACK_PRIOR_DAYS) -> Lookback:
    """Score the last ``prior_days`` prior as-of dates per ticker (before ``as_of``).

    Skips calls on or after ``as_of`` so a just-recorded run is not graded against itself.
    Prefers the 2-session horizon when bars exist, else 10 sessions, else marks too soon.
    """
    want = {t.upper() for t in tickers if t}
    if not want:
        return Lookback()
    cutoff = as_of or today
    by_ticker: dict[str, list[dict]] = defaultdict(list)
    for call in load(results_dir):
        ticker = (call.get("ticker") or "").upper()
        day = call.get("as_of") or ""
        if ticker not in want or not day or day >= cutoff:
            continue
        by_ticker[ticker].append(call)
    frames: dict[str, pd.DataFrame | None] = {}
    rows: list[dict] = []
    for ticker in sorted(by_ticker):
        # load() already keeps one call per ticker+day; take the newest prior_days.
        ordered = sorted(by_ticker[ticker], key=lambda c: c["as_of"], reverse=True)[:prior_days]
        if ticker not in frames:
            frames[ticker] = prices(ticker, today)
        for call in ordered:
            rows.append(_score_lookback_call(call, frames[ticker]))
    rows.sort(key=lambda r: (r["as_of"], r["ticker"]), reverse=True)
    return Lookback(rows=rows)


def review(results_dir: str, today: str, prices: Callable[[str, str], pd.DataFrame | None]) -> Review:
    """Score every saved call that is old enough for at least the two-week horizon."""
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
        # Score every horizon that has enough bars; the primary scored list is the 10-session one.
        scored_any = False
        primary = None
        for sessions in HORIZONS:
            p_up = _p_up_for(call, sessions)
            if p_up is None:
                continue
            if start + sessions >= len(frame):
                if sessions == HORIZON:
                    out.pending += 1
                continue
            then = float(frame["Close"].iloc[start])
            later = float(frame["Close"].iloc[start + sessions])
            rose = later > then
            row = {**call, "sessions": sessions, "p_up": p_up,
                   "move_pct": round(100 * (later / then - 1), 2), "rose": rose,
                   "hit": rose == (p_up >= 50)}
            out.by_horizon[sessions].append(row)
            scored_any = True
            if sessions == HORIZON:
                primary = row
        if primary is not None:
            # Hype continuation: mentions still above the call-time baseline 2 and 10 calendar days later.
            baseline = call.get("mentions_baseline") or 0
            for days, key in ((2, "hype_up_2d"), (10, "hype_up_10d")):
                later = _hype_later(call["ticker"], call["as_of"], days)
                if later and baseline:
                    primary[key] = later["mentions"] >= baseline
                elif later:
                    primary[key] = later["mentions"] > (call.get("mentions") or 0) * 0.5
            out.scored.append(primary)
        elif not scored_any and start + HORIZON >= len(frame):
            pass  # already counted as pending when the 10-session check ran
    return out
