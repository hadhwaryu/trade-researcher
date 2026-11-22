"""Localhost dashboard for Catalyst Desk reports.

Serves ``http://127.0.0.1:8787/catalyst-desk`` (default): two-pane desk chrome —
runs on the left, the signal board (from ``desk.json``) or detail pane on the
right; full card via ``report.html``. No extra packages — stdlib ``http.server``
only. The ``datalish`` console script is a thin alias.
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

from catalyst_desk.default_config import build_default_config
from catalyst_desk.desk.desk_css import SHARED_ROOT, TYPE_BASE
from catalyst_desk.desk.report import iter_run_dirs, parse_run_stamp
from catalyst_desk.desk.schedule import MT as _SCHEDULE_MT, SLOTS as _SCHEDULE_SLOTS

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787
DASHBOARD_PATH = "/catalyst-desk"
_MT = ZoneInfo("America/Denver")
_SHELL_PATHS = frozenset({
    "/", "/datalish", "/datalish/",
    DASHBOARD_PATH, f"{DASHBOARD_PATH}/",
})
_PILL_RE = re.compile(
    r'class="pill[^"]*"[^>]*>('
    r'Up · Setup|Down · Setup|Up · Wait|Down · Wait|Mixed · Wait|'
    r'Up · Crowded|Down · Crowded|Up · No edge|Down · No edge|Flat · No edge|'
    r'Bullish setup|Bearish setup|Wait for confirmation|No edge'
    r')</',
)
_SETUP_SHORT = {
    "Up · Setup": "Up·Setup",
    "Down · Setup": "Down·Setup",
    "Up · Wait": "Up·Wait",
    "Down · Wait": "Down·Wait",
    "Mixed · Wait": "Mixed·Wait",
    "Up · Crowded": "Up·Crowded",
    "Down · Crowded": "Down·Crowded",
    "Up · No edge": "Up·No edge",
    "Down · No edge": "Down·No edge",
    "Flat · No edge": "No edge",
    # Legacy
    "Bullish setup": "Bullish",
    "Bearish setup": "Bearish",
    "Wait for confirmation": "Wait",
    "No edge": "No edge",
}


def reports_root(results_dir: str | None = None) -> Path:
    root = Path(results_dir or build_default_config()["results_dir"]) / "catalyst"
    root.mkdir(parents=True, exist_ok=True)
    return root


def home_url(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> str:
    return f"http://{host}:{port}{DASHBOARD_PATH}"


def _quote_run(run_id: str) -> str:
    """Percent-encode a run folder name for a query value or a ``/run/`` path."""
    return quote(run_id, safe="")


def human_when(run_id: str) -> str:
    """Run folder (legacy ``YYYY-MM-DD_HHMMSS`` or ``November 21, 2026 NVDA 7.23.36 PM``) → ``21 Nov · 7:23 PM MST``."""
    parsed = parse_run_stamp(run_id)
    if not parsed:
        return run_id
    as_of, clock = parsed
    try:
        when = datetime.strptime(f"{as_of}{clock}", "%Y-%m-%d%H%M%S").replace(tzinfo=_MT)
    except ValueError:
        return run_id
    hour = when.strftime("%I").lstrip("0") or "12"
    return f"{when.day} {when.strftime('%b')} · {hour}:{when.strftime('%M %p')} {when.tzname()}"


def setup_mix_label(counts: dict[str, int]) -> str:
    """Compact mix for an archive row, e.g. ``3 Up·Setup · 2 Up·Wait · 1 No edge``."""
    order = (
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
    return " · ".join(bits)


def _setups_from_payload(payload) -> dict[str, int]:
    if not isinstance(payload, list):
        return {}
    counts: Counter[str] = Counter()
    for row in payload:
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
    for folder in iter_run_dirs(root):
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
                if isinstance(payload, list) and payload:
                    tickers = [r.get("ticker") or "?" for r in payload if isinstance(r, dict)]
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


def _main_pane(root: Path | None, chosen: str | None, ticker: str | None) -> str:
    """Signal board / detail from desk.json, or report iframe when desk.json is missing."""
    if not chosen:
        return (
            '<div class="empty">No reports yet. Run <code>catalyst NVDA</code> for named '
            "tickers, or <code>catalyst</code> to scan what’s in play, then refresh this page.</div>"
        )
    desk = None
    if root is not None:
        from catalyst_desk.desk import desk_home
        desk = desk_home.load_desk(Path(root) / chosen)
    if not desk:
        return f'<iframe title="Catalyst report" src="/run/{_quote_run(chosen)}/report.html"></iframe>'
    from catalyst_desk.desk import desk_home
    if ticker:
        detail = desk_home.render_detail(desk, ticker, run_id=chosen)
        back = f'<p class="desk-back"><a href="{DASHBOARD_PATH}?run={_quote_run(chosen)}">← Board</a></p>'
        return f'<div class="desk-main">{back}{detail}</div>'
    board = desk_home.render_board(desk, run_id=chosen, board_path=DASHBOARD_PATH)
    script = (
        "<script>(function(){document.querySelectorAll('tr.desk-pick[data-href]').forEach("
        "function(row){row.style.cursor='pointer';row.addEventListener('click',function(){"
        "location.href=row.getAttribute('data-href');});});})();</script>"
    )
    return f'<div class="desk-main">{board}{script}</div>'


def _shell(runs: list[dict], selected: str | None, *, host: str, port: int,
           day: str | None = None, slots: list[dict] | None = None,
           selected_slot: str | None = None, root: Path | None = None,
           ticker: str | None = None, today: str | None = None) -> str:
    del host, port  # URL lives in the address bar; keep the header human.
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
            f'<a class="day{active}" href="{DASHBOARD_PATH}?day={when}">{_escape(when)}</a>'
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
                when_label = f"{item['label']} · {names}" if names and mix else item["label"]
                n = len(item["tickers"])
                rows.append(
                    f'<a class="run{on}" href="{DASHBOARD_PATH}?run={_quote_run(item["id"])}" '
                    f'title="{_escape(item["id"])}">'
                    f'<span class="when">{_escape(when_label)}</span>'
                    f'<span class="mix">{_escape(sub)}</span>'
                    f'<span class="meta">{n} ticker{"s" if n != 1 else ""}</span></a>'
                )
            else:
                stamp = f'{item["date"]}T{item["slot"]}'
                word = "missed" if item["status"] == "missed" else "failed"
                rows.append(
                    f'<a class="run missed" href="{DASHBOARD_PATH}?slot={_escape(stamp)}">'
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
        latest_bit = " · latest" if latest and chosen == latest["id"] else ""
        mix = setup_mix_label(chosen_row.get("setups") or {})
        header_meta = (
            f'{_escape(chosen_row["label"])} · {n} ticker{"s" if n != 1 else ""}'
            f'{latest_bit}'
            + (f' · {_escape(mix)}' if mix else "")
        )
    else:
        header_meta = "No report selected"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Catalyst Desk</title>
<style>
{SHARED_ROOT}
{TYPE_BASE}
html, body {{ height: 100%; }}
body {{
  display: flex; flex-direction: column; overflow: hidden;
}}
header {{
  flex: 0 0 auto; padding: 12px 18px; display: flex; flex-wrap: wrap; gap: 8px 18px;
  align-items: baseline; border-bottom: 1px solid var(--line);
  background: var(--bg);
}}
header .brand {{
  font-size: 1.35rem; font-weight: 700; letter-spacing: -.02em; margin: 0; color: var(--brand);
}}
header .brand span {{ color: var(--brand); }}
header .meta {{ color: var(--ink-muted); font-size: .92rem; }}
.schedule-strip {{
  display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: baseline;
  margin-left: auto; font-size: .78rem; font-variant-numeric: tabular-nums;
}}
.schedule-strip .slot {{ display: inline-flex; gap: 6px; align-items: baseline; }}
.schedule-strip .t {{ font-weight: 650; color: var(--ink); }}
.schedule-strip .s {{ color: var(--ink-muted); }}
.desk {{
  flex: 1; min-height: 0; display: grid; grid-template-columns: 196px 1fr;
}}
aside.runs-pane {{
  border-right: 1px solid var(--line); overflow: auto; background: var(--chip);
  padding: 8px 6px 16px;
}}
aside.runs-pane h2 {{
  font-size: .68rem; letter-spacing: .06em; text-transform: uppercase;
  color: var(--ink-muted); margin: 2px 6px 6px; font-weight: 600;
}}
.runs {{ display: grid; gap: 4px; }}
a.day {{
  display: block; margin: 8px 6px 2px; font-size: .72rem; font-weight: 700;
  letter-spacing: .04em; text-transform: uppercase; color: var(--ink-muted); text-decoration: none;
}}
a.day.active {{ color: var(--ink); }}
a.run {{
  display: grid; gap: 1px; text-decoration: none; color: inherit;
  padding: 6px 8px; background: var(--card); border: 1px solid var(--line);
  border-radius: var(--radius);
}}
a.run:hover {{ border-color: var(--up); background: var(--card); }}
a.run.active {{ border-color: var(--up); background: var(--accent-soft); }}
a.run .when {{ font-variant-numeric: tabular-nums; font-weight: 650; font-size: .78rem; }}
a.run .mix {{ font-size: .7rem; color: var(--ink-muted); line-height: 1.3; }}
a.run .meta {{ font-size: .65rem; color: var(--ink3); }}
.frame {{
  min-width: 0; min-height: 0; background: var(--bg); display: flex; flex-direction: column;
}}
iframe {{ flex: 1; width: 100%; border: 0; display: block; background: var(--bg); }}
.desk-main {{
  flex: 1; min-height: 0; overflow: auto; padding: 12px 16px 24px; background: var(--bg);
}}
.desk-overview {{
  display: flex; flex-wrap: wrap; gap: 12px 20px; align-items: baseline;
  margin: 0 0 14px; padding: 10px 12px; border: 1px solid var(--line);
  border-radius: var(--radius); background: var(--chip);
}}
.desk-overview .ov-stat .k {{
  font-size: .68rem; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-muted);
}}
.desk-overview .ov-stat .v {{ font-size: 1.25rem; font-weight: 700; margin-left: 6px; }}
.desk-overview .ov-massive {{ font-size: .85rem; color: var(--ink-muted); margin-left: auto; }}
.desk-board {{ width: 100%; border-collapse: collapse; font-size: .82rem; }}
.desk-board th, .desk-board td {{
  border-bottom: 1px solid var(--line); padding: 6px 8px; text-align: left;
  vertical-align: top; font-variant-numeric: tabular-nums;
}}
.desk-board th {{ font-size: .68rem; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-muted); }}
.desk-board .t {{ font-weight: 700; color: var(--ink); }}
.desk-board .why {{ max-width: 18rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.desk-board tr.desk-pick:hover {{ background: var(--accent-soft); }}
.desk-board .mosaic {{ white-space: nowrap; }}
.desk-board .chip, .desk-detail .chip {{
  display: inline-block; font-size: .72rem; padding: 2px 6px; border-radius: var(--radius);
  border: 1px solid var(--line); background: var(--card); margin: 0 2px 2px 0;
}}
.desk-board .chip .chip-k, .desk-detail .chip .chip-k {{
  color: var(--ink-muted); font-size: .62rem; text-transform: uppercase;
}}
.desk-board .chip.gap, .desk-detail .chip.gap {{
  color: var(--gap); background: transparent; border-color: transparent;
}}
.desk-detail .workspace-judgment .ticker-call {{
  font-family: var(--font-call); font-size: 1.5rem; font-weight: 700; margin: 0 0 4px; color: var(--ink);
}}
.desk-detail .workspace-judgment .call-metrics {{
  font-size: .88rem; margin: 8px 0; color: var(--ink);
}}
.desk-detail .workspace-judgment .kill-line {{
  font-size: .85rem; margin: 0 0 10px; color: var(--down); font-weight: 600;
}}
.desk-detail .workspace-judgment .kill-line.muted {{ color: var(--gap); font-weight: 400; }}
.desk-detail .verdict {{ font-size: 1.6rem; font-weight: 700; margin: 0 0 4px; }}
.desk-detail .massive .tape {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }}
.desk-detail .workspace-judgment,
.desk-detail .workspace-mosaic,
.desk-detail .workspace-scenarios,
.desk-detail .workspace-suggestions {{
  margin: 0 0 16px; padding-bottom: 12px; border-bottom: 1px solid var(--line);
}}
.desk-detail .mosaic-row {{ display: flex; flex-wrap: wrap; gap: 4px; margin: 0 0 10px; }}
.desk-detail .scenario-path {{ margin: 0 0 10px; }}
.desk-detail .scenario-label {{ font-size: .85rem; margin: 0 0 4px; }}
.desk-detail .scenario-bar {{
  height: 8px; max-width: 100%; background: var(--up); border-radius: var(--radius);
}}
.desk-detail .scenario-gates {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px; }}
.desk-detail .gate-mark {{
  font-size: .75rem; padding: 2px 8px; border: 1px solid var(--line); border-radius: var(--radius);
}}
.desk-detail .workspace-suggestions ul {{ margin: 0; padding-left: 1.1rem; }}
.desk-back {{ margin: 0 0 12px; }}
.desk-back a, a.full-card {{ color: var(--up); }}
.empty {{
  margin: auto; padding: 48px 24px; text-align: center; color: var(--ink-muted); max-width: 28rem;
}}
.empty code {{ background: var(--chip); padding: 2px 6px; border-radius: var(--radius); }}
@media (max-width: 820px) {{
  body {{ overflow: auto; }}
  .desk {{ grid-template-columns: 1fr; grid-template-rows: auto 1fr; height: auto; min-height: calc(100vh - 52px); }}
  aside.runs-pane {{
    border-right: 0; border-bottom: 1px solid var(--line);
    max-height: 38vh; padding-bottom: 12px;
  }}
  .frame {{ min-height: 62vh; }}
  iframe {{ min-height: 62vh; }}
}}
</style>
</head>
<body>
<header>
  <h1 class="brand">Catalyst <span>Desk</span></h1>
  <div class="meta">{header_meta}</div>
  {schedule_strip}
</header>
<div class="desk">
  <aside class="runs-pane">
    <h2>Runs</h2>
    <div class="runs">
      {"".join(rows) if rows else '<p class="empty" style="padding:12px 8px">No saved reports yet.</p>'}
    </div>
  </aside>
  <div class="frame">{iframe}</div>
</div>
</body>
</html>
"""


def _escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


class DashboardHandler(BaseHTTPRequestHandler):
    root: Path = Path()
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT

    def log_message(self, fmt: str, *args) -> None:
        # Quiet by default; noise belongs in the catalyst CLI, not every asset hit.
        if os.environ.get("CATALYST_DASHBOARD_VERBOSE") or os.environ.get("DATALISH_VERBOSE"):
            super().log_message(fmt, *args)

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
            from catalyst_desk.desk.schedule import load_slots
            slots = load_slots(str(self.root.parent))
            body = _shell(runs, selected, host=self.host, port=self.port, day=day, slots=slots,
                          selected_slot=selected_slot, root=self.root, ticker=ticker).encode("utf-8")
            self._send(200, "text/html; charset=utf-8", body)
            return

        if path == "/api/runs":
            body = json.dumps(list_runs(self.root), indent=2).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)
            return

        if path.startswith("/run/"):
            self._serve_run(path[len("/run/"):])
            return

        self._send(404, "text/plain; charset=utf-8", b"Not found")

    def _serve_run(self, rest: str) -> None:
        parts = [p for p in rest.split("/") if p and p not in (".", "..")]
        if not parts or parse_run_stamp(parts[0]) is None:
            self._send(404, "text/plain; charset=utf-8", b"Unknown run")
            return
        run_id, *tail = parts
        folder = (self.root / run_id).resolve()
        try:
            folder.relative_to(self.root.resolve())
        except ValueError:
            self._send(403, "text/plain; charset=utf-8", b"Forbidden")
            return
        if not folder.is_dir():
            self._send(404, "text/plain; charset=utf-8", b"Run not found")
            return
        if not tail:
            target = folder / "report.html"
        else:
            target = (folder.joinpath(*tail)).resolve()
            try:
                target.relative_to(folder)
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
    print(f"Catalyst Desk · {url}")
    print(f"Reports from {root}")
    print("Press Ctrl+C to stop.")
    if open_browser and not os.environ.get("CATALYST_NO_BROWSER"):
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="catalyst-desk",
        description="Catalyst Desk — localhost report dashboard (datalish is an alias)",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"bind address (default {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port (default {DEFAULT_PORT})")
    parser.add_argument("--results-dir", default=None, help="override CATALYST_RESULTS_DIR")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser tab")
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port, results_dir=args.results_dir, open_browser=not args.no_open)


if __name__ == "__main__":
    main()
