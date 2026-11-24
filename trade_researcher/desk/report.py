"""Trade Researcher reports: one ranked summary for the batch and a full file per ticker."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from trade_researcher.dataflows.symbols import safe_ticker_component

from .decision import ACTION_SETUP, _horizon_lean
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


def _escape_md(text: str) -> str:
    """Escape HTML-sensitive characters in Markdown report lines (vendor/model notes)."""
    from html import escape

    return escape(str(text or ""), quote=False)


def _pct(v) -> str:
    return "—" if v is None else f"{v:+.1f}%"


def _signal_key(r: CatalystResult):
    """Strongest decision first, then the better-verified story. Failed runs sort last."""
    c = r.outlook
    return (c.decision.strength, c.verified) if c and c.decision else (-1, 0)


def summary_rows(results: list[CatalystResult]) -> list[dict]:
    """One row per ticker, strongest signal first (then the bigger edge, then the better-verified story)."""
    rows = []
    for rank, r in enumerate(sorted(results, key=_signal_key, reverse=True), 1):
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


def judgment_sentence(card) -> str:
    """One line: bias · action, the usable chance, failed gates, and the two-week target."""
    dec = getattr(card, "decision", None) if card is not None else None
    if dec is None:
        return ""
    sentence = f"{dec.display_setup}. {dec.usable_text()}. Target {dec.target_text()}."
    if dec.action != ACTION_SETUP:
        failed = [g for g in dec.gates if not g.passed]
        if failed:
            sentence += " Failed: " + ", ".join(f"{g.name} {g.detail}" for g in failed) + "."
    return sentence


def disagreement_line(dec, call, derived) -> str | None:
    """One sentence when the judge's near-term lean and the usable chance point opposite ways.

    The percent is the structured near-term figure. The judge's essay is not copied.
    """
    if dec is None:
        return None
    near = (call or {}).get("near_term") or {}
    direction = (near.get("direction") or "").lower()
    if direction not in ("up", "down"):
        return None
    code = _horizon_lean(dec.act_up)
    if code not in ("up", "down") or code == direction:
        return None
    prob = (derived or {}).get("near_probability_pct")
    if prob is None:
        prob = near.get("probability_pct")
    shown = f"{prob}%" if prob is not None else direction
    return (f"The judge's near-term read is {direction} ({shown}). "
            f"The number that counts is {dec.usable_text()}.")


def _call_line(row: dict) -> str:
    sentence = judgment_sentence(row.get("card"))
    if not sentence:
        sentence = row.get("headline") or row.get("signal") or "—"
    return f"- **{row['ticker']}**: {sentence}"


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


def _brief_appendix(card) -> list[str]:
    """Brief sections that are not already the lead: board, timeline, scenarios, watch."""
    blocks = []
    for heading, lines in card.sections():
        if heading == "DECISION" or heading.startswith("EVIDENCE") or heading == "WRONG IF":
            continue
        blocks.append(f"### {heading}\n" + "\n".join(f"- {x}" for x in lines))
    return blocks


def _scenario_appendix(r: CatalystResult) -> str:
    k = r.derived
    lines = [f"- Skew: **{k['skew']}**; expected move {_pct(k['expected_move_pct'])}, expected size "
             f"±{k['expected_size_pct']}%; P(up) {k['p_up_pct']}%, P(down) {k['p_down_pct']}%"]
    if k.get("options_implied_move_pct"):
        lines.append(f"- Options price ±{k['options_implied_move_pct']}% to the nearest expiry; the scenarios "
                     f"expect {k['size_vs_options']}x that")
    if k.get("probabilities_normalized"):
        lines.append("- The judge's probabilities did not sum to 100 and were scaled.")
    return "### Computed from the scenarios\n" + "\n".join(lines)


def _appendix(r: CatalystResult, card) -> list[str]:
    d, s = r.dossier, r.state
    blocks = _brief_appendix(card) if card else []
    if r.derived:
        blocks.append(_scenario_appendix(r))
    if d:
        blocks.append("### Signals computed in code\n" + d.render_signals())
        gaps = d.gaps()
        if gaps:
            blocks.append("### Data gaps\n" + "\n".join(f"- {_escape_md(g)}" for g in gaps))
    titles = (("Trend Spotter: consumer attention", "trend_report"),
              ("Social Pulse", "social_report"), ("Event Scanner", "event_report"),
              ("Flow Reader", "flow_report"), ("Radar: what is not being discussed", "radar_report"))
    for title, key in titles:
        if s.get(key):
            blocks.append(f"### {title}\n{s[key]}")
    if (s.get("debate") or {}).get("history"):
        blocks.append("### Bull / Bear debate\n" + s["debate"]["history"])
    if s.get("call_text"):
        blocks.append("### The call\n" + s["call_text"])
    if d:
        raw = "\n\n".join(s.get(key, "") for key in
                          ("consumer_data", "social_data", "event_data", "flow_data"))
        if raw.strip():
            blocks.append("### Raw data\n" + raw)
    return blocks


def _ticker_markdown(r: CatalystResult) -> str:
    d = r.dossier
    parts = [f"# {r.ticker} — Trade Researcher, {d.as_of if d else ''}"]
    if r.error:
        parts.append(f"**Run failed:** {r.error}")
    if d:
        parts.append(f"{d.name} · {d.sector}")
    card = r.outlook
    dec = card.decision if card else None
    if dec:
        block = ["## Decision", judgment_sentence(card)]
        note = disagreement_line(dec, r.call, r.derived)
        if note:
            block.append(note)
        if dec.chance_recipe:
            block.append(dec.chance_recipe)
        if dec.usable_recipe:
            block.append(dec.usable_recipe)
        parts.append("\n\n".join(block))
        checks = [f"## Is the catalyst real?\n{card.level} ({card.verified}/100)."]
        for item in card.verification:
            mark = "✔" if item.hit else "✘"
            checks.append(f"- {mark} {item.label} +{item.points}/{item.out_of}: {item.detail}")
        parts.append("\n".join(checks))
        wrong = " ".join((card.wrong_if or "").split()) or "—"
        parts.append("## Would prove it wrong\n\n- " + wrong)
    appendix = _appendix(r, card)
    if appendix:
        parts.append("## Appendix\n\n" + "\n\n".join(appendix))
    if d is not None:
        from .provenance import sources_markdown

        sources = sources_markdown(d)
        if sources:
            parts.append(sources)
    return "\n\n".join(parts) + "\n"


def _summary_markdown(as_of: str, rows: list[dict], discovered: dict | None, review) -> str:
    """Ranked table, one decision line per ticker, and how often each label was right."""
    table = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    table += ["| " + " | ".join(row_cells(r)) + " |" for r in rows]
    past = review.decision_record() if review is not None else "No calls saved yet."
    parts = [f"# Trade Researcher — {as_of}",
             f"Strongest signal first. {LEGEND} Research signal, not advice.",
             "\n".join(table),
             "## The call\n" + "\n".join(_call_line(r) for r in rows),
             "## Past calls\n" + past]
    found = [f"- {t}: {why}" for t, why in (discovered or {}).items()]
    if found:
        parts.append("## Discovered\n" + "\n".join(found))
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


def run_folder_name(as_of: str, when: datetime, tickers: list[str]) -> str:
    """``November 21, 2026 NVDA 7.23.36 PM`` — the date, the stocks, then the Denver clock.

    Seconds stay in the name so two runs in the same minute sort by save time.
    Tickers stay in the order given (strongest signal first). A name that cannot
    sit in a path is left out. At most six symbols, then ``and N more``.
    """
    day = datetime.strptime(as_of, "%Y-%m-%d")
    when = _denver(when)
    ampm = "AM" if when.hour < 12 else "PM"
    hour12 = when.hour % 12 or 12
    clock = f"{hour12}.{when.minute:02d}.{when.second:02d} {ampm}"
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


def iter_saved_runs(results_dir: str | Path) -> list[Path]:
    """Run folders directly under the reports directory, then any still under ``catalyst/``.

    ``catalyst`` is the previous parent. It is not itself a run. Newest first.
    """
    base = Path(results_dir)
    legacy = {path.name: path for path in iter_run_dirs(base / "catalyst")}
    direct = {path.name: path for path in iter_run_dirs(base)}
    found = list({**legacy, **direct}.values())
    found.sort(key=lambda path: (parse_run_stamp(path.name), path.name), reverse=True)
    return found


def allocate_run_folder(results_dir: str, as_of: str, when: datetime, tickers: list[str]) -> Path:
    """Pick a new folder directly under the reports directory. The same second gains a numeric suffix."""
    root = Path(results_dir)
    root.mkdir(parents=True, exist_ok=True)
    when = _denver(when)
    name = run_folder_name(as_of, when, tickers)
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
                  saved_at: datetime | None = None,
                  config: dict | None = None,
                  debate_rounds: int = 1) -> Path:
    """summary.md, report.html, one HTML card and one Markdown file per ticker, and run.json."""
    when = saved_at or datetime.now(_DENVER)
    rows = summary_rows(results)
    folder = allocate_run_folder(
        results_dir, as_of, when, [r["ticker"] for r in rows if r.get("ticker")],
    )
    folder.mkdir(parents=True, exist_ok=True)
    from trade_researcher.dataflows.date_window import get_current_date
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.default_config import build_default_config

    from . import provenance, track
    from .html_report import render, render_ticker

    for r in results:
        if r.dossier is not None:
            provenance.attach(r.dossier)
    settings = provenance.run_settings(
        config or build_default_config(), as_of, results, debate_rounds=debate_rounds)

    track.record(results, as_of, results_dir)
    today = get_current_date()
    tickers = [r.ticker for r in results if r.ticker]
    lookback_html = track.lookback(
        results_dir, tickers, today, flow.prices, as_of=as_of).html()
    record = track.review(results_dir, today, flow.prices)
    (folder / "summary.md").write_text(
        _summary_markdown(as_of, rows, discovered, record), encoding="utf-8")
    (folder / "report.html").write_text(
        render(results, as_of, screened, record.html(), lookback=lookback_html,
               run_settings=settings), encoding="utf-8")
    from .desk_home import find_prior_desk, write_desk_json

    write_desk_json(
        folder, results, as_of,
        watchlist=watchlist,
        prior_desk=find_prior_desk(results_dir, folder),
    )
    ranked = sorted(results, key=_signal_key, reverse=True)
    stems = [safe_ticker_component(r.ticker) for r in ranked]
    for index, r in enumerate(ranked):
        prev_href = f"{stems[index - 1]}.html" if index else None
        next_href = f"{stems[index + 1]}.html" if index + 1 < len(stems) else None
        (folder / f"{stems[index]}.html").write_text(
            render_ticker(r, as_of, index + 1, prev_href=prev_href, next_href=next_href,
                          run_settings=settings),
            encoding="utf-8")
        (folder / f"{stems[index]}.md").write_text(_ticker_markdown(r), encoding="utf-8")
    tickers_payload = [{"ticker": r.ticker, "error": r.error, "seconds": r.seconds, "call": r.call,
                        "derived": r.derived,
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
                        if r.dossier else {},
                        "sources": provenance.sources_list(r.dossier) if r.dossier else []}
                       for r in results]
    payload = {"run_settings": settings, "tickers": tickers_payload}
    (folder / "run.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return folder
