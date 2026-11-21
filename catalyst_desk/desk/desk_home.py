"""Saved-run signal board for the localhost desk home.

Built at report write time into ``desk.json``. The dashboard reads that file
only — no Massive, LLM, or other vendor calls from the serve path.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from catalyst_desk.dataflows.sources import massive

from .report import summary_rows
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


def _gates(dec) -> list[dict[str, str]]:
    out = []
    for g in getattr(dec, "gates", None) or []:
        out.append({"name": g.name, "mark": g.mark, "detail": g.detail})
    return out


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
    p = result.dossier.m("price") if result.dossier else {}
    massive = _massive_cues(result.dossier, dec)
    return {
        "rank": rank,
        "ticker": result.ticker,
        "price": price,
        "today": today,
        "decision": getattr(dec, "display_setup", None) or dec.setup,
        "usable": usable,
        "why": headline,
        "verdict": "Go" if getattr(dec, "action", "") == "Setup" else "No",
        "action": getattr(dec, "action", "") or "",
        "bias": getattr(dec, "bias", "") or "",
        "target": dec.target_text() if hasattr(dec, "target_text") else "—",
        "gates": _gates(dec),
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
        "massive_strip": _massive_strip(result.dossier, prior_desk, result.ticker, massive),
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
    return {"as_of": as_of, "tickers": tickers}


def find_prior_desk(results_dir: str | Path, current_folder: Path | None = None) -> dict[str, Any] | None:
    """Newest desk.json under the catalyst reports tree that is not ``current_folder``."""
    root = Path(results_dir) / "catalyst"
    if not root.is_dir():
        return None
    folders = sorted((p for p in root.iterdir() if p.is_dir()), reverse=True)
    for folder in folders:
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


def _cue_cell(cue: dict | None, *, gap: bool) -> str:
    if gap or not cue:
        return "—"
    return _escape(cue.get("head") or "—")


def render_board(desk: dict[str, Any], *, run_id: str = "",
                 board_path: str = "/catalyst-desk") -> str:
    """HTML table for the desk home signal board."""
    rows = desk.get("tickers") or []
    if not rows:
        return '<p class="muted">No catalyst cards in this run.</p>'
    body = []
    for row in rows:
        massive = row.get("massive") or {}
        available = bool(massive.get("available"))
        gaps_mark = str(row.get("gap_count") or 0) if row.get("has_gaps") else "—"
        sentiment = f'{row.get("sentiment", 0):+d} {row.get("sentiment_lean", "mixed")}'
        why = (row.get("why") or "").strip()
        why_cell = _escape(why) if why else "—"
        ticker = row.get("ticker") or ""
        href = ""
        if run_id and ticker:
            # Percent-encode ticker so "+" is not read as a space by parse_qs.
            href = (
                f' data-href="{_escape(board_path)}?run={quote(run_id, safe="")}'
                f'&ticker={quote(ticker, safe="")}"'
            )
        watch_cell = _escape(ticker)
        if row.get("watchlist"):
            watch_cell = f'{watch_cell} <span class="wl">★</span>'
        body.append(
            f'<tr class="desk-pick" data-ticker="{_escape(ticker)}"{href}>'
            f'<td>{_escape(row.get("rank"))}</td>'
            f'<td class="t">{watch_cell}</td>'
            f'<td>{_escape(row.get("price") or "—")}</td>'
            f'<td class="small muted">{_escape(row.get("today") or "—")}</td>'
            f'<td>{_escape(row.get("decision") or "—")}</td>'
            f'<td>{_escape(row.get("usable") or "—")}</td>'
            f'<td class="why">{why_cell}</td>'
            f'<td>{_escape(row.get("rel_volume") or "—")}</td>'
            f'<td>{_escape(row.get("ret_5d") or "—")}</td>'
            f'<td>{_escape(row.get("ret_20d") or "—")}</td>'
            f'<td>{_escape(row.get("earnings") or "—")}</td>'
            f'<td>{_escape(row.get("trigger") or "—")}</td>'
            f'<td>{_cue_cell(massive.get("tone"), gap=not available)}</td>'
            f'<td>{_cue_cell(massive.get("shorts"), gap=not available)}</td>'
            f'<td>{_cue_cell(massive.get("peers"), gap=not available)}</td>'
            f'<td>{_escape(sentiment)}</td>'
            f'<td>{_escape(gaps_mark)}</td>'
            f"</tr>"
        )
    return (
        '<table class="desk-board"><thead><tr>'
        "<th>#</th><th>Ticker</th><th>Price</th><th>Today</th>"
        "<th>Decision</th><th>Usable</th><th>Why</th>"
        "<th>Rel vol</th><th>5D</th><th>20D</th><th>Earn</th><th>Trigger</th>"
        "<th>Tone</th><th>Shorts</th><th>Peers</th>"
        "<th>Sentiment</th><th>Gaps</th>"
        f"</tr></thead><tbody>{''.join(body)}</tbody></table>"
    )


def _ticker_row(desk: dict[str, Any], ticker: str) -> dict[str, Any] | None:
    for row in desk.get("tickers") or []:
        if row.get("ticker") == ticker:
            return row
    return None


def render_detail(desk: dict[str, Any], ticker: str, *, run_id: str = "") -> str:
    """Detail pane HTML for one ticker from desk.json."""
    row = _ticker_row(desk, ticker)
    if not row:
        return f'<div class="empty">No desk detail for {_escape(ticker)}.</div>'
    gates = []
    for g in row.get("gates") or []:
        gates.append(
            f'<div class="gate"><b>{_escape(g.get("name"))}</b> '
            f'{_escape(g.get("mark"))} {_escape(g.get("detail"))}</div>'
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
    range_html = (
        f'<div class="stat"><div class="k">Session range</div>'
        f'<div class="v">{_escape(strip.get("session_range") or "—")}</div></div>'
    )
    news_html = (
        f'<div class="stat"><div class="k">News since last run</div>'
        f'<div class="v">{_escape(strip.get("news_since_last_run_label") or "—")}</div></div>'
    )
    peer_bits = []
    for p in strip.get("peers") or []:
        peer_bits.append(
            f'{_escape(p.get("ticker") or "")} {_escape(_pct_or_gap(p.get("ret_5d_pct")))}'
        )
    peers_html = (
        f'<p class="small"><b>Peers</b>: {", ".join(peer_bits)}</p>'
        if peer_bits else '<p class="small muted">Peers: —</p>'
    )
    if massive.get("available"):
        cues = "".join(
            f'<div class="stat"><div class="k">{_escape(label)}</div>'
            f'<div class="v">{_escape((massive.get(key) or {}).get("head") or "—")}</div>'
            f'<div class="s">{_escape((massive.get(key) or {}).get("sub") or "")}</div></div>'
            for label, key in (("Tone", "tone"), ("Shorts", "shorts"), ("Peers", "peers"))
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
        massive_html = (
            f'<section class="massive"><h2>Wire &amp; tape (Massive)</h2>'
            f'<div class="tape">{range_html}{news_html}{cues}</div>'
            f'{peers_html}'
            + (f'<p class="small"><b>Stories</b></p><ul>{"".join(stories)}</ul>' if stories else "")
            + (f'<p class="small"><b>Deals</b></p><ul>{"".join(deals)}</ul>' if deals else "")
            + "</section>"
        )
    else:
        massive_html = (
            f'<section class="massive"><h2>Wire &amp; tape (Massive)</h2>'
            f'<div class="tape">{range_html}{news_html}</div>{peers_html}<p>—</p></section>'
        )

    full_href = ""
    if run_id:
        full_href = (
            f'<p><a class="full-card" href="/run/{_escape(run_id)}/report.html#'
            f'{_escape(ticker)}">Open full card</a></p>'
        )
    why = (row.get("why") or "").strip()
    expect = _escape(why) if why else "—"
    sentiment_line = _escape(
        f'{int(row.get("sentiment") or 0):+d} {row.get("sentiment_lean") or "mixed"}'
    )
    return (
        f'<section class="desk-detail" data-ticker="{_escape(ticker)}">'
        f'<p class="verdict">{_escape(row.get("verdict") or "No")}</p>'
        f'<p class="decision">{_escape(row.get("decision") or "—")}</p>'
        f'<p>{_escape(row.get("usable") or "—")}</p>'
        f'{"".join(gates)}'
        f'<p class="expect">{expect}</p>'
        f'<p class="target">{_escape(row.get("target") or "—")}</p>'
        f'{massive_html}'
        f'<section class="sentiment"><h2>Sentiment board</h2>'
        f'<p>{sentiment_line}</p>'
        f'<ul>{"".join(board)}</ul></section>'
        f'<section class="gaps"><h2>Data gaps</h2>{gaps_html}</section>'
        f'{full_href}'
        f"</section>"
    )
