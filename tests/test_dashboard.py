"""Catalyst Desk localhost dashboard: listing runs and serving the latest report."""

from __future__ import annotations

import json
from pathlib import Path

from catalyst_desk.desk import dashboard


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
    assert runs[0]["label"] == "7 Oct · 5:45 PM MDT"
    assert runs[0]["setups"] == {"Bullish setup": 2, "No edge": 1}
    assert runs[0]["has_report"] is True and runs[2]["has_report"] is False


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
    assert dashboard.setup_mix_label(runs[0]["setups"]) == "1 Bullish · 1 Wait"


def test_dashboard_page_embeds_latest_and_lists_others(tmp_path):
    root = tmp_path / "catalyst"
    _run(root, "2026-10-07_100000", ["AAPL"], setups=["Bearish setup"])
    _run(root, "2026-10-07_174511", ["NVDA", "META"],
         setups=["Bullish setup", "Wait for confirmation"])

    page = dashboard._shell(dashboard.list_runs(root), None, host="127.0.0.1", port=8787)
    assert "Catalyst" in page and "Desk" in page
    assert "runs-pane" in page and 'class="desk"' in page
    assert "7 Oct · 5:45 PM MDT" in page
    assert "2 tickers · latest" in page
    assert "1 Bullish · 1 Wait" in page
    # Header shows the human label; folder ids only appear in links / iframe src.
    assert '<div class="meta">7 Oct · 5:45 PM MDT · 2 tickers · latest · 1 Bullish · 1 Wait</div>' in page
    assert 'href="/catalyst-desk?run=2026-10-07_174511"' in page
    assert 'href="/catalyst-desk?run=2026-10-07_100000"' in page
    assert 'src="/run/2026-10-07_174511/report.html"' in page
    assert "localhost http://" not in page

    older = dashboard._shell(dashboard.list_runs(root), "2026-10-07_100000",
                             host="127.0.0.1", port=8787)
    assert 'src="/run/2026-10-07_100000/report.html"' in older
    assert 'class="run active"' in older
    assert "1 Bearish" in older


def test_dashboard_without_reports_says_to_run_catalyst():
    page = dashboard._shell([], None, host="127.0.0.1", port=8787)
    assert "catalyst" in page
    assert "refresh" in page
    assert "<iframe" not in page


def test_home_url():
    assert dashboard.home_url() == "http://127.0.0.1:8787/catalyst-desk"


def test_human_when():
    assert dashboard.human_when("2026-10-07_174511") == "7 Oct · 5:45 PM MDT"
    # January is standard time.
    assert dashboard.human_when("2026-01-15_093000") == "15 Jan · 9:30 AM MST"
