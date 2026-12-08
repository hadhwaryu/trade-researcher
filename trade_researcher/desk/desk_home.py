"""Saved-run signal board for the localhost desk home.

Built at report write time into ``desk.json``. The dashboard reads that file
only — no Massive, LLM, or other vendor calls from the serve path.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

from trade_researcher.dataflows.sources import massive

from .report import iter_saved_runs, summary_rows
from .runner import CatalystResult


def _escape(text: object) -> str:
    return html.escape("" if text is None else str(text), quote=True)


def _price_today(dossier) -> tuple[str, str]:
    price, today = "—", "—"
    if not dossier:
        return price, today
    p = dossier.m("price")
    if p.get("close"):
        price = f"${p['close']:,.2f}"
    if p.get("ret_1d_pct") is not None:
        today = f"{p['ret_1d_pct']:+.1f}%"
    return price, today


def _pct_or_gap(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):+.1f}%"
    except (TypeError, ValueError):
        return "—"


def _rel_volume(dossier) -> str:
    if not dossier:
        return "—"
    v = dossier.m("price").get("volume_vs_prior")
    if v is None:
        return "—"
    try:
        return f"{float(v):.1f}x"
    except (TypeError, ValueError):
        return "—"


def _earnings_cue(dossier) -> str:
    if not dossier:
        return "—"
    day = (dossier.m("massive_calendar") or {}).get("next_earnings")
    if not day or not str(day)[0:1].isdigit():
        return "—"
    return str(day)[:10]


def _massive_trigger_badge(result: CatalystResult) -> str:
    verification = getattr(result, "verification", None)
    sources = list(getattr(verification, "sources", None) or [])
    for src in sources:
        if str(src).startswith("Massive"):
            return str(src)
    return "—"


def _session_range(dossier) -> str:
    if not dossier:
        return "—"
    p = dossier.m("price")
    high, low = p.get("high"), p.get("low")
    if high is None or low is None:
        return "—"
    try:
        return f"${float(low):,.2f} – ${float(high):,.2f}"
    except (TypeError, ValueError):
        return "—"


def _peer_strip(dossier) -> list[dict[str, Any]]:
    if not dossier:
        return []
    rows = (dossier.m("peers") or {}).get("peer_rows") or []
    out = []
    for row in rows[:6]:
        out.append({
            "ticker": row.get("ticker") or "",
            "ret_5d_pct": row.get("ret_5d_pct"),
            "ret_20d_pct": row.get("ret_20d_pct"),
        })
    return out


def _prior_story_cutoff(prior_desk: dict[str, Any] | None, ticker: str) -> str | None:
    """Latest story date for ``ticker`` in a prior desk.json; None if that ticker was absent."""
    if not prior_desk:
        return None
    for row in prior_desk.get("tickers") or []:
        if row.get("ticker") != ticker:
            continue
        dates = [str(s.get("date") or "")[:10] for s in (row.get("massive") or {}).get("stories") or []]
        dates = [d for d in dates if len(d) == 10]
        if dates:
            return max(dates)
        as_of = str(prior_desk.get("as_of") or "")[:10]
        return as_of if len(as_of) == 10 else None
    return None


def _news_since_last_run(dossier, prior_desk: dict[str, Any] | None, ticker: str) -> tuple[int, str]:
    if not prior_desk:
        return 0, "no prior run"
    cutoff = _prior_story_cutoff(prior_desk, ticker)
    stories = []
    if dossier:
        stories = (dossier.m("massive_news") or {}).get("stories") or []
    if cutoff is None:
        return 0, "no prior run"
    n = sum(1 for s in stories if str(s.get("date") or "")[:10] > cutoff)
    return n, f"{n} since last run"


def _massive_strip(dossier, prior_desk: dict[str, Any] | None, ticker: str,
                   massive_cues: dict[str, Any]) -> dict[str, Any]:
    deals = list((massive_cues or {}).get("deals") or [])
    count, label = _news_since_last_run(dossier, prior_desk, ticker)
    return {
        "session_range": _session_range(dossier),
        "peers": _peer_strip(dossier),
        "deals": deals,
        "news_since_last_run": count,
        "news_since_last_run_label": label,
    }


def _cue(kind: str, head: str, sub: str = "") -> dict[str, str]:
    return {"kind": kind, "head": head, "sub": sub}


def _massive_cues(dossier, dec) -> dict[str, Any]:
    """Compact Massive tone / shorts / peers, same judgments as the wire-and-tape rail."""
    from . import html_report

    rail = massive.rail_from_dossier(dossier) if dossier else {}
    if not rail.get("available"):
        return {"available": False, "gap": "—"}
    news_m = dossier.m("massive_news") if dossier else {}
    for k in ("positive", "negative", "neutral"):
        if news_m.get(k) is not None:
            rail[k] = news_m[k]
    lean = html_report._call_lean(
        getattr(dec, "setup", "") or "",
        getattr(dec, "p_up", None),
        getattr(dec, "bias", "") or "",
    )
    tone_k, tone_h, tone_s = html_report._judge_tone(rail, lean)
    short_k, short_h, short_s = html_report._judge_shorts(rail, lean)
    peer_k, peer_h, peer_s = html_report._judge_peers(rail, lean)
    stories = []
    for s in (rail.get("stories") or [])[:5]:
        stories.append({
            "title": s.get("title") or "",
            "publisher": s.get("publisher") or "",
            "date": s.get("date") or "",
            "kind": s.get("kind") or "",
            "url": s.get("url") or "",
            "tags": list(s.get("tags") or []),
        })
    deals = []
    for s in (rail.get("deals") or [])[:6]:
        if "Rating" in (s.get("tags") or []):
            continue
        deals.append({
            "title": s.get("title") or "",
            "publisher": s.get("publisher") or "",
            "date": s.get("date") or "",
            "tags": list(s.get("tags") or []),
            "url": s.get("url") or "",
        })
    return {
        "available": True,
        "tone": _cue(tone_k, str(tone_h), tone_s),
        "shorts": _cue(short_k, str(short_h), short_s),
        "peers": _cue(peer_k, str(peer_h), peer_s),
        "stories": stories,
        "deals": deals,
    }


def _sentiment_lean(sentiment: int) -> str:
    if sentiment >= 15:
        return "leans up"
    if sentiment <= -15:
        return "leans down"
    return "mixed"


def _board_readings(dec) -> list[dict[str, Any]]:
    out = []
    for r in getattr(dec, "board", None) or []:
        out.append({
            "source": r.source,
            "arrow": r.arrow,
            "detail": r.detail,
            "has_data": bool(r.has_data),
        })
    return out


def _gates(dec) -> list[dict[str, Any]]:
    out = []
    for g in getattr(dec, "gates", None) or []:
        out.append({
            "name": g.name,
            "mark": g.mark,
            "detail": g.detail,
            "passed": bool(getattr(g, "passed", g.mark == "✓")),
        })
    return out


def _scenario_paths(result: CatalystResult) -> list[dict[str, Any]]:
    """Named judge paths + probabilities already on the run (empty if none)."""
    scenarios = list((result.call or {}).get("scenarios") or [])
    if not scenarios:
        return []
    derived = result.derived or {}
    probs = derived.get("scenario_probabilities")
    if not probs or len(probs) != len(scenarios):
        probs = [s.get("probability_pct", 0) for s in scenarios]
    out = []
    for s, p in zip(scenarios, probs, strict=False):
        try:
            pct = int(round(float(p)))
        except (TypeError, ValueError):
            pct = 0
        out.append({
            "name": s.get("name") or "",
            "direction": s.get("direction") or "",
            "move_pct": s.get("move_pct"),
            "probability_pct": pct,
            "trigger": s.get("trigger") or "",
        })
    return out


def _invalidation_text(result: CatalystResult, card) -> str:
    wrong = (getattr(card, "wrong_if", None) or "").strip()
    if wrong:
        return wrong
    dec = getattr(card, "decision", None)
    if dec and getattr(dec, "changes_it", None):
        return str(dec.changes_it).strip()
    return str((result.call or {}).get("invalidation") or "").strip()


def _suggestions(*, invalidation: str, gates: list[dict[str, Any]], gaps: list[str],
                 strip: dict[str, Any]) -> list[dict[str, str]]:
    """Format-only prompts from fields already on the run — no new advice."""
    items: list[dict[str, str]] = []
    if invalidation:
        items.append({"kind": "kill", "text": invalidation})
    for g in gates:
        failed = g.get("passed") is False or g.get("mark") == "✗"
        soft = "soft" in str(g.get("detail") or "").lower()
        if failed or soft:
            bits = [g.get("name") or "", g.get("mark") or "", g.get("detail") or ""]
            items.append({"kind": "gate", "text": " ".join(str(b) for b in bits if b).strip()})
    if gaps:
        preview = "; ".join(str(g) for g in gaps[:5])
        items.append({"kind": "gaps", "text": f"{len(gaps)} gap(s): {preview}"})
    label = (strip or {}).get("news_since_last_run_label") or ""
    n = (strip or {}).get("news_since_last_run")
    if label or n:
        items.append({"kind": "news", "text": label or f"{n} since last run"})
    return items


def _overview(tickers: list[dict[str, Any]]) -> dict[str, Any]:
    go = sum(1 for t in tickers if t.get("verdict") == "Go")
    no = sum(1 for t in tickers if t.get("verdict") != "Go")
    with_cues = sum(1 for t in tickers if (t.get("massive") or {}).get("available"))
    gap = sum(1 for t in tickers if not (t.get("massive") or {}).get("available"))
    return {
        "go": go,
        "no": no,
        "massive": {"with_cues": with_cues, "gap": gap},
    }


def _ticker_payload(rank: int, result: CatalystResult, *, watchlist: set[str] | None = None,
                    prior_desk: dict[str, Any] | None = None) -> dict[str, Any] | None:
    card = result.outlook
    if not card or not card.decision:
        return None
    dec = card.decision
    price, today = _price_today(result.dossier)
    headline = (getattr(card, "headline", None) or "").strip()
    gaps = list(result.dossier.gaps()) if result.dossier else []
    usable = dec.usable_text() if hasattr(dec, "usable_text") else dec.chance_text()
    chance_usable = getattr(dec, "act_up", None)
    if chance_usable is None:
        chance_usable = getattr(dec, "p_up", None)
    chance_raw = getattr(dec, "p_up", None)
    p = result.dossier.m("price") if result.dossier else {}
    massive = _massive_cues(result.dossier, dec)
    strip = _massive_strip(result.dossier, prior_desk, result.ticker, massive)
    gates = _gates(dec)
    invalidation = _invalidation_text(result, card)
    scenarios = _scenario_paths(result)
    return {
        "rank": rank,
        "ticker": result.ticker,
        "price": price,
        "today": today,
        "decision": getattr(dec, "display_setup", None) or dec.setup,
        "usable": usable,
        "chance_usable": chance_usable,
        "chance_raw": chance_raw,
        "why": headline,
        "verdict": "Go" if getattr(dec, "action", "") == "Setup" else "No",
        "action": getattr(dec, "action", "") or "",
        "bias": getattr(dec, "bias", "") or "",
        "target": dec.target_text() if hasattr(dec, "target_text") else "—",
        "gates": gates,
        "sentiment": int(dec.sentiment),
        "sentiment_lean": _sentiment_lean(int(dec.sentiment)),
        "board": _board_readings(dec),
        "gaps": gaps,
        "gap_count": len(gaps),
        "has_gaps": bool(gaps),
        "massive": massive,
        "rel_volume": _rel_volume(result.dossier),
        "ret_5d": _pct_or_gap(p.get("ret_5d_pct")),
        "ret_20d": _pct_or_gap(p.get("ret_20d_pct")),
        "earnings": _earnings_cue(result.dossier),
        "trigger": _massive_trigger_badge(result),
        "watchlist": bool(watchlist and result.ticker in watchlist),
        "massive_strip": strip,
        "scenarios": scenarios,
        "invalidation": invalidation,
        "suggestions": _suggestions(
            invalidation=invalidation, gates=gates, gaps=gaps, strip=strip,
        ),
    }


def board_rows(results: list[CatalystResult], *, watchlist: set[str] | None = None,
               prior_desk: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """One board row per analysed ticker, strongest-first (same order as the report landing)."""
    rows = summary_rows(results)
    by_ticker = {r.ticker: r for r in results}
    out = []
    for row in rows:
        r = by_ticker.get(row["ticker"])
        if not r:
            continue
        payload = _ticker_payload(row["rank"], r, watchlist=watchlist, prior_desk=prior_desk)
        if payload:
            out.append(payload)
    return out


def build(results: list[CatalystResult], *, as_of: str = "",
          watchlist: set[str] | None = None,
          prior_desk: dict[str, Any] | None = None) -> dict[str, Any]:
    """Full desk.json payload for a run."""
    tickers = board_rows(results, watchlist=watchlist, prior_desk=prior_desk)
    return {"as_of": as_of, "tickers": tickers, "overview": _overview(tickers)}


def find_prior_desk(results_dir: str | Path, current_folder: Path | None = None) -> dict[str, Any] | None:
    """Newest desk.json under the reports directory that is not ``current_folder``."""
    for folder in iter_saved_runs(results_dir):
        if current_folder and folder.resolve() == Path(current_folder).resolve():
            continue
        data = load_desk(folder)
        if data:
            return data
    return None


def write_desk_json(folder: Path, results: list[CatalystResult], as_of: str,
                    watchlist: set[str] | None = None,
                    prior_desk: dict[str, Any] | None = None) -> Path:
    path = Path(folder) / "desk.json"
    path.write_text(
        json.dumps(build(results, as_of=as_of, watchlist=watchlist, prior_desk=prior_desk),
                   indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return path


def load_desk(folder: Path) -> dict[str, Any] | None:
    path = Path(folder) / "desk.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _move_class(value: object) -> str:
    """Right-aligned number, colored only when the session move has a sign."""
    text = "" if value is None else str(value).strip()
    if text.startswith("+"):
        return "num up"
    if text.startswith("-") and text != "—":
        return "num down"
    return "num"


def _mosaic_chip(label: str, value: object, *, gap: bool = False) -> str:
    text = "—" if gap or value in (None, "") else str(value)
    if text == "—":
        gap = True
    cls = "chip gap" if gap else "chip"
    return (
        f'<span class="{cls}" title="{_escape(label)}">'
        f'<span class="chip-k">{_escape(label)}</span> {_escape(text)}</span>'
    )


def _mosaic_cue_chip(cue: dict | None, *, label: str, gap: bool) -> str:
    head = None if gap or not cue else (cue.get("head") or "—")
    return _mosaic_chip(label, head, gap=gap or head == "—")


def _overview_html(desk: dict[str, Any]) -> str:
    ov = desk.get("overview") or _overview(desk.get("tickers") or [])
    massive = ov.get("massive") or {}
    return (
        '<div class="desk-overview">'
        f'<div class="ov-stat"><span class="k">Go</span> '
        f'<span class="v">{_escape(ov.get("go", 0))}</span></div>'
        f'<div class="ov-stat"><span class="k">No</span> '
        f'<span class="v">{_escape(ov.get("no", 0))}</span></div>'
        f'<div class="ov-massive">Massive cues {_escape(massive.get("with_cues", 0))}, '
        f'gaps {_escape(massive.get("gap", 0))}</div>'
        "</div>"
    )


def render_board(desk: dict[str, Any], *, run_id: str = "",
                 board_path: str = "/dashboard") -> str:
    """HTML command board: call-sheet table (mosaic lives on the ticker workspace)."""
    rows = desk.get("tickers") or []
    if not rows:
        return '<p class="muted">No catalyst cards in this run.</p>'
    body = []
    for row in rows:
        gaps_mark = str(row.get("gap_count") or 0) if row.get("has_gaps") else "—"
        why = (row.get("why") or "").strip()
        why_cell = _escape(why) if why else "—"
        ticker = row.get("ticker") or ""
        href = ""
        if run_id and ticker:
            # Percent-encode ticker so "+" is not read as a space by parse_qs.
            href = (
                f'{_escape(board_path)}?run={quote(run_id, safe="")}'
                f'&amp;ticker={quote(ticker, safe="")}'
            )
        name = _escape(ticker)
        if row.get("watchlist"):
            name = f'{name} <span class="wl">★</span>'
        if href:
            name = f'<a href="{href}">{name}</a>'
        kill = (row.get("invalidation") or "").strip()
        kill_bit = (
            f'<div class="kill-line">{_escape(kill)}</div>' if kill else ""
        )
        chance = _escape(_chance_cell_text(row))
        body.append(
            f'<tr class="desk-pick" data-ticker="{_escape(ticker)}">'
            f'<td class="num">{_escape(row.get("rank"))}</td>'
            f'<td class="t">{name}</td>'
            f'<td class="num">{_escape(row.get("price") or "—")}</td>'
            f'<td class="{_move_class(row.get("today"))}">{_escape(row.get("today") or "—")}</td>'
            f'<td class="setup">{_escape(row.get("decision") or "—")}</td>'
            f'<td class="chance">{chance}</td>'
            f'<td class="gaps num">{_escape(gaps_mark)}</td>'
            f'<td class="why">{why_cell}{kill_bit}</td>'
            f"</tr>"
        )
    table = (
        '<table class="desk-board"><thead><tr>'
        '<th class="num">#</th><th>Ticker</th>'
        '<th class="num">Price</th><th class="num">Today</th>'
        '<th>Decision</th><th>Chance</th>'
        '<th class="num">Gaps</th><th>Why</th>'
        f"</tr></thead><tbody>{''.join(body)}</tbody></table>"
    )
    return (
        _overview_html(desk)
        + '<div class="board-scroll" tabindex="0" role="region" aria-label="Ticker comparisons">'
        + table + "</div>"
    )


def _ticker_row(desk: dict[str, Any], ticker: str) -> dict[str, Any] | None:
    for row in desk.get("tickers") or []:
        if row.get("ticker") == ticker:
            return row
    return None


def _scenario_diagram_html(scenarios: list[dict[str, Any]],
                           gates: list[dict[str, Any]] | None = None) -> str:
    """Path bars from saved scenarios, plus gate marks that frame the call."""
    gate_bits = []
    for g in gates or []:
        gate_bits.append(
            f'<span class="gate-mark">{_escape(g.get("name") or "")} '
            f'{_escape(g.get("mark") or "")}</span>'
        )
    gates_row = (
        f'<div class="scenario-gates">{"".join(gate_bits)}</div>'
        if gate_bits else ""
    )
    if not scenarios:
        return (
            '<section class="workspace-scenarios">'
            "<h2>Scenarios</h2>"
            f'{gates_row}'
            '<p class="muted">No scenarios in this run.</p></section>'
        )
    bars = []
    for s in scenarios:
        try:
            pct = max(0, min(100, int(s.get("probability_pct") or 0)))
        except (TypeError, ValueError):
            pct = 0
        move = s.get("move_pct")
        try:
            move_txt = f"{float(move):+g}%" if move is not None else ""
        except (TypeError, ValueError):
            move_txt = ""
        label = (
            f'{_escape(s.get("name") or "—")} · {_escape(s.get("direction") or "")} '
            f'{_escape(move_txt)}'
        )
        direction = str(s.get("direction") or "").lower()
        if direction == "down":
            bar_cls = "scenario-bar down"
        elif direction == "up":
            bar_cls = "scenario-bar up"
        else:
            bar_cls = "scenario-bar flat"
        bars.append(
            f'<div class="scenario-path">'
            f'<div class="scenario-label">{label}</div>'
            f'<div class="scenario-track" aria-hidden="true">'
            f'<div class="{bar_cls}" style="width:{pct}%"></div></div>'
            f'<span class="scenario-percent">{pct}%</span>'
            f'<div class="small muted">if {_escape(s.get("trigger") or "—")}</div>'
            f"</div>"
        )
    return (
        '<section class="workspace-scenarios"><h2>Scenarios</h2>'
        f'{gates_row}{"".join(bars)}</section>'
    )


def _suggestions_html(suggestions: list[dict[str, Any]], *, row: dict[str, Any] | None = None) -> str:
    items_src = list(suggestions or [])
    if not items_src and row is not None:
        # Older desk.json without a suggestions array: format from frozen row fields only.
        items_src = _suggestions(
            invalidation=str(row.get("invalidation") or ""),
            gates=list(row.get("gates") or []),
            gaps=list(row.get("gaps") or []),
            strip=dict(row.get("massive_strip") or {}),
        )
    # Kill already leads the Call / Watch blocks — do not restate it here.
    items_src = [s for s in items_src if (s.get("kind") or "") != "kill"]
    if not items_src:
        return (
            '<section class="workspace-suggestions"><h2>Suggestions</h2>'
            '<p class="muted">Nothing flagged from gates, gaps, or kill line.</p></section>'
        )
    items = []
    for s in items_src:
        items.append(
            f'<li data-kind="{_escape(s.get("kind") or "")}">'
            f'<b>{_escape(s.get("kind") or "")}</b>: {_escape(s.get("text") or "")}</li>'
        )
    return (
        '<section class="workspace-suggestions"><h2>Suggestions</h2>'
        f'<ul>{"".join(items)}</ul></section>'
    )


def _chance_metric(usable: str) -> str:
    """Pull a leading percent from usable text for the mono call line."""
    text = (usable or "").strip()
    if not text or text == "—":
        return "—"
    m = re.match(r"(\d+)\s*%", text)
    return f"{m.group(1)}%" if m else text


def _chance_pair(row: dict[str, Any]) -> tuple[str | None, str | None]:
    """Usable and raw percents for consistent desk labels (ints as strings)."""
    usable = row.get("chance_usable")
    raw = row.get("chance_raw")
    if usable is None or raw is None:
        parsed = _chance_metric(str(row.get("usable") or ""))
        if parsed != "—" and parsed.endswith("%"):
            n = parsed[:-1]
            if usable is None:
                usable = n
            if raw is None:
                raw = n
    def _as_pct(v: object) -> str | None:
        if v is None or v == "" or v == "—":
            return None
        if isinstance(v, int):
            return str(v)
        text = str(v).strip()
        m = re.match(r"(\d+)", text)
        return m.group(1) if m else None

    u = _as_pct(usable)
    r = _as_pct(raw)
    return u, r


def _chance_cell_text(row: dict[str, Any]) -> str:
    """Board Chance cell: usable N% · raw N%."""
    u, r = _chance_pair(row)
    if u is None and r is None:
        return "—"
    if u is None:
        return f"raw {r}%"
    if r is None:
        return f"usable {u}%"
    return f"usable {u}% · raw {r}%"


def render_detail(desk: dict[str, Any], ticker: str, *, run_id: str = "",
                  card_file: str | None = None) -> str:
    """Ticker workspace: Call → Scenarios → Why → Watch/kill → Gaps → Massive."""
    row = _ticker_row(desk, ticker)
    if not row:
        return f'<div class="empty">No desk detail for {_escape(ticker)}.</div>'
    gate_items = []
    for g in row.get("gates") or []:
        gate_items.append(
            f'<li><b>{_escape(g.get("name"))}</b> '
            f'{_escape(g.get("mark"))} {_escape(g.get("detail"))}</li>'
        )
    board = []
    for r in row.get("board") or []:
        board.append(
            f'<li>{_escape(r.get("arrow"))} <b>{_escape(r.get("source"))}</b>: '
            f'{_escape(r.get("detail"))}</li>'
        )
    gaps = row.get("gaps") or []
    gaps_html = (
        "<ul>" + "".join(f"<li>{_escape(g)}</li>" for g in gaps) + "</ul>"
        if gaps else '<p class="muted">No source gaps.</p>'
    )
    massive = row.get("massive") or {}
    strip = row.get("massive_strip") or {}
    available = bool(massive.get("available"))
    mosaic_chips = [
        _mosaic_chip("Rel vol", row.get("rel_volume") or "—", gap=(row.get("rel_volume") or "—") == "—"),
        _mosaic_chip("5D", row.get("ret_5d") or "—", gap=(row.get("ret_5d") or "—") == "—"),
        _mosaic_chip("20D", row.get("ret_20d") or "—", gap=(row.get("ret_20d") or "—") == "—"),
        _mosaic_chip("Earn", row.get("earnings") or "—", gap=(row.get("earnings") or "—") == "—"),
        _mosaic_chip("Trigger", row.get("trigger") or "—", gap=(row.get("trigger") or "—") == "—"),
        _mosaic_chip(
            "Tone",
            None if not available else (massive.get("tone") or {}).get("head"),
            gap=not available,
        ),
        _mosaic_chip(
            "Shorts",
            None if not available else (massive.get("shorts") or {}).get("head"),
            gap=not available,
        ),
        _mosaic_chip(
            "Peers",
            None if not available else (massive.get("peers") or {}).get("head"),
            gap=not available,
        ),
        _mosaic_chip("Session", strip.get("session_range") or "—",
                     gap=(strip.get("session_range") or "—") == "—"),
        _mosaic_chip("News", strip.get("news_since_last_run_label") or "—",
                     gap=not strip.get("news_since_last_run_label")),
    ]
    peer_bits = []
    for p in strip.get("peers") or []:
        peer_bits.append(
            f'{_escape(p.get("ticker") or "")} {_escape(_pct_or_gap(p.get("ret_5d_pct")))}'
        )
    stories = []
    for s in massive.get("stories") or []:
        title = _escape(s.get("title") or "")
        stories.append(
            f'<li>{_escape(s.get("date"))} · {_escape(s.get("publisher"))}: {title}</li>'
        )
    deals = []
    for s in (strip.get("deals") or massive.get("deals") or []):
        deals.append(
            f'<li>{_escape(s.get("date"))}: {_escape(s.get("title"))} '
            f'[{_escape(", ".join(s.get("tags") or []))}]</li>'
        )
    extra_bits = []
    if peer_bits:
        extra_bits.extend(f"<li>Peer tape: {b}</li>" for b in peer_bits)
    if available and stories:
        extra_bits.extend(stories)
    if available and deals:
        extra_bits.extend(deals)
    mosaic_list = (
        f'<ul class="mosaic-bullets">{"".join(extra_bits)}</ul>' if extra_bits else ""
    )
    mosaic_html = (
        f'<section class="workspace-mosaic massive"><h2>Massive cues</h2>'
        f'<div class="mosaic-row">{"".join(mosaic_chips)}</div>'
        f'{mosaic_list}'
        f"</section>"
    )

    full_href = ""
    if run_id:
        if card_file:
            # Keep `.` in the filename; percent-encode anything else (e.g. `+`).
            card_href = f'/run/{quote(run_id, safe="")}/{quote(card_file, safe=".")}'
        else:
            card_href = (
                f'/run/{quote(run_id, safe="")}/report.html#{_escape(ticker)}'
            )
        full_href = (
            f'<p><a class="full-card" href="{card_href}">Open full card</a></p>'
        )
    why = (row.get("why") or "").strip()
    headline = f'<p class="call-title">{_escape(why)}</p>' if why else ""
    sentiment_line = _escape(
        f'{int(row.get("sentiment") or 0):+d} {row.get("sentiment_lean") or "mixed"}'
    )
    kill = (row.get("invalidation") or "").strip()
    kill_text = _escape(kill) if kill else "—"
    usable_n, raw_n = _chance_pair(row)
    usable_m = f"usable {usable_n}%" if usable_n else "usable —"
    raw_m = f"raw {raw_n}%" if raw_n else "raw —"
    bias = _escape(row.get("bias") or "—")
    action = _escape(row.get("action") or "—")
    setup = _escape(row.get("decision") or "—")
    kill_line = (
        f'<li class="kill-line"><b>Invalidated if</b> {kill_text}</li>'
        if kill else
        '<li class="kill-line muted">No kill line on this call.</li>'
    )
    call_html = (
        f'<section class="workspace-call workspace-judgment call-lead">'
        f'<h2 class="ticker-call">{_escape(ticker)}</h2>'
        f'{headline}<p class="decision setup">{setup}</p>'
        f'<ul>'
        f'<li class="call-metrics call-highlight">'
        f'<span class="m">{_escape(usable_m)}</span>'
        f'<span class="m">{_escape(raw_m)}</span>'
        f'<span class="m">bias {bias}</span>'
        f'<span class="m">action {action}</span></li>'
        f'{kill_line}'
        f'</ul></section>'
    )
    why_items = list(gate_items)
    if board:
        why_items.append(f'<li>Sentiment: {sentiment_line}</li>')
        why_items.extend(board)
    why_html = (
        f'<section class="workspace-why"><h2>Why</h2>'
        f'<ul>{"".join(why_items) or "<li>—</li>"}</ul></section>'
    )
    watch_kill = (
        f'<li class="kill-line"><b>Invalidated if</b> {kill_text}</li>'
        if kill else
        '<li class="kill-line muted">No kill line on this call.</li>'
    )
    watch_html = (
        f'<section class="workspace-watch"><h2>Watch / kill</h2>'
        f'<ul>{watch_kill}</ul></section>'
    )
    gaps_section = (
        f'<section class="workspace-gaps gaps"><h2>Gaps</h2>{gaps_html}</section>'
    )
    return (
        f'<section class="desk-detail" data-ticker="{_escape(ticker)}">'
        f'{call_html}'
        f'{_scenario_diagram_html(list(row.get("scenarios") or []), list(row.get("gates") or []))}'
        f'{why_html}'
        f'{watch_html}'
        f'{gaps_section}'
        f'{mosaic_html}'
        f'{_suggestions_html(list(row.get("suggestions") or []), row=row)}'
        f'{full_href}'
        f"</section>"
    )
