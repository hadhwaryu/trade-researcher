"""Localhost dashboard for Trade Researcher reports.

Serves ``http://127.0.0.1:8787/dashboard`` (default): tabs Runs | Track record |
Full detail | Telegram. Runs: two-pane desk (run list + signal board / ticker
workspace from ``desk.json``). Full detail (also ``/detail``): date → run folder
→ file tree. Telegram: config status + brief preview + optional POST send.
Full card via ``report.html``. Legacy paths ``/trade-researcher``, ``/datalish``,
``/catalyst-desk`` still open the desk. No extra packages — stdlib
``http.server`` only. The ``datalish`` console script is a thin alias.
"""

from __future__ import annotations

import argparse
import html
import json
import mimetypes
import os
import re
import threading
import webbrowser
from collections import Counter
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
from zoneinfo import ZoneInfo

from trade_researcher.default_config import build_default_config, setting
from trade_researcher.desk.desk_css import SHARED_ROOT, TYPE_BASE
from trade_researcher.desk.report import iter_saved_runs, parse_run_stamp
from trade_researcher.desk.schedule import MT as _SCHEDULE_MT, SLOTS as _SCHEDULE_SLOTS

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787
DASHBOARD_PATH = "/dashboard"
DETAIL_PATH = "/detail"
_MT = ZoneInfo("America/Denver")
_SHELL_PATHS = frozenset({
    "/", DASHBOARD_PATH, f"{DASHBOARD_PATH}/",
    DETAIL_PATH, f"{DETAIL_PATH}/",
    # Legacy bookmarks.
    "/trade-researcher", "/trade-researcher/",
    "/datalish", "/datalish/",
    "/catalyst-desk", "/catalyst-desk/",
})
_PILL_RE = re.compile(
    r'class="pill[^"]*"[^>]*>('
    r'Up [/·] Setup|Down [/·] Setup|Up [/·] Wait|Down [/·] Wait|Mixed [/·] Wait|'
    r'Up [/·] Crowded|Down [/·] Crowded|Up [/·] No edge|Down [/·] No edge|Flat [/·] No edge|'
    r'Bullish setup|Bearish setup|Wait for confirmation|No edge'
    r')</',
)
_SETUP_SHORT = {
    "Up / Setup": "Up/Setup", "Up · Setup": "Up/Setup",
    "Down / Setup": "Down/Setup", "Down · Setup": "Down/Setup",
    "Up / Wait": "Up/Wait", "Up · Wait": "Up/Wait",
    "Down / Wait": "Down/Wait", "Down · Wait": "Down/Wait",
    "Mixed / Wait": "Mixed/Wait", "Mixed · Wait": "Mixed/Wait",
    "Up / Crowded": "Up/Crowded", "Up · Crowded": "Up/Crowded",
    "Down / Crowded": "Down/Crowded", "Down · Crowded": "Down/Crowded",
    "Up / No edge": "Up/No edge", "Up · No edge": "Up/No edge",
    "Down / No edge": "Down/No edge", "Down · No edge": "Down/No edge",
    "Flat / No edge": "No edge", "Flat · No edge": "No edge",
    # Legacy
    "Bullish setup": "Bullish",
    "Bearish setup": "Bearish",
    "Wait for confirmation": "Wait",
    "No edge": "No edge",
}


def reports_root(results_dir: str | None = None) -> Path:
    """The reports directory. New runs sit here. Older runs may still sit in ``catalyst/``."""
    root = Path(results_dir or build_default_config()["results_dir"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def home_url(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> str:
    return f"http://{host}:{port}{DASHBOARD_PATH}"


def _quote_run(run_id: str) -> str:
    """Percent-encode a run folder name for a query value or a ``/run/`` path."""
    return quote(run_id, safe="")


def human_when(run_id: str) -> str:
    """Run folder (legacy ``YYYY-MM-DD_HHMMSS`` or ``November 21, 2026 NVDA 7.23.36 PM``) → ``21 Nov, 7:23 PM MST``."""
    parsed = parse_run_stamp(run_id)
    if not parsed:
        return run_id
    as_of, clock = parsed
    try:
        when = datetime.strptime(f"{as_of}{clock}", "%Y-%m-%d%H%M%S").replace(tzinfo=_MT)
    except ValueError:
        return run_id
    hour = when.strftime("%I").lstrip("0") or "12"
    return f"{when.day} {when.strftime('%b')}, {hour}:{when.strftime('%M %p')} {when.tzname()}"


def setup_mix_label(counts: dict[str, int]) -> str:
    """Compact mix for an archive row, e.g. ``3 Up/Setup, 2 Up/Wait, 1 No edge``."""
    order = (
        "Up / Setup", "Down / Setup", "Up / Wait", "Down / Wait", "Mixed / Wait",
        "Up / Crowded", "Down / Crowded", "Up / No edge", "Down / No edge", "Flat / No edge",
        "Up · Setup", "Down · Setup", "Up · Wait", "Down · Wait", "Mixed · Wait",
        "Up · Crowded", "Down · Crowded", "Up · No edge", "Down · No edge", "Flat · No edge",
        "Bullish setup", "Bearish setup", "Wait for confirmation", "No edge",
    )
    bits = []
    for key in order:
        n = counts.get(key) or 0
        if n:
            bits.append(f"{n} {_SETUP_SHORT.get(key, key)}")
    extras = sorted(k for k in counts if k not in order and counts[k])
    for key in extras:
        bits.append(f"{counts[key]} {_SETUP_SHORT.get(key, key)}")
    return ", ".join(bits)


def _ticker_rows_from_run_payload(payload) -> list:
    """Accept legacy list ``run.json`` or wrapped ``{run_settings, tickers}``."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        rows = payload.get("tickers")
        if isinstance(rows, list):
            return rows
    return []


def _setups_from_payload(payload) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for row in _ticker_rows_from_run_payload(payload):
        if not isinstance(row, dict):
            continue
        setup = row.get("setup") or (row.get("decision") or {}).get("setup")
        if setup:
            counts[str(setup)] += 1
    return dict(counts)


def _setups_from_report(report: Path) -> dict[str, int]:
    try:
        html = report.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return {}
    return dict(Counter(_PILL_RE.findall(html)))


def list_runs(root: Path) -> list[dict]:
    """Past runs newest first. Each has id, as_of, saved_at, label, tickers, setups, has_report."""
    out = []
    for folder in iter_saved_runs(root):
        parsed = parse_run_stamp(folder.name)
        if not parsed:
            continue
        report = folder / "report.html"
        tickers = sorted(
            p.stem for p in folder.glob("*.md")
            if p.name not in ("summary.md",) and p.stem.upper() == p.stem
        )
        setups: dict[str, int] = {}
        run_json = folder / "run.json"
        if run_json.exists():
            try:
                payload = json.loads(run_json.read_text(encoding="utf-8"))
                rows = _ticker_rows_from_run_payload(payload)
                if rows:
                    tickers = [r.get("ticker") or "?" for r in rows if isinstance(r, dict)]
                    setups = _setups_from_payload(payload)
            except (OSError, ValueError):
                pass
        if not setups and report.exists():
            setups = _setups_from_report(report)
        day, clock = parsed
        try:
            when = datetime.strptime(f"{day}{clock}", "%Y-%m-%d%H%M%S").replace(tzinfo=_MT)
            saved = f"{when.strftime('%Y-%m-%d %H:%M')} {when.tzname()}"
        except ValueError:
            saved = folder.name
        out.append({
            "id": folder.name,
            "as_of": day,
            "saved_at": saved,
            "label": human_when(folder.name),
            "clock": clock,
            "tickers": tickers,
            "setups": setups,
            "has_report": report.exists(),
        })
    return out


def today_slot_statuses(slots: list[dict] | None, today: str | None = None) -> list[dict]:
    """Denver weekday slots for ``today`` (YYYY-MM-DD) with ran/missed/failed/pending."""
    if today is None:
        today = datetime.now(_SCHEDULE_MT).date().isoformat()
    by_slot: dict[str, str] = {}
    for row in slots or []:
        if str(row.get("date") or "") != today:
            continue
        status = row.get("status")
        if status not in {"ran", "missed", "failed"}:
            continue
        label = str(row.get("slot") or "")
        if label:
            by_slot[label] = status
    out = []
    for hour, minute in _SCHEDULE_SLOTS:
        label = f"{hour:02d}:{minute:02d}"
        out.append({"slot": label, "status": by_slot.get(label, "pending")})
    return out


def _schedule_strip_html(slots: list[dict] | None, today: str | None = None) -> str:
    bits = []
    for item in today_slot_statuses(slots, today=today):
        bits.append(
            f'<span class="slot">'
            f'<span class="t">{html.escape(item["slot"], quote=True)}</span>'
            f'<span class="s">{html.escape(item["status"], quote=True)}</span>'
            f"</span>"
        )
    return f'<div class="schedule-strip" aria-label="Today schedule">{"".join(bits)}</div>'


def run_folder(root: Path, run_id: str) -> Path | None:
    """A run directly under the reports directory, or the same name under ``catalyst/``.

    The id is one path segment that parses as a run. The resolved folder must stay
    inside the reports directory. A direct child wins when both trees have that name.
    """
    if parse_run_stamp(run_id) is None or "/" in run_id or "\\" in run_id:
        return None
    base = root.resolve()
    for candidate in (root / run_id, root / "catalyst" / run_id):
        folder = candidate.resolve()
        try:
            folder.relative_to(base)
        except ValueError:
            continue
        if folder.is_dir():
            return folder
    return None


def _ticker_card_file(folder: Path | None, ticker: str | None) -> str | None:
    """Safe `{TICKER}.html` name when that file exists under the run folder."""
    if folder is None or not ticker:
        return None
    try:
        from trade_researcher.dataflows.symbols import safe_ticker_component

        name = f"{safe_ticker_component(ticker)}.html"
    except ValueError:
        return None
    path = folder / name
    if not path.is_file():
        return None
    return name


def _ask_panel_html(run_id: str, ticker: str) -> str:
    """Ask-about-this-run strip for an open ticker (R1)."""
    rid = html.escape(run_id, quote=True)
    tid = html.escape(ticker, quote=True)
    return f"""
<aside class="report-ask" data-run="{rid}" data-ticker="{tid}">
  <h2 class="report-ask-title">Ask about this run</h2>
  <form class="report-ask-form" action="/api/report-ask" method="post">
    <label class="report-ask-label" for="report-ask-q">Question</label>
    <textarea id="report-ask-q" class="report-ask-q" name="question" rows="2"
      maxlength="2000" required placeholder="e.g. Which gate failed?"></textarea>
    <button type="submit" class="report-ask-go">Ask</button>
  </form>
  <div class="report-ask-out" aria-live="polite"></div>
</aside>
<script>(function(){{
  var box=document.querySelector('.report-ask');
  if(!box) return;
  var form=box.querySelector('.report-ask-form');
  var out=box.querySelector('.report-ask-out');
  var q=box.querySelector('.report-ask-q');
  form.addEventListener('submit', function(ev){{
    ev.preventDefault();
    out.textContent='Asking…';
    fetch('/api/report-ask', {{
      method:'POST',
      headers:{{'Content-Type':'application/json'}},
      body:JSON.stringify({{
        run:box.getAttribute('data-run'),
        ticker:box.getAttribute('data-ticker'),
        question:(q.value||'').trim()
      }})
    }}).then(function(r){{
      return r.json().then(function(j){{ return {{ok:r.ok, j:j}}; }});
    }}).then(function(res){{
      if(res.ok && res.j && res.j.answer){{ out.textContent=res.j.answer; }}
      else {{ out.textContent=(res.j && res.j.error) || 'Ask failed.'; }}
    }}).catch(function(){{ out.textContent='Ask failed.'; }});
  }});
}})();</script>
"""


def _main_pane(root: Path | None, chosen: str | None, ticker: str | None) -> str:
    """Signal board / full ticker card / detail fallback, or report iframe when desk.json is missing."""
    if not chosen:
        return (
            '<div class="empty">No reports yet. Run <code>trade-researcher NVDA</code> for named '
            "tickers, or <code>trade-researcher</code> to scan what’s in play, then refresh this page.</div>"
        )
    desk = None
    folder = None
    if root is not None:
        from trade_researcher.desk import desk_home
        folder = run_folder(root, chosen)
        desk = desk_home.load_desk(folder) if folder is not None else None
    if not desk:
        return f'<iframe title="Trade Researcher report" src="/run/{_quote_run(chosen)}/report.html"></iframe>'
    from trade_researcher.desk import desk_home
    if ticker:
        back = f'<p class="desk-back"><a href="{DASHBOARD_PATH}?run={_quote_run(chosen)}">← Board</a></p>'
        ask = _ask_panel_html(chosen, ticker)
        card_file = _ticker_card_file(folder, ticker)
        if card_file:
            # Keep `.` in the filename; percent-encode anything else (e.g. `+`).
            src = f"/run/{_quote_run(chosen)}/{quote(card_file, safe='.')}?embed=1"
            return (
                f'<div class="desk-main desk-embed">{back}'
                f'<iframe title="{html.escape(ticker, quote=True)} full card" '
                f'src="{html.escape(src, quote=True)}"></iframe>{ask}</div>'
            )
        detail = desk_home.render_detail(desk, ticker, run_id=chosen)
        return f'<div class="desk-main">{back}{detail}{ask}</div>'
    board = desk_home.render_board(desk, run_id=chosen, board_path=DASHBOARD_PATH)
    script = (
        "<script>(function(){document.querySelectorAll('tr.desk-pick[data-href]').forEach("
        "function(row){row.style.cursor='pointer';row.addEventListener('click',function(){"
        "location.href=row.getAttribute('data-href');});});})();</script>"
    )
    return f'<div class="desk-main">{board}{script}</div>'


_ALLOWED_RUN_FILE_SUFFIXES = frozenset({".html", ".htm", ".md", ".json", ".txt", ".csv"})
_SAFE_RUN_FILE_NAME = re.compile(
    r"^[A-Za-z0-9._^=+-]+\.(html|htm|md|json|txt|csv)$", re.IGNORECASE)
_BATCH_FILE_ORDER = ("summary.md", "report.html", "desk.json", "run.json")


def list_run_files(folder: Path | None) -> list[dict]:
    """Safe files in a run folder for the Full detail tab (name + short label)."""
    if folder is None or not folder.is_dir():
        return []
    found: dict[str, dict] = {}
    for path in folder.iterdir():
        if not path.is_file():
            continue
        name = path.name
        if ".." in name or not _SAFE_RUN_FILE_NAME.fullmatch(name):
            continue
        if path.suffix.lower() not in _ALLOWED_RUN_FILE_SUFFIXES:
            continue
        found[name] = {"name": name, "label": _run_file_label(name)}
    out: list[dict] = []
    for name in _BATCH_FILE_ORDER:
        if name in found:
            out.append(found.pop(name))
    for name in sorted(found):
        out.append(found[name])
    return out


def _run_file_label(name: str) -> str:
    known = {
        "summary.md": "Batch summary",
        "report.html": "Full report",
        "desk.json": "Desk board data",
        "run.json": "Run payload",
    }
    if name in known:
        return known[name]
    stem, _, suffix = name.rpartition(".")
    low = suffix.lower()
    if low == "md":
        return f"{stem} notes"
    if low in ("html", "htm"):
        return f"{stem} card"
    return name


def _normalize_tab(tab: str | None) -> str:
    """Only ``runs``, ``track``, ``detail``, and ``telegram`` are real tabs; else → Runs."""
    if tab == "track":
        return "track"
    if tab == "detail":
        return "detail"
    if tab == "telegram":
        return "telegram"
    return "runs"


def _shell_tabs_html(*, active: str) -> str:
    runs_on = " active" if active == "runs" else ""
    track_on = " active" if active == "track" else ""
    detail_on = " active" if active == "detail" else ""
    telegram_on = " active" if active == "telegram" else ""
    return (
        f'<nav class="shell-tabs" aria-label="Desk sections">'
        f'<a class="tab{runs_on}" data-tab="runs" href="{DASHBOARD_PATH}?tab=runs">Runs</a>'
        f'<a class="tab{track_on}" data-tab="track" href="{DASHBOARD_PATH}?tab=track">'
        f'Track record</a>'
        f'<a class="tab{detail_on}" data-tab="detail" href="{DASHBOARD_PATH}?tab=detail">'
        f'Full detail</a>'
        f'<a class="tab{telegram_on}" data-tab="telegram" href="{DASHBOARD_PATH}?tab=telegram">'
        f'Telegram</a></nav>'
    )


def telegram_send_run(root: Path | None, run_id: str | None) -> dict:
    """Load ``desk.json`` for ``run_id`` and send the brief. Never takes secrets as args."""
    from trade_researcher.desk import telegram as tg

    if root is None or not run_id or parse_run_stamp(run_id) is None:
        return {"ok": False, "detail": "Unknown or invalid run"}
    folder = run_folder(root, run_id)
    if folder is None:
        return {"ok": False, "detail": "Run not found"}
    from trade_researcher.desk import desk_home

    desk = desk_home.load_desk(folder)
    if not desk:
        return {"ok": False, "detail": "No desk.json for this run"}
    return tg.send_brief(tg.format_brief(desk))


def _telegram_pane_html(*, root: Path | None, chosen: str | None,
                        notice: str | None = None) -> str:
    """Telegram tab: secret status (booleans), preview, optional send form."""
    from trade_researcher.desk import telegram as tg

    status = tg.config_status()
    token_bit = "set" if status["token_set"] else "not set"
    chat_bit = "set" if status["chat_id_set"] else "not set"
    can_send = status["token_set"] and status["chat_id_set"]
    desk = None
    folder = run_folder(root, chosen) if root is not None and chosen else None
    if folder is not None:
        from trade_researcher.desk import desk_home
        desk = desk_home.load_desk(folder)
    if desk:
        preview = tg.format_brief(desk)
    elif chosen:
        preview = "No board rows for this run (missing desk.json)."
    else:
        preview = "No run selected. Open Runs, pick a report, then return here."
    notice_html = (
        f'<p class="telegram-notice">{html.escape(notice)}</p>' if notice else ""
    )
    send_block = ""
    if chosen and desk and can_send:
        send_block = (
            f'<form method="post" action="{DASHBOARD_PATH}" class="telegram-send">'
            f'<input type="hidden" name="action" value="telegram_send">'
            f'<input type="hidden" name="run" value="{html.escape(chosen, quote=True)}">'
            f'<button type="submit">Send to Telegram</button></form>'
        )
    elif chosen and desk and not can_send:
        send_block = (
            '<p class="muted">Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the environment '
            "to enable Send.</p>"
        )
    runs_links = ""
    if root is not None:
        reported = [r for r in list_runs(root) if r.get("has_report")]
        if reported:
            bits = []
            for item in reported[:12]:
                bits.append(
                    f'<a href="{DASHBOARD_PATH}?tab=telegram&amp;run={_quote_run(item["id"])}">'
                    f'{_escape(item["label"])}</a>'
                )
            runs_links = '<p class="telegram-runs">Runs: ' + " · ".join(bits) + "</p>"
    return (
        f'<div class="telegram-pane">'
        f'<h2>Telegram</h2>'
        f'<p class="telegram-status">Bot token: <b>{token_bit}</b> · '
        f'Chat ID: <b>{chat_bit}</b></p>'
        f'{notice_html}'
        f'{runs_links}'
        f'<h3>Message preview</h3>'
        f'<pre class="telegram-preview">{html.escape(preview)}</pre>'
        f'{send_block}'
        f'<p class="muted small">One-way brief from the saved board. Auto-send after scans comes later.</p>'
        f'</div>'
    )


def _reports_tree_html(*, root: Path | None, runs: list[dict]) -> str:
    """Full detail body: reports root → dates → run folders → files."""
    if root is None:
        return (
            '<div class="files-pane"><h2>Full detail</h2>'
            '<p class="empty">No reports folder. Run <code>trade-researcher</code> '
            "and refresh.</p></div>"
        )
    root_bit = (
        f'<p class="folder-path">Reports root: '
        f'<code>{_escape(str(root.resolve()))}</code></p>'
    )
    reported = [r for r in runs if r.get("has_report")]
    if not reported:
        return (
            f'<div class="files-pane"><h2>Full detail</h2>{root_bit}'
            '<p class="empty">No saved reports yet. Run <code>trade-researcher</code> '
            "and refresh.</p></div>"
        )
    by_day: dict[str, list[dict]] = {}
    for row in reported:
        by_day.setdefault(str(row.get("as_of") or ""), []).append(row)
    day_blocks: list[str] = []
    for day in sorted(by_day, reverse=True):
        if not day:
            continue
        run_blocks: list[str] = []
        day_runs = sorted(
            by_day[day],
            key=lambda r: str(r.get("clock") or ""),
            reverse=True,
        )
        for row in day_runs:
            run_id = str(row["id"])
            folder = run_folder(root, run_id)
            files = list_run_files(folder)
            file_rows = []
            for item in files:
                href = f"/run/{_quote_run(run_id)}/{quote(item['name'], safe='')}"
                file_rows.append(
                    f'<li><a href="{_escape(href)}">{_escape(item["name"])}</a>'
                    f'<span class="file-label">{_escape(item["label"])}</span></li>'
                )
            files_html = (
                f'<ul class="run-files">{"".join(file_rows)}</ul>'
                if file_rows
                else '<p class="empty">No readable files in this run folder.</p>'
            )
            folder_bit = ""
            if folder is not None:
                folder_bit = (
                    f'<p class="folder-path">On disk: '
                    f'<code>{_escape(str(folder.resolve()))}</code></p>'
                )
            tickers = ", ".join(str(t) for t in (row.get("tickers") or [])[:8])
            if len(row.get("tickers") or []) > 8:
                tickers += "…"
            meta = _escape(row.get("label") or run_id)
            if tickers:
                meta = f"{meta} · {_escape(tickers)}"
            run_blocks.append(
                f'<li class="tree-run"><details open>'
                f'<summary><span class="run-id">{_escape(run_id)}</span>'
                f'<span class="meta">{meta}</span></summary>'
                f"{folder_bit}{files_html}</details></li>"
            )
        day_blocks.append(
            f'<li class="tree-day"><details open>'
            f"<summary>{_escape(day)}</summary>"
            f'<ul class="tree-runs">{"".join(run_blocks)}</ul></details></li>'
        )
    return (
        f'<div class="files-pane"><h2>Full detail</h2>{root_bit}'
        f'<ul class="tree-days">{"".join(day_blocks)}</ul></div>'
    )


def _track_pane_html(*, root: Path | None) -> str:
    """Track tab body: scorecard from local calls.jsonl + followed marks (no live prices)."""
    from trade_researcher.desk import track as track_mod

    results_dir = str(root) if root is not None else ""
    rows = track_mod.scorecard_rows(results_dir) if results_dir else []
    body = track_mod.scorecard_html(rows, board_path=DASHBOARD_PATH)
    return f'<div class="track-pane">{body}</div>'


def _shell(runs: list[dict], selected: str | None, *, host: str, port: int,
           day: str | None = None, slots: list[dict] | None = None,
           selected_slot: str | None = None, root: Path | None = None,
           ticker: str | None = None, today: str | None = None,
           tab: str | None = None, notice: str | None = None) -> str:
    del host, port  # URL lives in the address bar; keep the header human.
    active_tab = _normalize_tab(tab)
    if today is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", today):
        today = None
    raw_slots = list(slots or [])
    slots = [s for s in raw_slots if s.get("status") in {"missed", "failed", "ran"}]
    schedule_strip = _schedule_strip_html(raw_slots, today=today)
    if day and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        day = None
    if selected_slot and not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", selected_slot):
        selected_slot = None
    reported = [r for r in runs if r["has_report"]]
    days = sorted({r["as_of"] for r in reported} | {s["date"] for s in slots if s.get("date")}, reverse=True)
    missed_hit = None
    if selected_slot:
        slot_day, _, slot_hm = selected_slot.partition("T")
        missed_hit = next((s for s in slots if s["date"] == slot_day and s["slot"] == slot_hm
                            and s["status"] in {"missed", "failed"}), None)
        if missed_hit:
            day = slot_day
    if day not in days:
        day = None
    latest = next((r for r in reported), None)
    if missed_hit:
        chosen = None
    elif selected and any(r["id"] == selected and r["has_report"] for r in reported):
        chosen = selected
    elif day:
        chosen = next((r["id"] for r in reported if r["as_of"] == day), None)
    else:
        chosen = latest["id"] if latest else None
    chosen_row = next((r for r in reported if r["id"] == chosen), None)
    active_day = day or (chosen_row["as_of"] if chosen_row else (days[0] if days else None))
    rows = []
    for when in days:
        active = " active" if when == active_day else ""
        rows.append(
            f'<a class="day{active}" href="{DASHBOARD_PATH}?tab=runs&amp;day={when}">'
            f'{_escape(when)}</a>'
        )
        if when != active_day:
            continue
        times = [("run", r.get("clock") or "", r) for r in reported if r["as_of"] == when]
        for note in slots:
            if note["date"] == when and note["status"] != "ran":
                times.append(("slot", note["slot"].replace(":", "") + "00", note))
        times.sort(key=lambda item: item[1], reverse=True)
        for kind, _key, item in times:
            if kind == "run":
                on = " active" if item["id"] == chosen else ""
                names = ", ".join(item["tickers"][:8]) + ("…" if len(item["tickers"]) > 8 else "")
                mix = setup_mix_label(item.get("setups") or {})
                sub = mix or (names or "no tickers")
                # When the second line is the setup mix, keep the symbols on the time line.
                when_label = f"{item['label']}, {names}" if names and mix else item["label"]
                n = len(item["tickers"])
                rows.append(
                    f'<a class="run{on}" href="{DASHBOARD_PATH}?tab=runs&amp;run={_quote_run(item["id"])}" '
                    f'title="{_escape(item["id"])}">'
                    f'<span class="when">{_escape(when_label)}</span>'
                    f'<span class="mix">{_escape(sub)}</span>'
                    f'<span class="meta">{n} ticker{"s" if n != 1 else ""}</span></a>'
                )
            else:
                stamp = f'{item["date"]}T{item["slot"]}'
                word = "missed" if item["status"] == "missed" else "failed"
                rows.append(
                    f'<a class="run missed" href="{DASHBOARD_PATH}?tab=runs&amp;slot={_escape(stamp)}">'
                    f'{_escape(item["slot"])} {word}</a>'
                )
    if missed_hit:
        iframe = f'<div class="empty">{missed_hit["status"]}</div>'
    else:
        safe_ticker = None
        if ticker and re.fullmatch(r"[A-Za-z0-9._^=+-]{1,32}", ticker):
            safe_ticker = ticker
        iframe = _main_pane(root, chosen, safe_ticker)
    if chosen_row:
        n = len(chosen_row["tickers"])
        latest_bit = ", latest" if latest and chosen == latest["id"] else ""
        mix = setup_mix_label(chosen_row.get("setups") or {})
        header_meta = (
            f'{_escape(chosen_row["label"])}, {n} ticker{"s" if n != 1 else ""}'
            f'{latest_bit}'
            + (f', {_escape(mix)}' if mix else "")
        )
    else:
        header_meta = "No report selected"
    tabs = _shell_tabs_html(active=active_tab)
    if active_tab == "track":
        body_main = _track_pane_html(root=root)
    elif active_tab == "detail":
        body_main = _reports_tree_html(root=root, runs=runs)
    elif active_tab == "telegram":
        body_main = _telegram_pane_html(root=root, chosen=chosen, notice=notice)
    else:
        body_main = f"""<div class="desk">
  <aside class="runs-pane">
    <h2>Runs</h2>
    <div class="runs">
      {"".join(rows) if rows else '<p class="empty" style="padding:12px 8px">No saved reports yet.</p>'}
    </div>
  </aside>
  <div class="frame">{iframe}</div>
</div>"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Trade Researcher localhost desk: ranked catalyst runs with chance, bias, and action.">
<title>Trade Researcher</title>
<style>
{SHARED_ROOT}
{TYPE_BASE}
html, body {{ height: 100%; overflow-x: clip; }}
body {{
  display: flex; flex-direction: column; overflow-x: clip; overflow-y: hidden;
}}
header {{
  flex: 0 0 auto; padding: 14px 22px; display: flex; flex-wrap: wrap; gap: 8px 18px;
  align-items: baseline; border-bottom: 1px solid var(--line);
  background: var(--bg);
}}
header .brand {{
  font-size: 1.05rem; font-weight: 650; letter-spacing: 0; margin: 0; color: var(--brand);
}}
header .brand span {{ color: var(--brand); }}
header .meta {{ color: var(--ink-muted); font-size: 1rem; }}
.shell-tabs {{
  flex: 0 0 auto; display: flex; gap: 4px 18px; padding: 0 22px;
  border-bottom: 1px solid var(--line); background: var(--bg);
}}
.shell-tabs .tab {{
  display: inline-block; padding: 10px 2px 12px; text-decoration: none;
  color: var(--ink-muted); font-size: 15px; font-weight: 650;
  border-bottom: 2px solid transparent; margin-bottom: -1px;
}}
.shell-tabs .tab:hover {{ color: var(--ink); }}
.shell-tabs .tab.active {{ color: var(--ink); border-bottom-color: var(--ink); }}
.track-pane {{
  flex: 1; min-height: 0; overflow: auto; padding: 18px 22px 48px; background: var(--bg);
}}
.files-pane {{
  flex: 1; min-height: 0; overflow: auto; padding: 18px 22px 48px; background: var(--bg);
}}
.files-pane h2 {{
  margin: 0 0 10px; font-size: 1.05rem; font-weight: 650; color: var(--ink);
}}
.files-pane .folder-path {{
  margin: 0 0 12px; color: var(--ink-muted); font-size: 0.92rem; word-break: break-all;
}}
.files-pane .folder-path code {{
  font-size: 0.88rem; color: var(--ink);
}}
.files-pane ul.tree-days,
.files-pane ul.tree-runs,
.files-pane ul.run-files {{
  list-style: none; margin: 0; padding: 0;
}}
.files-pane li.tree-day {{ margin: 0 0 14px; }}
.files-pane li.tree-run {{ margin: 8px 0 8px 12px; }}
.files-pane .tree-day > details > summary,
.files-pane .tree-run > details > summary {{
  cursor: pointer; font-weight: 650; color: var(--ink); list-style: none;
  display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: baseline;
}}
.files-pane .tree-day > details > summary::-webkit-details-marker,
.files-pane .tree-run > details > summary::-webkit-details-marker {{ display: none; }}
.files-pane .tree-day > details > summary::before,
.files-pane .tree-run > details > summary::before {{
  content: "▸ "; color: var(--ink-muted); font-weight: 400;
}}
.files-pane .tree-day > details[open] > summary::before,
.files-pane .tree-run > details[open] > summary::before {{ content: "▾ "; }}
.files-pane .tree-run .run-id {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.92rem; }}
.files-pane .tree-run .meta {{ color: var(--ink-muted); font-weight: 400; font-size: 0.92rem; }}
.files-pane ul.run-files {{
  margin: 4px 0 8px 18px; display: flex; flex-direction: column; gap: 4px;
}}
.files-pane ul.run-files li {{
  display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: baseline;
  padding: 6px 0; border-bottom: 1px solid var(--line);
}}
.files-pane ul.run-files a {{
  font-weight: 650; color: var(--ink); text-decoration: underline;
  text-underline-offset: 2px;
}}
.files-pane ul.run-files .file-label {{
  color: var(--ink-muted); font-size: 0.92rem;
}}
.track-pane h2 {{
  font-size: 16px; font-weight: 650; margin: 24px 0 10px; color: var(--ink);
}}
.track-pane h2:first-child {{ margin-top: 0; }}
.telegram-pane {{
  flex: 1; overflow: auto; padding: 18px 22px 28px; max-width: 52rem;
}}
.telegram-pane h2 {{ margin: 0 0 10px; font-size: 1.25rem; }}
.telegram-pane h3 {{ margin: 18px 0 8px; font-size: 1rem; }}
.telegram-status {{ margin: 0 0 12px; }}
.telegram-notice {{ margin: 0 0 12px; color: var(--ink); }}
.telegram-runs {{ margin: 0 0 14px; font-size: 0.92rem; line-height: 1.5; }}
.telegram-runs a {{ color: var(--up); }}
.telegram-preview {{
  margin: 0; padding: 12px 14px; background: var(--chip);
  border: 1px solid var(--line); border-radius: 2px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 13px; white-space: pre-wrap; overflow-x: auto;
}}
.telegram-send {{ margin: 14px 0 8px; }}
.telegram-send button {{
  font: inherit; font-weight: 600; padding: 8px 14px;
  border: 1px solid var(--line); background: var(--bg); cursor: pointer;
}}
.telegram-send button:hover {{ border-color: var(--ink); }}
.track-board {{
  width: 100%; border-collapse: collapse; font-size: 15px; line-height: 1.4;
  table-layout: fixed;
}}
.track-board th, .track-board td {{
  border-bottom: 1px solid var(--line); padding: 10px 8px; text-align: left;
  vertical-align: top; overflow-wrap: anywhere;
}}
.track-board th {{
  font-size: 13px; font-weight: 650; color: var(--ink-muted);
}}
.track-board form.follow-toggle {{ margin: 0; display: inline; }}
.track-board form.follow-toggle button {{
  font: inherit; font-size: 14px; font-weight: 650; color: var(--up);
  background: transparent; border: 0; padding: 0; cursor: pointer; text-decoration: underline;
}}
.schedule-strip {{
  display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: baseline;
  margin-left: auto; font-size: .9rem; font-variant-numeric: tabular-nums;
}}
.schedule-strip .slot {{ display: inline-flex; gap: 6px; align-items: baseline; }}
.schedule-strip .t {{ font-weight: 650; color: var(--ink); }}
.schedule-strip .s {{ color: var(--ink-muted); }}
.desk {{
  flex: 1; min-height: 0; height: 100%;
  display: grid; grid-template-columns: 232px 1fr;
}}
aside.runs-pane {{
  border-right: 1px solid var(--line); overflow: auto; background: var(--chip);
  padding: 14px 10px 24px;
}}
aside.runs-pane h2 {{
  font-size: 14px; letter-spacing: 0; text-transform: none;
  color: var(--ink); margin: 0 8px 8px; font-weight: 650;
}}
.runs {{ display: grid; gap: 2px; }}
a.day {{
  display: block; margin: 14px 8px 4px; font-size: 13px; font-weight: 650;
  letter-spacing: 0; text-transform: none; color: var(--ink-muted); text-decoration: none;
}}
a.day.active {{ color: var(--ink); }}
a.run {{
  display: grid; gap: 2px; text-decoration: none; color: inherit;
  padding: 8px 10px; background: transparent; border: 0;
  border-left: 2px solid transparent; border-radius: 0;
}}
a.run:hover {{ background: var(--card); }}
a.run.active {{ border-left-color: var(--ink); background: var(--card); }}
a.run .when {{ font-variant-numeric: tabular-nums; font-weight: 650; font-size: 14px; }}
a.run .mix {{ font-size: 13px; color: var(--ink-muted); line-height: 1.4; }}
a.run .meta {{ font-size: 12px; color: var(--ink-muted); }}
.frame {{
  min-width: 0; min-height: 0; height: 100%;
  background: var(--bg); display: flex; flex-direction: column;
}}
/* Fill the pane. Bare iframe default height is 150px — that clips Chrome embeds. */
iframe {{
  flex: 1 1 auto; width: 100%; min-height: 0; height: 100%;
  border: 0; display: block; background: var(--bg);
}}
.desk-main {{
  flex: 1; min-height: 0; overflow: auto; padding: 18px 22px 48px; background: var(--bg);
}}
.desk-main.desk-embed {{
  display: flex; flex-direction: column; overflow: hidden;
  padding: 8px 8px 0; min-height: 0; height: 100%;
}}
.desk-main.desk-embed .desk-back {{ flex: 0 0 auto; margin: 0 0 6px; }}
.desk-main.desk-embed iframe {{
  flex: 1 1 auto; min-height: 0; height: auto; width: 100%;
}}
.desk-overview {{
  display: flex; flex-wrap: wrap; gap: 8px 22px; align-items: baseline;
  margin: 0 0 16px; padding: 0 0 12px; border: 0;
  border-bottom: 1px solid var(--line); border-radius: 0; background: transparent;
}}
.desk-overview .ov-stat .k {{
  font-size: 14px; text-transform: none; letter-spacing: 0; color: var(--ink-muted);
}}
.desk-overview .ov-stat .v {{
  font-family: var(--font-num); font-size: 1.35rem; font-weight: 650; margin-left: 6px;
}}
.desk-overview .ov-massive {{ font-size: 14px; color: var(--ink-muted); margin-left: auto; }}
.desk-board {{
  width: 100%; border-collapse: collapse; border-spacing: 0;
  font-size: 15px; line-height: 1.45; table-layout: fixed;
}}
.desk-board th, .desk-board td {{
  border-bottom: 1px solid var(--line); padding: 10px 8px; text-align: left;
  vertical-align: top; background: var(--bg); font-variant-numeric: tabular-nums;
}}
.desk-board th {{
  font-size: 13px; font-weight: 650; text-transform: none; letter-spacing: 0;
  color: var(--ink-muted); position: sticky; top: 0; z-index: 2;
}}
.desk-board th.num, .desk-board td.num {{ text-align: right; }}
.desk-board td.up {{ color: var(--up); }}
.desk-board td.down {{ color: var(--down); }}
.desk-board .t {{
  font-weight: 700; color: var(--ink); font-size: 15px; width: 22%; overflow: hidden;
}}
.desk-board td.setup {{
  font-size: 16px; line-height: 1.35; overflow-wrap: anywhere;
}}
.desk-board .usable,
.desk-board td.bias,
.desk-board td.action,
.desk-board td.gaps {{
  overflow-wrap: anywhere; font-variant-numeric: tabular-nums;
}}
.desk-board .why {{
  white-space: normal; line-height: 1.4; font-family: var(--font-ui);
  overflow-wrap: anywhere;
}}
.desk-board .kill-line {{
  color: var(--ink-muted); font-size: 13px; line-height: 1.35; margin-top: 6px;
  overflow-wrap: anywhere;
}}
.desk-board tr.desk-pick:hover td {{ background: var(--accent-soft); }}
.desk-board .mosaic-under {{
  display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 8px;
  font-weight: 400; font-size: 12px; line-height: 1.35; color: var(--ink-muted);
  max-width: 100%; overflow-x: clip;
}}
.desk-board .mosaic-under .chip {{
  display: inline; font-size: inherit; padding: 0; border: 0; border-radius: 0;
  background: transparent; margin: 0; max-width: 100%; overflow-wrap: anywhere;
}}
.desk-board .mosaic-under .chip .chip-k {{
  display: inline; font-weight: 650; color: var(--ink-muted); margin-right: 2px;
}}
@media (max-width: 820px) {{
  .desk-board th:nth-child(n+6), .desk-board td:nth-child(n+6) {{ display: none; }}
  .desk-board th:nth-child(2), .desk-board td:nth-child(2),
  .desk-board th:nth-child(5), .desk-board td:nth-child(5) {{ display: table-cell; }}
}}
.desk-board .chip.gap, .desk-detail .chip.gap {{ color: var(--gap); }}
.desk-detail .workspace-judgment .ticker-call {{
  font-family: var(--font-call); font-size: 2.15rem; font-weight: 650;
  line-height: 1.1; margin: 0; color: var(--ink);
}}
.desk-detail .workspace-judgment .verdict {{
  font-size: 14px; font-weight: 650; margin: 12px 0 0; color: var(--ink-muted);
}}
.desk-detail .workspace-judgment .decision.setup,
.desk-detail .workspace-judgment p.decision.setup {{
  font-family: var(--font-call); font-size: 1.45rem; line-height: 1.3;
  margin: 8px 0 12px; max-width: 40rem; color: var(--ink); list-style: none;
}}
.desk-detail .workspace-judgment .call-metrics {{
  font-family: var(--font-num); font-variant-numeric: tabular-nums;
  font-size: 1rem; margin: 0 0 8px; color: var(--ink); list-style: none;
}}
.desk-detail .workspace-judgment .call-metrics .m {{ margin-right: 14px; }}
.desk-detail .workspace-judgment .kill-line {{
  font-size: 15px; line-height: 1.45; margin: 0 0 12px; color: var(--down); font-weight: 600;
  max-width: 42rem; list-style: none;
}}
.desk-detail .workspace-judgment .kill-line.muted {{ color: var(--gap); font-weight: 400; }}
.desk-detail .expect {{ font-size: 17px; line-height: 1.5; max-width: 42rem; margin: 12px 0 4px; }}
.desk-detail h2 {{
  font-size: 16px; font-weight: 650; letter-spacing: 0; text-transform: none;
  color: var(--ink); margin: 0 0 10px;
}}
.desk-detail section {{ margin: 0 0 28px; }}
.desk-detail .massive .tape {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px 18px; }}
.desk-detail .workspace-call,
.desk-detail .workspace-judgment,
.desk-detail .workspace-why,
.desk-detail .workspace-watch,
.desk-detail .workspace-gaps,
.desk-detail .workspace-mosaic,
.desk-detail .workspace-scenarios,
.desk-detail .workspace-suggestions,
.desk-detail .sentiment,
.desk-detail .gaps {{
  margin: 0 0 28px; padding-bottom: 8px; border-bottom: 1px solid var(--line);
}}
.desk-detail .workspace-call ul {{
  margin: 0; padding-left: 0; list-style: none;
}}
.desk-detail .workspace-why ul,
.desk-detail .workspace-watch ul,
.desk-detail .workspace-gaps ul,
.desk-detail .mosaic-bullets {{
  margin: 0; padding-left: 1.15rem;
}}
/* Kill already leads the Call block; keep Watch heading, quiet the repeat. */
.desk-detail .workspace-watch .kill-line {{
  color: var(--ink-muted); font-weight: 400;
}}
.desk-detail .mosaic-row {{
  display: grid; grid-template-columns: repeat(auto-fill, minmax(148px, 1fr));
  gap: 14px 18px; margin: 0 0 16px;
}}
.desk-detail .chip {{
  display: block; font-size: 15px; padding: 0 0 8px; margin: 0;
  border: 0; border-bottom: 1px solid var(--line); border-radius: 0; background: transparent;
}}
.desk-detail .chip .chip-k {{
  display: block; color: var(--ink-muted); font-size: 13px; font-weight: 650;
  text-transform: none; letter-spacing: 0; margin-bottom: 2px;
}}
.desk-detail .scenario-path {{ margin: 0 0 14px; max-width: 36rem; }}
.desk-detail .scenario-label {{ font-size: 15px; margin: 0 0 6px; }}
.desk-detail .scenario-bar {{
  height: 4px; max-width: 100%; background: var(--ink3); border-radius: 0;
}}
.desk-detail .scenario-bar.up {{ background: var(--up); }}
.desk-detail .scenario-bar.down {{ background: var(--down); }}
.desk-detail .scenario-bar.flat {{ background: var(--ink3); }}
.desk-detail .scenario-gates {{ display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 0 0 12px; }}
.desk-detail .gate-mark {{
  font-size: 14px; padding: 0; border: 0; border-radius: 0; color: var(--ink);
}}
.desk-detail .gate {{ font-size: 15px; line-height: 1.45; margin: 3px 0; }}
.desk-detail li {{ margin: 5px 0; line-height: 1.45; }}
.desk-detail .workspace-suggestions ul {{ margin: 0; padding-left: 1.15rem; }}
.desk-back {{ margin: 0 0 14px; font-size: 14px; }}
.desk-back a, a.full-card, .desk-detail a {{ color: var(--up); }}
.report-ask {{
  margin: 18px 0 0; padding: 14px 0 0; border-top: 1px solid var(--line); max-width: 46rem;
}}
.report-ask-title {{ font-size: 15px; font-weight: 650; margin: 0 0 8px; }}
.report-ask-label {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }}
.report-ask-form {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-start; }}
.report-ask-q {{
  flex: 1 1 16rem; min-height: 2.6rem; font: inherit; font-size: 15px;
  padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius);
  background: var(--card); color: var(--ink); resize: vertical;
}}
.report-ask-go {{
  font: inherit; font-size: 14px; font-weight: 650; padding: 8px 14px;
  border: 1px solid var(--line); border-radius: var(--radius);
  background: var(--bg); color: var(--ink); cursor: pointer;
}}
.report-ask-go:hover {{ border-color: var(--ink); }}
.report-ask-out {{
  margin: 10px 0 0; font-size: 15px; line-height: 1.45; color: var(--ink);
  white-space: pre-wrap; overflow-wrap: anywhere;
}}

.desk-detail .related {{
  display: flex; flex-wrap: wrap; gap: 8px 14px; margin: 10px 0 0;
  font-size: 13px; align-items: baseline;
}}
.desk-detail .related a {{ font-weight: 600; text-decoration: none; }}
.desk-detail .related a:hover {{ text-decoration: underline; }}
.desk-detail .workspace-mosaic a {{ font-weight: 650; }}
.empty {{
  margin: 32px 0; padding: 0; text-align: left; color: var(--ink-muted); max-width: 32rem;
  font-size: 16px; line-height: 1.5;
}}
.empty code {{ background: var(--chip); padding: 2px 6px; border-radius: var(--radius); }}
@media (max-width: 820px) {{
  body {{ overflow: auto; }}
  .desk {{ grid-template-columns: 1fr; grid-template-rows: auto 1fr; height: auto; min-height: calc(100vh - 52px); }}
  aside.runs-pane {{
    border-right: 0; border-bottom: 1px solid var(--line);
    max-height: 28vh; padding-bottom: 12px;
  }}
  .frame {{ min-height: 62vh; }}
  iframe {{ min-height: 62vh; }}
}}
</style>
</head>
<body>
<header>
  <h1 class="brand">Trade <span>Researcher</span></h1>
  <div class="meta">{header_meta}</div>
  {schedule_strip}
</header>
{tabs}
{body_main}
</body>
</html>
"""


def _escape(text: str) -> str:
    return html.escape(str(text), quote=True)


class DashboardHandler(BaseHTTPRequestHandler):
    root: Path = Path()
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT

    def log_message(self, fmt: str, *args) -> None:
        # Quiet by default; noise belongs in the trade-researcher CLI, not every asset hit.
        if setting("DASHBOARD_VERBOSE") or os.environ.get("DATALISH_VERBOSE"):
            super().log_message(fmt, *args)

    def do_POST(self) -> None:  # noqa: N802
        """Follow/unfollow and Telegram send — POST only (never mutate/send on GET)."""
        """Follow/unfollow marks, or report-ask — POST only (never mutate on GET)."""
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/report-ask":
            self._report_ask()
            return
        if path not in _SHELL_PATHS:
            self._send(404, "text/plain; charset=utf-8", b"Not found")
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(max(0, min(length, 4096))).decode("utf-8", errors="replace")
        form = parse_qs(raw)
        action = (form.get("action") or [""])[0]
        key = (form.get("key") or [""])[0]
        run = (form.get("run") or [""])[0]
        from trade_researcher.desk import track as track_mod

        if action == "telegram_send":
            from trade_researcher.desk import telegram as tg

            result = telegram_send_run(self.root, run or None)
            loc = f"{path}?tab=telegram&tg={tg.notice_code(result)}"
            if run and parse_run_stamp(run) is not None:
                loc += f"&run={quote(run, safe='')}"
        else:
            if action == "follow" and key:
                track_mod.set_followed(str(self.root), key, followed=True)
            elif action == "unfollow" and key:
                track_mod.set_followed(str(self.root), key, followed=False)
            loc = f"{path}?tab=track"
        self.send_response(303)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _report_ask(self) -> None:
        """Answer a question about the open run/ticker from local report files."""
        from trade_researcher.desk import report_ask

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(max(0, min(length, 8192))).decode("utf-8", errors="replace")
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        run_id = ticker = question = ""
        if ctype == "application/json":
            try:
                payload = json.loads(raw or "{}")
            except json.JSONDecodeError:
                payload = {}
            if isinstance(payload, dict):
                run_id = str(payload.get("run") or "")
                ticker = str(payload.get("ticker") or "")
                question = str(payload.get("question") or "")
        else:
            form = parse_qs(raw)
            run_id = (form.get("run") or [""])[0]
            ticker = (form.get("ticker") or [""])[0]
            question = (form.get("question") or [""])[0]
        try:
            out = report_ask.ask(
                root=self.root, run_id=run_id, ticker=ticker, question=question)
            body = {
                "answer": out["answer"],
                "answer_html": report_ask.escape_answer(out["answer"]),
            }
            self._send(200, "application/json; charset=utf-8",
                       json.dumps(body).encode("utf-8"))
        except report_ask.AskError as exc:
            self._send(
                exc.status, "application/json; charset=utf-8",
                json.dumps({"error": exc.message, "code": exc.code}).encode("utf-8"),
            )
        except Exception as exc:  # noqa: BLE001 — keep the desk up on unexpected ask failures
            self._send(
                502, "application/json; charset=utf-8",
                json.dumps({"error": f"Ask failed: {exc}", "code": "ask_failed"}).encode("utf-8"),
            )

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in _SHELL_PATHS:
            runs = list_runs(self.root)
            qs = parse_qs(parsed.query)
            selected = (qs.get("run") or [None])[0]
            day = (qs.get("day") or [None])[0]
            selected_slot = (qs.get("slot") or [None])[0]
            ticker = (qs.get("ticker") or [None])[0]
            tab = (qs.get("tab") or [None])[0]
            tg_flag = (qs.get("tg") or [None])[0]
            from trade_researcher.desk import telegram as tg

            notice = tg.notice_text(tg_flag)
            if path.rstrip("/") == DETAIL_PATH:
                tab = "detail"
            from trade_researcher.desk.schedule import load_slots
            slots = load_slots(str(self.root))
            body = _shell(runs, selected, host=self.host, port=self.port, day=day, slots=slots,
                          selected_slot=selected_slot, root=self.root, ticker=ticker,
                          tab=tab, notice=notice).encode("utf-8")
            self._send(200, "text/html; charset=utf-8", body)
            return

        if path == "/api/runs":
            body = json.dumps(list_runs(self.root), indent=2).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)
            return

        if path.startswith("/run/"):
            qs = parse_qs(parsed.query)
            embed = (qs.get("embed") or [""])[0] == "1"
            self._serve_run(path[len("/run/"):], embed=embed)
            return

        self._send(404, "text/plain; charset=utf-8", b"Not found")

    def _run_folder(self, run_id: str) -> Path | None:
        return run_folder(self.root, run_id)

    def _serve_run(self, rest: str, *, embed: bool = False) -> None:
        parts = [p for p in rest.split("/") if p and p not in (".", "..")]
        if not parts or parse_run_stamp(parts[0]) is None:
            self._send(404, "text/plain; charset=utf-8", b"Unknown run")
            return
        run_id, *tail = parts
        folder = self._run_folder(run_id)
        if folder is None:
            self._send(404, "text/plain; charset=utf-8", b"Run not found")
            return
        if not tail:
            target = folder / "report.html"
        elif len(tail) != 1 or ".." in tail[0] or not _SAFE_RUN_FILE_NAME.fullmatch(tail[0]):
            # Same basename + suffix rules as Full detail listing — no nested paths.
            self._send(404, "text/plain; charset=utf-8", b"File not found")
            return
        else:
            target = (folder / tail[0]).resolve()
            try:
                target.relative_to(folder.resolve())
            except ValueError:
                self._send(403, "text/plain; charset=utf-8", b"Forbidden")
                return
        if not target.is_file():
            self._send(404, "text/plain; charset=utf-8", b"File not found")
            return
        data = target.read_bytes()
        mime = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if target.suffix.lower() in (".html", ".htm", ".md", ".json", ".txt", ".csv"):
            mime = {"html": "text/html; charset=utf-8", "htm": "text/html; charset=utf-8",
                    "md": "text/markdown; charset=utf-8", "json": "application/json; charset=utf-8",
                    "txt": "text/plain; charset=utf-8", "csv": "text/csv; charset=utf-8"
                    }.get(target.suffix.lower().lstrip("."), mime)
        if embed and target.suffix.lower() in (".html", ".htm"):
            from trade_researcher.desk.html_report import apply_embed_layout

            data = apply_embed_layout(data.decode("utf-8", errors="replace")).encode("utf-8")
        self._send(200, mime, data)

    def _send(self, code: int, content_type: str, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, results_dir: str | None = None,
          open_browser: bool = True) -> None:
    root = reports_root(results_dir)
    DashboardHandler.root = root
    DashboardHandler.host = host
    DashboardHandler.port = port
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    url = home_url(host, port)
    print(f"Trade Researcher · {url}")
    print(f"Reports from {root}")
    print("Press Ctrl+C to stop.")
    if open_browser and not setting("NO_BROWSER"):
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="trade-researcher",
        description="Trade Researcher — localhost report dashboard (datalish is an alias)",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"bind address (default {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port (default {DEFAULT_PORT})")
    parser.add_argument("--results-dir", default=None, help="override CATALYST_RESULTS_DIR")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port, results_dir=args.results_dir, open_browser=not args.no_open)


if __name__ == "__main__":
    main()
