"""Catalyst Desk reports: one ranked summary for the batch and a full file per ticker."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from catalyst_desk.dataflows.symbols import safe_ticker_component

from .outlook import lean, story
from .runner import CatalystResult

LEGEND = ("Decision: Bias · Action (n/3) — Bias from ~2w/~2m horizons; "
          "Action from Chance / Evidence / Sources: 3/3 Setup, 2/3 Wait, 0–1/3 No edge; "
          "Crowded on Pump risk; Mixed horizons → Wait; Flat → No edge. "
          "Usable ~2w: act-on chance (raw pulled toward 50% when gates/evidence/tape/pump are weak). "
          "Raw is directional math only. Conviction 0–100 = trust in pressing the usable lean. "
          "Target: typical price after past weeks like this one (from today's close). Hype: Building / Peaking / "
          "Thin / Pump / Quiet. Talk vs usual: loudest platform vs this stock's own baseline. "
          "Hot platforms: how many platforms are elevated (≥2× their normal).")
COLUMNS = ("#", "Ticker", "Price", "Decision", "Usable ~2w", "Raw ~2w", "Target", "Hype", "Talk vs usual",
           "Hot platforms")


def _pct(v) -> str:
    return "—" if v is None else f"{v:+.1f}%"


def summary_rows(results: list[CatalystResult]) -> list[dict]:
    """One row per ticker, strongest signal first (then the bigger edge, then the better-verified story)."""
    def order(r):
        c = r.outlook
        return (c.decision.strength, c.verified) if c and c.decision else (-1, 0)

    rows = []
    for rank, r in enumerate(sorted(results, key=order, reverse=True), 1):
        d, call, k = r.dossier, r.call, r.derived
        card = r.outlook
        rows.append({
            "card": card,
            "tier": card.tier if card else -1,
            "signal": card.signal if card else ("Run failed" if r.error else "—"),
            "rating": card.rating if card else "—",
            "verified": f"{story(card.level)} ({card.verified})" if card else "—",
            "edge": f"{lean(card.edge)} ({card.edge})" if card else "—",
            "headline": (call.get("headline") or call.get("primary_catalyst", "")) if call else (r.error or ""),
            "odds": f"{k['p_down_pct']}% down / {k['p_up_pct']}% up" if k else "—",
            "by": card.by if card else "—",
            "rank": rank,
            "ticker": r.ticker,
            "skew": k.get("skew") or ("FAILED" if r.error else "REVIEW"),
            "expected_move": _pct(k.get("expected_move_pct")) if k else "—",
            "p_up_down": f"{k['p_up_pct']}/{k['p_down_pct']}" if k else "—",
            "horizon": f"{call['horizon_days']}d" if call else "—",
            "catalyst": (f"{call['primary_catalyst']} ({call['catalyst_date']})" if call else
                         (r.error or "see report")),
            "attention": d.attention if d else "—",
            "consumer": d.consumer_score if d else "—",
            "events": d.event_score if d else "—",
            "flags": ", ".join(s.code for s in d.signals) if d else "",
            "blip": call.get("blip", "") if call else "",
        })
    return rows


def row_cells(r: dict) -> list[str]:
    c = r["card"]
    if not c or not c.decision:
        return [str(r["rank"]), r["ticker"], "—", r["signal"], "—", "—", "—", "—", "—", "—"]
    dec = c.decision
    return [str(r["rank"]), r["ticker"], c.cells.get("price", "—"),
            getattr(dec, "display_setup", None) or dec.setup,
            getattr(dec, "usable_text", lambda: dec.chance_text())(),
            dec.chance_text(),
            dec.target_text(), dec.hype_short,
            f"{dec.velocity}×" if dec.velocity is not None else "—",
            str(dec.breadth)]


def _ticker_markdown(r: CatalystResult) -> str:
    d, s = r.dossier, r.state
    parts = [f"# {r.ticker} — Catalyst Desk, {d.as_of if d else ''}"]
    if r.error:
        parts.append(f"**Run failed:** {r.error}")
    if d:
        parts.append(f"{d.name} · {d.sector}")
    card = r.outlook
    if card:
        parts.append("## Catalyst brief\n" + card.markdown())
    if s.get("call_text"):
        parts.append("## The call\n" + s["call_text"])
    if r.derived:
        k = r.derived
        lines = [f"- Skew: **{k['skew']}**; expected move {_pct(k['expected_move_pct'])}, expected size "
                 f"±{k['expected_size_pct']}%; P(up) {k['p_up_pct']}%, P(down) {k['p_down_pct']}%"]
        if card:
            lines.append(f"- {card.rating}: verified {card.verified}/100 ({card.level}), edge {card.edge}/100; "
                         f"rank score 0.4 × verified + 0.6 × edge = {card.score}")
        if k.get("options_implied_move_pct"):
            lines.append(f"- Options price ±{k['options_implied_move_pct']}% to the nearest expiry; the scenarios "
                         f"expect {k['size_vs_options']}x that")
        if k.get("probabilities_normalized"):
            lines.append("- The judge's probabilities did not sum to 100 and were scaled.")
        parts.append("## Computed from the call (code, not model)\n" + "\n".join(lines))
    if d:
        parts.append("## Signals computed in code\n" + d.render_signals())
        gaps = d.gaps()
        if gaps:
            parts.append("## Data gaps\n" + "\n".join(f"- {g}" for g in gaps))
    for title, key in (("Trend Spotter: consumer attention", "trend_report"), ("Social Pulse", "social_report"), ("Event Scanner", "event_report"),
                       ("Flow Reader", "flow_report"), ("Radar: what is not being discussed", "radar_report")):
        if s.get(key):
            parts.append(f"## {title}\n{s[key]}")
    if (s.get("debate") or {}).get("history"):
        parts.append("## Bull / Bear debate\n" + s["debate"]["history"])
    if d:
        parts.append("## Raw data\n" + "\n\n".join([s.get("consumer_data", ""), s.get("social_data", ""),
                                                    s.get("event_data", ""),
                                                    s.get("flow_data", "")]))
    return "\n\n".join(parts) + "\n"


_DENVER = ZoneInfo("America/Denver")
_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
_MONTH_NUMBER = {name: number for number, name in enumerate(_MONTHS, 1)}
# A ticker token, but not a dots-only segment such as "." or "..".
_TICKER_TOKEN = r"(?!\.+(?:\s|$))[A-Za-z0-9._^=+-]{1,32}"
_HUMAN_RUN_RE = re.compile(
    rf"^({'|'.join(_MONTHS)}) (\d{{1,2}}), (\d{{4}})"
    rf"(?: ((?:{_TICKER_TOKEN})(?: {_TICKER_TOKEN})*(?: and \d+ more)?))?"
    rf" (\d{{1,2}})\.(\d{{2}})(?:\.(\d{{2}}))? (AM|PM)(?: (\d+))?$"
)
_LEGACY_RUN_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{6})$")
_SHOWN_TICKERS = 6


def _denver(when: datetime) -> datetime:
    if when.tzinfo is None:
        return when.replace(tzinfo=_DENVER)
    return when.astimezone(_DENVER)


def _clock_24(hour: int, minute: int, second: int, ampm: str) -> str | None:
    if not 1 <= hour <= 12 or not 0 <= minute <= 59 or not 0 <= second <= 59:
        return None
    if ampm not in {"AM", "PM"}:
        return None
    hour24 = hour % 12 + (12 if ampm == "PM" else 0)
    return f"{hour24:02d}{minute:02d}{second:02d}"


def run_folder_name(as_of: str, when: datetime, tickers: list[str], *, seconds: bool = False) -> str:
    """``November 21, 2026 NVDA 7.23 PM`` — the date, the stocks, then the Denver clock.

    Tickers stay in the order given (strongest signal first). A name that cannot
    sit in a path is left out. At most six symbols, then ``and N more``.
    """
    day = datetime.strptime(as_of, "%Y-%m-%d")
    when = _denver(when)
    ampm = "AM" if when.hour < 12 else "PM"
    hour12 = when.hour % 12 or 12
    clock = f"{hour12}.{when.minute:02d}"
    if seconds:
        clock = f"{clock}.{when.second:02d}"
    clock = f"{clock} {ampm}"
    safe: list[str] = []
    for raw in tickers:
        if not isinstance(raw, str) or not raw or raw == "?":
            continue
        try:
            safe.append(safe_ticker_component(raw))
        except ValueError:
            continue
    shown = safe[:_SHOWN_TICKERS]
    extra = len(safe) - len(shown)
    stock = " ".join(shown)
    if extra:
        stock = f"{stock} and {extra} more".strip()
    date = f"{_MONTHS[day.month - 1]} {day.day}, {day.year}"
    if stock:
        return f"{date} {stock} {clock}"
    return f"{date} {clock}"


def parse_run_stamp(name: str) -> tuple[str, str] | None:
    """Return ``(YYYY-MM-DD, HHMMSS)`` for a legacy or readable run folder, else None.

    The name has to be one path segment: no slashes, and no dots-only ticker token.
    """
    if not isinstance(name, str) or "/" in name or "\\" in name:
        return None
    legacy = _LEGACY_RUN_RE.fullmatch(name)
    if legacy:
        as_of, clock = legacy.group(1), legacy.group(2)
        try:
            datetime.strptime(f"{as_of}{clock}", "%Y-%m-%d%H%M%S")
        except ValueError:
            return None
        return as_of, clock
    human = _HUMAN_RUN_RE.fullmatch(name)
    if not human:
        return None
    month, day, year, _tickers, hour, minute, second, ampm, _suffix = human.groups()
    try:
        when = datetime(int(year), _MONTH_NUMBER[month], int(day))
    except (KeyError, ValueError):
        return None
    clock = _clock_24(int(hour), int(minute), int(second or 0), ampm)
    if clock is None:
        return None
    return when.strftime("%Y-%m-%d"), clock


def iter_run_dirs(root: Path) -> list[Path]:
    """Run folders under ``root``, newest first. Names that are not runs are skipped."""
    if not root.is_dir():
        return []
    found = [path for path in root.iterdir() if path.is_dir() and parse_run_stamp(path.name)]
    found.sort(key=lambda path: (parse_run_stamp(path.name), path.name), reverse=True)
    return found


def allocate_run_folder(results_dir: str, as_of: str, when: datetime, tickers: list[str]) -> Path:
    """Pick a new folder. A same-minute name gains seconds, then a numeric suffix."""
    root = Path(results_dir) / "catalyst"
    root.mkdir(parents=True, exist_ok=True)
    when = _denver(when)
    name = run_folder_name(as_of, when, tickers)
    if (root / name).exists():
        name = run_folder_name(as_of, when, tickers, seconds=True)
    folder = root / name
    suffix = 2
    while folder.exists():
        folder = root / f"{name} {suffix}"
        suffix += 1
        if suffix > 100:
            raise FileExistsError(name)
    return folder


def write_reports(results: list[CatalystResult], as_of: str, results_dir: str, discovered: dict | None = None,
                  screened: list[tuple[str, str, str]] | None = None,
                  watchlist: set[str] | None = None, *,
                  saved_at: datetime | None = None) -> Path:
    """summary.md, report.html (the page to read), one Markdown file per ticker and run.json, in a new folder."""
    when = saved_at or datetime.now(_DENVER)
    rows = summary_rows(results)
    folder = allocate_run_folder(
        results_dir, as_of, when, [r["ticker"] for r in rows if r.get("ticker")],
    )
    folder.mkdir(parents=True, exist_ok=True)
    table = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    table += ["| " + " | ".join(row_cells(r)) + " |" for r in rows]
    cards = [r["card"].markdown() for r in rows if r["card"]]
    words = [f"- **{r['ticker']}**: {r['card'].plain}" for r in rows if r["card"]]
    found = [f"- {t}: {why}" for t, why in (discovered or {}).items()]
    summary = [f"# Catalyst Desk — {as_of}", f"Strongest signal first. {LEGEND} Research signal, not advice.",
               "\n".join(table), "## In plain words\n" + "\n".join(words), "## Catalyst briefs\n" + "\n\n---\n\n".join(cards)]
    if found:
        summary.append("## Discovered\n" + "\n".join(found))
    (folder / "summary.md").write_text("\n\n".join(summary) + "\n", encoding="utf-8")
    from catalyst_desk.dataflows.date_window import get_current_date
    from catalyst_desk.dataflows.sources import flow

    from . import track
    from .html_report import render

    track.record(results, as_of, results_dir)
    today = get_current_date()
    tickers = [r.ticker for r in results if r.ticker]
    lookback_html = track.lookback(
        results_dir, tickers, today, flow.prices, as_of=as_of).html()
    record = track.review(results_dir, today, flow.prices).html()
    (folder / "report.html").write_text(
        render(results, as_of, screened, record, lookback=lookback_html), encoding="utf-8")
    from .desk_home import find_prior_desk, write_desk_json

    write_desk_json(
        folder, results, as_of,
        watchlist=watchlist,
        prior_desk=find_prior_desk(results_dir, folder),
    )
    for r in results:
        (folder / f"{safe_ticker_component(r.ticker)}.md").write_text(_ticker_markdown(r), encoding="utf-8")
    payload = [{"ticker": r.ticker, "error": r.error, "seconds": r.seconds, "call": r.call, "derived": r.derived,
                "setup": (r.outlook.decision.setup if r.outlook and r.outlook.decision else None),
                "p_up": (r.outlook.decision.p_up if r.outlook and r.outlook.decision else None),
                "hype_short": (getattr(r.outlook.decision, "hype_short", None)
                               if r.outlook and r.outlook.decision else None),
                "street": ((r.outlook.decision.street or {}).get("pill")
                           if r.outlook and r.outlook.decision else None),
                "statements": bool(getattr(r.outlook.decision, "statements", None))
                if r.outlook and r.outlook.decision else False,
                "chance_recipe": (getattr(r.outlook.decision, "chance_recipe", None)
                                  if r.outlook and r.outlook.decision else None),
                "rating": r.outlook.rating if r.outlook else None,
                "verified": r.outlook.verified if r.outlook else None,
                "edge": r.outlook.edge if r.outlook else None,
                "rank_score": r.outlook.score if r.outlook else None,
                "attention": r.dossier.attention if r.dossier else None,
                "consumer_score": r.dossier.consumer_score if r.dossier else None,
                "event_score": r.dossier.event_score if r.dossier else None,
                "coverage": r.dossier.coverage if r.dossier else None,
                "signals": [vars(s) for s in r.dossier.signals] if r.dossier else [],
                "metrics": {k: v.metrics for k, v in
                            {**r.dossier.social, **r.dossier.consumer, **r.dossier.blocks}.items()}
                if r.dossier else {}} for r in results]
    (folder / "run.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return folder
