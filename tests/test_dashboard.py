"""Catalyst Desk localhost dashboard: listing runs and serving the latest report."""

from __future__ import annotations

import json
import re
from pathlib import Path

from trade_researcher.desk import dashboard


def _run(root: Path, name: str, tickers: list[str], *, with_report: bool = True,
         setups: list[str] | None = None) -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    payload = []
    for i, t in enumerate(tickers):
        row = {"ticker": t}
        if setups and i < len(setups):
            row["setup"] = setups[i]
        payload.append(row)
    (folder / "run.json").write_text(json.dumps(payload), encoding="utf-8")
    if with_report:
        pills = "".join(
            f'<span class="pill up">{s}</span>' for s in (setups or [])
        )
        (folder / "report.html").write_text(
            f"<html><body>{name}{pills}</body></html>", encoding="utf-8")
    for t in tickers:
        (folder / f"{t}.md").write_text(f"# {t}\n", encoding="utf-8")
    return folder


def test_list_runs_newest_first(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-10-07_100000", ["AAPL", "MSFT"],
         setups=["Bullish setup", "Wait for confirmation"])
    _run(root, "2026-10-07_174511", ["NVDA", "META", "AMZN"],
         setups=["Bullish setup", "Bullish setup", "No edge"])
    _run(root, "2026-10-06_120000", ["TSLA"], with_report=False)
    (root / "notes.txt").write_text("ignore", encoding="utf-8")

    runs = dashboard.list_runs(root)
    assert [r["id"] for r in runs] == ["2026-10-07_174511", "2026-10-07_100000", "2026-10-06_120000"]
    assert runs[0]["tickers"] == ["NVDA", "META", "AMZN"]
    assert runs[0]["label"] == "7 Oct, 5:45 PM MDT"
    assert runs[0]["setups"] == {"Bullish setup": 2, "No edge": 1}
    assert runs[0]["has_report"] is True and runs[2]["has_report"] is False


def test_run_list_shows_distinct_times_for_same_day_runs(tmp_path):
    """R1: two runs on one day stay distinct by clock in the runs pane."""
    root = tmp_path / "reports"
    _run(root, "2026-10-07_100000", ["AAPL"], setups=["Bearish setup"])
    _run(root, "2026-10-07_174511", ["NVDA", "META"],
         setups=["Bullish setup", "Wait for confirmation"])
    runs = dashboard.list_runs(root)
    assert runs[0]["label"] == "7 Oct, 5:45 PM MDT"
    assert runs[1]["label"] == "7 Oct, 10:00 AM MDT"
    page = dashboard._shell(runs, None, host="127.0.0.1", port=8787)
    assert "7 Oct, 5:45 PM MDT" in page
    assert "7 Oct, 10:00 AM MDT" in page
    assert page.count('class="run') >= 2
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-07_174511"' in page
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-07_100000"' in page


def test_setup_mix_from_report_when_run_json_lacks_setup(tmp_path):
    root = tmp_path / "catalyst"
    folder = root / "2026-10-07_090000"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps([{"ticker": "AAA"}]), encoding="utf-8")
    (folder / "report.html").write_text(
        '<span class="pill up">Bullish setup</span>'
        '<span class="pill none">Wait for confirmation</span>',
        encoding="utf-8")
    (folder / "AAA.md").write_text("# AAA\n", encoding="utf-8")
    runs = dashboard.list_runs(root)
    assert runs[0]["setups"] == {"Bullish setup": 1, "Wait for confirmation": 1}
    assert dashboard.setup_mix_label(runs[0]["setups"]) == "1 Bullish, 1 Wait"


def test_dashboard_page_embeds_latest_and_lists_others(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-10-07_100000", ["AAPL"], setups=["Bearish setup"])
    _run(root, "2026-10-07_174511", ["NVDA", "META"],
         setups=["Bullish setup", "Wait for confirmation"])

    _run(root, "2026-10-06_120000", ["TSLA"], setups=["No edge"])
    page = dashboard._shell(dashboard.list_runs(root), None, host="127.0.0.1", port=8787)
    assert "Trade Researcher" in page
    assert "runs-pane" in page and 'class="desk"' in page
    assert "7 Oct, 5:45 PM MDT" in page
    assert '<span class="when">7 Oct, 5:45 PM MDT, NVDA, META</span>' in page
    assert "2 tickers, latest" in page
    assert "1 Bullish, 1 Wait" in page
    # Header shows the human label; folder ids only appear in links / iframe src.
    assert '<div class="meta">7 Oct, 5:45 PM MDT, 2 tickers, latest, 1 Bullish, 1 Wait</div>' in page
    assert page.index('class="day"') < page.index("2026-10-06")
    assert 'href="/dashboard?tab=runs&amp;day=2026-10-07"' in page
    assert page.index("2026-10-07") < page.index("2026-10-06")
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-07_174511"' in page
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-07_100000"' in page
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-06_120000"' not in page
    assert 'src="/run/2026-10-07_174511/report.html"' in page
    assert "localhost http://" not in page
    sixth = dashboard._shell(dashboard.list_runs(root), None, host="127.0.0.1", port=8787,
                             day="2026-10-06")
    assert 'href="/dashboard?tab=runs&amp;run=2026-10-06_120000"' in sixth
    assert 'src="/run/2026-10-06_120000/report.html"' in sixth

    older = dashboard._shell(dashboard.list_runs(root), "2026-10-07_100000",
                             host="127.0.0.1", port=8787)
    assert 'src="/run/2026-10-07_100000/report.html"' in older
    assert 'class="run active"' in older
    assert "1 Bearish" in older


def test_dashboard_without_reports_says_to_run_trade_researcher():
    page = dashboard._shell([], None, host="127.0.0.1", port=8787)
    assert "<code>trade-researcher NVDA</code>" in page
    assert "<code>trade-researcher</code>" in page
    assert "refresh" in page
    assert "<iframe" not in page
    assert "workers.dev" not in page


def test_today_schedule_strip_shows_three_denver_slots():
    slots = [
        {"date": "2026-11-21", "slot": "07:00", "status": "ran"},
        {"date": "2026-11-21", "slot": "09:00", "status": "missed"},
        {"date": "2026-11-21", "slot": "14:15", "status": "failed"},
    ]
    page = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, slots=slots, today="2026-11-21")
    assert 'class="schedule-strip"' in page
    assert "07:00" in page and "09:00" in page and "14:15" in page
    for label, status in (("07:00", "ran"), ("09:00", "missed"), ("14:15", "failed")):
        idx = page.index(label)
        window = page[idx:idx + 80]
        assert status in window, f"{label} should show {status} nearby: {window!r}"


def test_today_schedule_strip_pending_when_no_slot_row():
    page = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, slots=[], today="2026-11-21")
    assert 'class="schedule-strip"' in page
    for label in ("07:00", "09:00", "14:15"):
        idx = page.index(label)
        window = page[idx:idx + 80]
        assert "pending" in window, f"{label} should be pending: {window!r}"


def test_schedule_strip_ignores_unknown_status_as_pending():
    slots = [{"date": "2026-11-21", "slot": "07:00", "status": "<b>x</b>"}]
    page = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, slots=slots, today="2026-11-21")
    assert "<b>x</b>" not in page
    idx = page.index("07:00")
    assert "pending" in page[idx:idx + 80]


def test_a_missed_slot_says_missed_and_has_no_report(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-10-07_174511", ["NVDA"])
    slots = [{"date": "2026-10-07", "slot": "07:00", "status": "missed"}]
    page = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787,
        slots=slots, selected_slot="2026-10-07T07:00")
    assert "missed" in page
    assert "<iframe" not in page
    junk = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787,
        slots=slots, selected_slot="../etc/passwd")
    assert "passwd" not in junk
    assert 'src="/run/2026-10-07_174511/report.html"' in junk
    failed = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787,
        slots=[{"date": "2026-10-07", "slot": "09:00", "status": "failed"}],
        selected_slot="2026-10-07T09:00")
    assert "09:00 failed" in failed
    assert "09:00 missed" not in failed
    assert "<iframe" not in failed


def test_home_url():
    assert dashboard.home_url() == "http://127.0.0.1:8787/dashboard"


def test_remote_worker_board_is_parked_in_docs():
    root = Path(__file__).resolve().parents[1]
    for rel in (
        "docs/operations.md",
        "docs/features/remote-desk-board.md",
        "docs/backlog.md",
    ):
        text = (root / rel).read_text(encoding="utf-8").lower()
        assert "parked" in text, f"{rel} should note Worker board parked"
    assert (root / "worker" / "src").is_dir()


def test_human_when():
    assert dashboard.human_when("2026-10-07_174511") == "7 Oct, 5:45 PM MDT"
    # January is standard time.
    assert dashboard.human_when("2026-01-15_093000") == "15 Jan, 9:30 AM MST"
    assert dashboard.human_when("November 21, 2026 NVDA 7.23 PM") == "21 Nov, 7:23 PM MST"


def test_a_readable_folder_is_listed_and_its_link_is_encoded(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-11-21_100000", ["AAPL"])
    _run(root, "November 21, 2026 NVDA 7.23 PM", ["NVDA"])
    (root / "not-a-run").mkdir()
    runs = dashboard.list_runs(root)
    assert [r["id"] for r in runs] == [
        "November 21, 2026 NVDA 7.23 PM",
        "2026-11-21_100000",
    ]
    assert runs[0]["as_of"] == "2026-11-21"
    assert runs[0]["tickers"] == ["NVDA"]
    assert runs[0]["label"] == "21 Nov, 7:23 PM MST"
    page = dashboard._shell(runs, None, host="127.0.0.1", port=8787)
    assert 'href="/dashboard?tab=runs&amp;run=November%2021%2C%202026%20NVDA%207.23%20PM"' in page
    assert 'src="/run/November%2021%2C%202026%20NVDA%207.23%20PM/report.html"' in page
    assert "not-a-run" not in page


def _desk_json(folder: Path, tickers: list[str]) -> None:
    rows = []
    for i, t in enumerate(tickers, 1):
        rows.append({
            "rank": i, "ticker": t, "price": "$10.00", "today": "+1.0%",
            "decision": "Up / Setup (3/3)", "usable": "60% usable up",
            "why": f"{t} catalyst", "verdict": "Go", "action": "Setup", "bias": "Up",
            "target": "$11.00", "gates": [], "sentiment": 20, "sentiment_lean": "leans up",
            "board": [{"source": "News", "arrow": "↑", "detail": "tone", "has_data": True}],
            "gaps": [], "gap_count": 0, "has_gaps": False,
            "massive": {
                "available": True,
                "tone": {"kind": "support", "head": "leans up", "sub": ""},
                "shorts": {"kind": "mixed", "head": "—", "sub": ""},
                "peers": {"kind": "mixed", "head": "+0.0 pts", "sub": ""},
                "stories": [], "deals": [],
            },
            "rel_volume": "2.0x", "ret_5d": "+1.0%", "ret_20d": "+3.0%",
            "earnings": "2026-11-01", "trigger": "Massive movers", "watchlist": False,
            "massive_strip": {
                "session_range": "$9.00 – $10.50",
                "peers": [], "deals": [],
                "news_since_last_run": 0, "news_since_last_run_label": "no prior run",
            },
        })
    (folder / "desk.json").write_text(
        json.dumps({"as_of": folder.name[:10], "tickers": rows}), encoding="utf-8")


def test_desk_home_shows_signal_board_not_report_iframe(tmp_path):
    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["NVDA", "META"],
                  setups=["Up / Setup", "Up / Wait"])
    _desk_json(folder, ["NVDA", "META"])
    page = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787, root=root)
    assert 'class="desk-board"' in page
    assert "desk-overview" in page  # command board overview strip (R1/R2)
    assert "NVDA" in page and "META" in page
    assert 'src="/run/2026-10-07_174511/report.html"' not in page
    assert "<iframe" not in page
    # R11: stdlib HTML only — no SPA bundle paths.
    assert "react" not in page.lower()
    assert "/assets/" not in page
    assert "vite" not in page.lower()


def test_serving_desk_does_not_call_massive(tmp_path, monkeypatch):
    from trade_researcher.dataflows.sources import massive

    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])

    def boom(*_a, **_k):
        raise AssertionError("dashboard must not call Massive")

    monkeypatch.setattr(massive, "rail_from_dossier", boom)
    monkeypatch.setattr(massive, "get", boom)
    monkeypatch.setattr(massive, "calendar", boom)
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root)
    assert 'class="desk-board"' in page
    assert "NVDA" in page
    # Mosaic cues are workspace-only; board must still render without Massive I/O.
    assert "Rel vol" not in page
    workspace = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert "Rel vol" in workspace
    assert "2.0x" in workspace


def test_desk_home_falls_back_to_iframe_without_desk_json(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    page = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787, root=root)
    assert 'src="/run/2026-10-07_174511/report.html"' in page
    assert 'class="desk-board"' not in page


def test_detail_pane_shows_judgment_massive_board_gaps(tmp_path):
    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    payload = {
        "as_of": "2026-10-07",
        "tickers": [{
            "rank": 1, "ticker": "NVDA", "price": "$100.00", "today": "+2.0%",
            "decision": "Up / Setup (3/3)", "usable": "61% usable up",
            "why": "Chips <b>hot</b>", "verdict": "Go", "action": "Setup", "bias": "Up",
            "target": "$110.00",
            "gates": [{"name": "Chance", "mark": "✓", "detail": "ok"}],
            "sentiment": 22, "sentiment_lean": "leans up",
            "board": [{"source": "News", "arrow": "↑", "detail": "wire", "has_data": True}],
            "gaps": ["Reddit: timed out"], "gap_count": 1, "has_gaps": True,
            "massive": {
                "available": True,
                "tone": {"kind": "support", "head": "leans up", "sub": "skew"},
                "shorts": {"kind": "mixed", "head": "8%", "sub": ""},
                "peers": {"kind": "fight", "head": "-2.0 pts", "sub": "lagging"},
                "stories": [{"date": "2026-10-06", "publisher": "Reuters",
                             "title": "Deal <i>done</i>", "kind": "wire", "url": "", "tags": ["M&A"]}],
                "deals": [],
            },
            "rel_volume": "—", "ret_5d": "—", "ret_20d": "—",
            "earnings": "—", "trigger": "—", "watchlist": False,
            "massive_strip": {
                "session_range": "$95.00 – $102.00",
                "peers": [{"ticker": "AMD", "ret_5d_pct": 1.0}],
                "deals": [],
                "news_since_last_run": 0, "news_since_last_run_label": "no prior run",
            },
        }],
    }
    (folder / "desk.json").write_text(json.dumps(payload), encoding="utf-8")
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert 'class="desk-detail"' in page
    assert "usable 61%" in page
    assert "raw 61%" in page or "raw " in page
    assert "chance 61%" not in page
    assert "bias Up" in page and "action Setup" in page
    assert "Up / Setup" in page
    assert "Massive cues" in page or "Massive mosaic" in page
    assert "$95.00" in page
    assert "Session" in page
    assert "no prior run" in page or "News" in page
    assert "workspace-gaps" in page or "Gaps" in page
    assert "Reddit: timed out" in page
    assert "Chips &lt;b&gt;hot&lt;/b&gt;" in page
    assert "<b>hot</b>" not in page
    assert "Deal &lt;i&gt;done&lt;/i&gt;" in page


def test_detail_offers_full_card_link(tmp_path):
    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert 'href="/run/2026-10-07_174511/report.html#NVDA"' in page
    assert "Open full card" in page
    assert "← Board" in page


def test_detail_renders_gates(tmp_path):
    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    payload = {
        "as_of": "2026-10-07",
        "tickers": [{
            "rank": 1, "ticker": "NVDA", "price": "$1", "today": "—",
            "decision": "Up / Setup (3/3)", "usable": "61% usable up",
            "why": "", "verdict": "Go", "gates": [
                {"name": "Chance", "mark": "✓", "detail": "edge clear"},
            ],
            "sentiment": 0, "sentiment_lean": "mixed", "board": [],
            "gaps": [], "gap_count": 0, "has_gaps": False,
            "massive": {"available": False, "gap": "—"},
        }],
    }
    (folder / "desk.json").write_text(json.dumps(payload), encoding="utf-8")
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert "Chance" in page and "edge clear" in page


def test_board_row_href_encodes_plus_in_ticker(tmp_path):
    """`+` in a query value is a space unless percent-encoded."""
    from trade_researcher.desk import desk_home

    desk = {"tickers": [{
        "rank": 1, "ticker": "BRK+B", "price": "—", "today": "—",
        "decision": "Flat / No edge", "usable": "—", "why": "",
        "sentiment": 0, "sentiment_lean": "mixed",
        "gaps": [], "gap_count": 0, "has_gaps": False,
        "massive": {"available": False, "gap": "—"},
    }]}
    board = desk_home.render_board(
        desk, run_id="2026-10-07_174511", board_path="/dashboard")
    assert "ticker=BRK%2BB" in board
    assert "ticker=BRK+B" not in board

    root = tmp_path / "catalyst"
    folder = _run(root, "2026-10-07_174511", ["BRK+B"], setups=["Flat / No edge"])
    payload = {"as_of": "2026-10-07", "tickers": [desk["tickers"][0] | {
        "verdict": "No", "gates": [], "board": [], "target": "—",
    }]}
    (folder / "desk.json").write_text(json.dumps(payload), encoding="utf-8")
    from urllib.parse import parse_qs
    qs = parse_qs("run=2026-10-07_174511&ticker=BRK%2BB")
    page = dashboard._shell(
        dashboard.list_runs(root), qs["run"][0],
        host="127.0.0.1", port=8787, root=root, ticker=qs["ticker"][0])
    assert 'class="desk-detail"' in page
    assert 'data-ticker="BRK+B"' in page


def test_dashboard_serves_a_legacy_run_and_a_new_run(tmp_path):
    """The Trade Researcher page lists a new run and a run saved under catalyst/."""
    new = _run(tmp_path, "November 21, 2026 NVDA 8.00.00 PM", ["NVDA"])
    old = _run(tmp_path / "catalyst", "November 20, 2026 META 8.00.00 PM", ["META"])
    (new / "report.html").write_text("new-run", encoding="utf-8")
    (old / "report.html").write_text("old-run", encoding="utf-8")

    root = dashboard.reports_root(str(tmp_path))
    assert root == tmp_path

    ids = [row["id"] for row in dashboard.list_runs(root)]
    assert ids == [
        "November 21, 2026 NVDA 8.00.00 PM",
        "November 20, 2026 META 8.00.00 PM",
    ]

    handler = dashboard.DashboardHandler.__new__(dashboard.DashboardHandler)
    handler.root = root
    sent = {}
    handler._send = lambda code, content_type, body: sent.update(code=code, body=body)
    handler._serve_run("November 21, 2026 NVDA 8.00.00 PM/report.html")
    assert sent["code"] == 200
    assert sent["body"] == b"new-run"
    handler._serve_run("November 20, 2026 META 8.00.00 PM/report.html")
    assert sent["code"] == 200
    assert sent["body"] == b"old-run"


def test_legacy_run_opens_its_command_board(tmp_path):
    """A run still under catalyst/ keeps the desk.json board, not only the report iframe."""
    name = "November 20, 2026 META 8.00.00 PM"
    folder = _run(tmp_path / "catalyst", name, ["META"])
    (folder / "desk.json").write_text(
        json.dumps({"as_of": "2026-11-20", "tickers": [], "overview": {}}),
        encoding="utf-8",
    )
    page = dashboard._shell(
        dashboard.list_runs(tmp_path), name,
        host="127.0.0.1", port=8787, root=tmp_path,
    )
    assert "No catalyst cards in this run." in page
    assert "<iframe" not in page


def test_track_tab_empty_says_so(tmp_path):
    """R7: Track tab with no calls says so clearly."""
    root = tmp_path / "reports"
    root.mkdir()
    page = dashboard._shell([], None, host="127.0.0.1", port=8787, root=root, tab="track")
    assert "No saved calls yet" in page
    assert 'class="track-pane"' in page
    assert 'class="desk-board"' not in page


def test_track_tab_shows_scorecard_from_calls(tmp_path):
    """R6: Track tab lists lean from calls.jsonl without inventing outcomes."""
    from trade_researcher.desk import track as track_mod

    root = tmp_path / "reports"
    track_mod.path(str(root)).parent.mkdir(parents=True)
    track_mod.path(str(root)).write_text(
        json.dumps({
            "ticker": "NVDA", "as_of": "2026-09-01", "setup": "Up / Setup",
            "bias": "Up", "action": "Setup", "p_up": 70,
        }) + "\n",
        encoding="utf-8",
    )
    page = dashboard._shell([], None, host="127.0.0.1", port=8787, root=root, tab="track")
    assert "track-scorecard" in page or "track-board" in page
    assert "NVDA" in page and "Up / Setup" in page
    assert "70%" in page
    assert "Waiting" in page  # no prices from the desk
    assert "All suggestions" in page


def test_followed_mark_persists_and_filters(tmp_path):
    """R8: follow/unfollow persists locally and shows in Followed."""
    from trade_researcher.desk import track as track_mod

    root = tmp_path / "reports"
    track_mod.path(str(root)).parent.mkdir(parents=True)
    track_mod.path(str(root)).write_text(
        json.dumps({
            "ticker": "META", "as_of": "2026-09-02", "setup": "Down / Wait",
            "p_up": 40,
        }) + "\n",
        encoding="utf-8",
    )
    key = "2026-09-02|META"
    assert track_mod.set_followed(str(root), key, followed=True)
    marked = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, root=root, tab="track")
    assert key in track_mod.load_followed(str(root))
    assert "Followed" in marked
    assert "Unfollow" in marked
    assert 'data-section="followed"' in marked
    assert 'method="post"' in marked.lower()
    track_mod.set_followed(str(root), key, followed=False)
    cleared = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, root=root, tab="track")
    assert key not in track_mod.load_followed(str(root))
    assert "Follow" in cleared
    assert "No followed calls yet" in cleared or 'data-section="followed"' not in cleared


def test_shell_has_runs_and_track_tabs(tmp_path):
    """R1: top tabs Runs | Track | Full detail | Telegram; default is Runs."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    page = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787, root=root)
    assert 'class="shell-tabs"' in page
    assert 'data-tab="runs"' in page and 'data-tab="track"' in page
    assert 'data-tab="telegram"' in page
    assert "Track record" in page
    assert 'data-tab="runs"' in page and "active" in page[
        page.index('data-tab="runs"') - 40: page.index('data-tab="runs"') + 40
    ]
    assert 'href="/dashboard?tab=track"' in page
    assert 'href="/dashboard?tab=telegram"' in page
    track = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787, root=root,
        tab="track")
    assert 'data-tab="track"' in track
    assert "active" in track[
        track.index('data-tab="track"') - 40: track.index('data-tab="track"') + 40
    ]
    assert 'class="desk-board"' not in track
    junk = dashboard._shell(
        dashboard.list_runs(root), None, host="127.0.0.1", port=8787, root=root,
        tab="<script>")
    assert 'href="/dashboard?tab=<script>"' not in junk
    assert 'class="tab active" data-tab="runs"' in junk or (
        'data-tab="runs"' in junk and 'class="tab active"' in junk[
            junk.index('data-tab="runs"') - 48: junk.index('data-tab="runs"') + 24
        ]
    )


def test_runs_tab_keeps_board_and_workspace_flow(tmp_path):
    """R2: Runs tab still opens the command board; ticker without a card falls back to workspace."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    board = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, tab="runs")
    assert 'class="desk-board"' in board
    assert "runs-pane" in board
    assert '<a href="/dashboard?run=2026-10-07_174511&amp;ticker=NVDA">NVDA</a>' in board
    assert 'role="region" aria-label="Ticker comparisons"' in board
    workspace = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA", tab="runs")
    assert 'class="desk-detail"' in workspace
    assert "Open full card" in workspace
    assert 'href="/run/2026-10-07_174511/report.html#NVDA"' in workspace
    assert 'for="report-ask-q"' in workspace
    assert "clip: rect(0 0 0 0)" not in workspace


def test_ticker_click_opens_workspace_when_ticker_html_exists(tmp_path):
    """Board ticker click opens lean workspace; full card is an explicit link."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    (folder / "NVDA.html").write_text(
        "<html><body class='show-detail'><article class='card is-open show-full'>full</article></body></html>",
        encoding="utf-8",
    )
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA", tab="runs")
    assert 'class="desk-detail"' in page
    assert "workspace-judgment" in page or "workspace-call" in page
    assert "Open full card" in page
    assert 'href="/run/2026-10-07_174511/NVDA.html"' in page
    assert "← Board" in page
    assert 'src="/run/2026-10-07_174511/NVDA.html?embed=1"' not in page
    assert 'class="desk-main desk-embed"' not in page
    # Ask stays with the workspace (not outside an iframe).
    assert "report-ask" in page


def test_shell_embed_iframe_fills_pane_not_default_150px(tmp_path):
    """Chrome embed CSS stays ready for Full card opens; pane itself is workspace-first."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    (folder / "NVDA.html").write_text("<html></html>", encoding="utf-8")
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert 'class="desk-detail"' in page
    assert ".desk-main.desk-embed" in page
    embed_css = page[page.index(".desk-main.desk-embed"): page.index(".desk-main.desk-embed") + 280]
    assert "flex-direction: column" in embed_css
    assert "overflow: hidden" in embed_css
    # Base iframe rule must not rely on mobile-only min-height alone.
    start = page.index("iframe {")
    iframe_block = page[start: start + 200]
    assert "min-height: 0" in iframe_block or "height: 100%" in iframe_block


def test_ticker_page_js_routes_board_prev_next_to_parent_when_embedded():
    """Embedded full cards must not navigate only inside the iframe."""
    from trade_researcher.desk import html_report

    js = html_report._TICKER_PAGE_JS
    assert "URLSearchParams" in js and "embed" in js
    assert "parent.location" in js
    assert "/dashboard?run=" in js
    assert "$" not in js  # failed ticker pages must stay dollar-free
    # Embed marks <html> so widen CSS can use the full desk pane width.
    assert "documentElement.classList.add('embed')" in js or 'documentElement.classList.add("embed")' in js


def test_embed_css_lifts_main_and_card_story_max_width():
    """Standalone cards keep a reading measure; embed mode uses the full pane width."""
    from trade_researcher.desk import html_report

    compact = html_report._CSS.replace(" ", "")
    assert "html.embedmain{" in compact
    assert "html.embed.card-story{" in compact
    chunk = compact[compact.index("html.embedmain{"): compact.index("html.embedmain{") + 100]
    assert "max-width:none" in chunk


def test_serve_run_embed_query_widens_stamped_html(tmp_path):
    """?embed=1 rewrites stamped ticker HTML so older runs widen without a re-run."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    (folder / "NVDA.html").write_text(
        '<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8"><style>'
        "main{max-width:1080px;margin:0 auto}.card-story{max-width:46rem}</style></head>"
        "<body><main><div class=\"card-story\">card</div></main></body></html>",
        encoding="utf-8",
    )
    handler = dashboard.DashboardHandler.__new__(dashboard.DashboardHandler)
    handler.root = root
    sent: dict = {}
    handler._send = lambda code, content_type, body: sent.update(
        code=code, content_type=content_type, body=body
    )
    handler._serve_run("2026-10-07_174511/NVDA.html", embed=True)
    assert sent["code"] == 200
    text = sent["body"].decode("utf-8")
    assert 'class="embed"' in text or "class='embed'" in text
    assert "html.embed main" in text or "html.embedmain" in text.replace(" ", "")
    # data-* attrs must not be mistaken for class= (Bugbot: \\bclass matches data-class).
    assert "data-theme=" in text and 'data-class="embed' not in text
    # Without embed flag, stamped file is unchanged.
    sent.clear()
    handler._serve_run("2026-10-07_174511/NVDA.html", embed=False)
    assert sent["body"] == (folder / "NVDA.html").read_bytes()


def test_apply_embed_layout_does_not_rewrite_data_class_attr():
    """Widen must add class=embed even when a data-class attribute is present."""
    from trade_researcher.desk import html_report

    out = html_report.apply_embed_layout(
        '<html data-class="x"><head></head><body></body></html>'
    )
    assert re.search(r"<html\b[^>]*\bclass=(['\"])embed\1", out)
    assert 'data-class="x"' in out or "data-class='x'" in out


def test_ticker_click_falls_back_when_ticker_html_missing(tmp_path):
    """Older runs without {TICKER}.html still get the desk workspace detail."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA")
    assert 'class="desk-detail"' in page
    assert 'src="/run/2026-10-07_174511/NVDA.html' not in page


def test_full_detail_tab_shows_date_run_file_tree(tmp_path):
    """Full detail: full reports tree — dates → run folders → files (not the board)."""
    root = tmp_path / "reports"
    older = _run(root, "2026-10-06_120000", ["AAPL"], setups=["No edge"])
    (older / "summary.md").write_text("# old\n", encoding="utf-8")
    newer = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    (newer / "summary.md").write_text("# Summary\n", encoding="utf-8")
    (newer / "NVDA.html").write_text("<html>NVDA</html>", encoding="utf-8")
    (newer / "desk.json").write_text("{}", encoding="utf-8")
    page = dashboard._shell(
        dashboard.list_runs(root), None,
        host="127.0.0.1", port=8787, root=root, tab="detail")
    assert 'data-tab="detail"' in page
    assert "Full detail" in page
    assert 'class="files-pane"' in page
    assert 'class="tree-days"' in page
    assert 'class="tree-run"' in page
    assert "2026-10-07" in page and "2026-10-06" in page
    assert "2026-10-07_174511" in page and "2026-10-06_120000" in page
    assert 'href="/run/2026-10-07_174511/summary.md"' in page
    assert 'href="/run/2026-10-07_174511/report.html"' in page
    assert 'href="/run/2026-10-07_174511/NVDA.md"' in page
    assert 'href="/run/2026-10-07_174511/NVDA.html"' in page
    assert 'href="/run/2026-10-06_120000/summary.md"' in page
    assert str(root.resolve()) in page
    assert str(newer.resolve()) in page
    assert 'href="/dashboard?tab=detail"' in page
    assert 'class="runs-pane"' not in page and "<aside" not in page
    assert 'class="desk-board"' not in page
    empty = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, root=root, tab="detail")
    assert "No saved reports" in empty
    assert 'href="/run/' not in empty


def test_list_run_files_skips_path_escape_and_unknown_suffixes(tmp_path):
    """Only safe files under the run folder are listed for Full detail."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"])
    (folder / "summary.md").write_text("ok", encoding="utf-8")
    (folder / "secret.bin").write_text("nope", encoding="utf-8")
    (folder / "..evil.md").write_text("nope", encoding="utf-8")
    names = [f["name"] for f in dashboard.list_run_files(folder)]
    assert "summary.md" in names
    assert "report.html" in names
    assert "NVDA.md" in names
    assert "secret.bin" not in names
    assert "..evil.md" not in names


def test_home_url_is_slash_dashboard():
    assert dashboard.home_url() == "http://127.0.0.1:8787/dashboard"
    assert "/dashboard" in dashboard._SHELL_PATHS
    assert "/detail" in dashboard._SHELL_PATHS
    assert "/trade-researcher" in dashboard._SHELL_PATHS  # legacy alias


def test_telegram_tab_shows_status_and_escaped_preview(tmp_path, monkeypatch):
    """Telegram tab: config booleans + escaped brief preview for the selected run."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "1:SECRETTOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100111")
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    desk = json.loads((folder / "desk.json").read_text(encoding="utf-8"))
    desk["tickers"][0]["why"] = "Gap <script>alert(1)</script> hold"
    (folder / "desk.json").write_text(json.dumps(desk), encoding="utf-8")
    page = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, tab="telegram")
    assert 'data-tab="telegram"' in page
    assert "Telegram" in page
    assert "bot token:" in page.lower() and ">set<" in page.lower()
    assert "chat" in page.lower()
    assert "1:SECRETTOKEN" not in page
    assert "-100111" not in page
    assert "SECRETTOKEN" not in page
    assert "<script>" not in page
    assert "NVDA" in page and "Gap" in page
    assert 'method="post"' in page.lower()
    assert 'name="action" value="telegram_send"' in page
    assert 'name="run"' in page


def test_telegram_tab_empty_without_run(tmp_path, monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    page = dashboard._shell(
        [], None, host="127.0.0.1", port=8787, root=tmp_path / "reports", tab="telegram")
    assert "Telegram" in page
    assert "No board" in page or "no run" in page.lower() or "No saved" in page or "No run selected" in page
    assert "not set" in page.lower()


def test_telegram_send_action_posts_brief(tmp_path, monkeypatch):
    """Send is POST-only helper: loads desk.json and calls send_brief."""
    from unittest.mock import patch

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "1:TOK")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    with patch("trade_researcher.desk.telegram.send_brief", return_value={"ok": True, "detail": "sent"}) as send:
        result = dashboard.telegram_send_run(root, "2026-10-07_174511")
    assert result["ok"] is True
    send.assert_called_once()
    assert "NVDA" in send.call_args.args[0]


def test_telegram_send_refuses_bad_run(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "1:TOK")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    from unittest.mock import patch

    with patch("trade_researcher.desk.telegram.send_brief") as send:
        result = dashboard.telegram_send_run(tmp_path / "reports", "../evil")
    assert result["ok"] is False
    send.assert_not_called()
def test_report_ask_panel_present_with_ticker_absent_on_board(tmp_path):
    """R1/R9: Ask panel only when a ticker is open."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    (folder / "NVDA.html").write_text("<html><body>card</body></html>", encoding="utf-8")
    with_ticker = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, ticker="NVDA", tab="runs")
    assert 'class="report-ask"' in with_ticker
    assert "Ask about this run" in with_ticker
    assert 'data-run="2026-10-07_174511"' in with_ticker
    assert 'data-ticker="NVDA"' in with_ticker
    board = dashboard._shell(
        dashboard.list_runs(root), "2026-10-07_174511",
        host="127.0.0.1", port=8787, root=root, tab="runs")
    assert 'class="report-ask"' not in board


def _post_report_ask(handler, payload: dict) -> dict:
    import io

    class FakeHeaders(dict):
        def get(self, key, default=None):
            return super().get(key, default)

    body = json.dumps(payload).encode("utf-8")
    sent: dict = {}
    handler._send = lambda code, content_type, body: sent.update(
        code=code, content_type=content_type, body=body)
    handler.headers = FakeHeaders({
        "Content-Length": str(len(body)), "Content-Type": "application/json",
    })
    handler.rfile = io.BytesIO(body)
    handler.path = "/api/report-ask"
    handler.do_POST()
    return sent


def test_report_ask_post_returns_answer_json(tmp_path, monkeypatch):
    """R2: POST /api/report-ask returns JSON answer (LLM mocked)."""
    from trade_researcher.desk import report_ask as report_ask_mod

    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    monkeypatch.setattr(
        report_ask_mod, "ask",
        lambda **_k: {"answer": "Action is <b>Setup</b>."},
    )
    handler = dashboard.DashboardHandler.__new__(dashboard.DashboardHandler)
    handler.root = root
    sent = _post_report_ask(handler, {
        "run": "2026-10-07_174511", "ticker": "NVDA", "question": "What is the action?",
    })
    assert sent["code"] == 200
    assert "application/json" in sent["content_type"]
    payload = json.loads(sent["body"].decode("utf-8"))
    assert payload["answer"] == "Action is <b>Setup</b>."
    assert payload["answer_html"] == "Action is &lt;b&gt;Setup&lt;/b&gt;."


def test_report_ask_post_rejects_bad_ticker(tmp_path):
    """R7: invalid ticker is 400 and does not require an LLM."""
    root = tmp_path / "reports"
    folder = _run(root, "2026-10-07_174511", ["NVDA"], setups=["Up / Setup"])
    _desk_json(folder, ["NVDA"])
    handler = dashboard.DashboardHandler.__new__(dashboard.DashboardHandler)
    handler.root = root
    sent = _post_report_ask(handler, {
        "run": "2026-10-07_174511", "ticker": "../x", "question": "Hi",
    })
    assert sent["code"] == 400
    payload = json.loads(sent["body"].decode("utf-8"))
    assert payload.get("error")
