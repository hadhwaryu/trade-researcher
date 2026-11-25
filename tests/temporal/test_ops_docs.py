"""R6, R8, R9 — ops docs and dashboard LaunchAgent contract."""

from __future__ import annotations

from pathlib import Path


def test_operations_doc_covers_temporal_three_process_and_detail_urls():
    text = Path("docs/operations.md").read_text(encoding="utf-8")
    assert "temporal server start-dev" in text
    assert "trade_researcher.temporal.worker" in text
    assert "plugin/skill is not part of the runtime" in text
    assert "http://127.0.0.1:8787/detail" in text
    assert "dashboard?tab=detail" in text
    assert "--install-dashboard" in text


def test_dashboard_launch_agent_plist_has_no_secrets(tmp_path):
    from trade_researcher.desk.schedule import DASHBOARD_LABEL, dashboard_plist, install_dashboard

    dest = tmp_path / f"{DASHBOARD_LABEL}.plist"
    install_dashboard(dest, ["/usr/bin/trade-researcher", "--dashboard"], workdir="/work")
    text = dest.read_text(encoding="utf-8")
    assert DASHBOARD_LABEL in text
    assert "--dashboard" in text
    assert "KeepAlive" in text
    assert "API_KEY" not in text
    assert "secret" not in text.lower()
    assert "/work" in dashboard_plist(["x", "--dashboard"], workdir="/work")
