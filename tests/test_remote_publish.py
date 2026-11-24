"""Publish desk board + schedule status for the remote state branch (slice 1)."""

from __future__ import annotations

import json
import re
from pathlib import Path


def test_publish_writes_board_and_day_schedule_without_secrets(tmp_path, monkeypatch):
    from trade_researcher.desk import remote_publish as rp

    monkeypatch.setenv("MASSIVE_API_KEY", "secret-massive-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret-llm-key")

    desk = {
        "as_of": "2026-11-21",
        "tickers": [{
            "ticker": "NVDA",
            "decision": "Up / Setup (3/3)",
            "usable": "60% usable up",
            "action": "Setup",
            "bias": "Up",
            "rel_volume": "2.0x",
            "why": "leak secret-massive-key in prose",
            "gaps": ["err secret-llm-key"],
        }],
    }
    desk_path = tmp_path / "run" / "desk.json"
    desk_path.parent.mkdir(parents=True)
    desk_path.write_text(json.dumps(desk), encoding="utf-8")

    out = tmp_path / "state"
    # Prior slot on the same day must survive a later publish into the same state dir.
    rp.publish_run(
        state_dir=out, day="2026-11-21", slot="07:00", status="missed",
        run_id=None, desk_path=None,
    )
    result = rp.publish_run(
        state_dir=out,
        day="2026-11-21",
        slot="09:00",
        status="ran",
        run_id="2026-11-21_090000",
        desk_path=desk_path,
    )
    assert result["board_path"].is_file()
    board = json.loads(result["board_path"].read_text(encoding="utf-8"))
    assert board["tickers"][0]["ticker"] == "NVDA"
    assert board["tickers"][0]["decision"] == "Up / Setup (3/3)"
    assert "***" in board["tickers"][0]["why"]
    assert "secret-massive-key" not in board["tickers"][0]["why"]

    day_path = out / "schedule" / "2026-11-21.json"
    assert day_path.is_file()
    day = json.loads(day_path.read_text(encoding="utf-8"))
    assert day["date"] == "2026-11-21"
    assert any(s["slot"] == "07:00" and s["status"] == "missed" for s in day["slots"])
    assert any(s["slot"] == "09:00" and s["status"] == "ran" for s in day["slots"])
    assert day.get("latest_run_id") == "2026-11-21_090000"

    blob = day_path.read_text(encoding="utf-8") + result["board_path"].read_text(encoding="utf-8")
    assert "secret-massive-key" not in blob
    assert "secret-llm-key" not in blob


def test_ran_without_desk_json_is_recorded_failed(tmp_path):
    from trade_researcher.desk import remote_publish as rp

    out = tmp_path / "state"
    result = rp.publish_run(
        state_dir=out, day="2026-11-21", slot="09:00", status="ran",
        run_id=None, desk_path=None,
    )
    assert result["board_path"] is None
    day = json.loads((out / "schedule" / "2026-11-21.json").read_text(encoding="utf-8"))
    assert any(s["slot"] == "09:00" and s["status"] == "failed" for s in day["slots"])


def test_missed_and_failed_slots_recorded_without_board(tmp_path):
    from trade_researcher.desk import remote_publish as rp

    out = tmp_path / "state"
    missed = rp.publish_run(
        state_dir=out, day="2026-11-21", slot="07:00", status="missed",
        run_id=None, desk_path=None,
    )
    assert missed["board_path"] is None
    day = json.loads((out / "schedule" / "2026-11-21.json").read_text(encoding="utf-8"))
    assert any(s["slot"] == "07:00" and s["status"] == "missed" for s in day["slots"])
    assert not (out / "boards").exists() or not any((out / "boards").rglob("desk.json"))

    rp.publish_run(
        state_dir=out, day="2026-11-21", slot="14:15", status="failed",
        run_id=None, desk_path=None,
    )
    day2 = json.loads((out / "schedule" / "2026-11-21.json").read_text(encoding="utf-8"))
    assert any(s["slot"] == "14:15" and s["status"] == "failed" for s in day2["slots"])
    assert day2.get("latest_run_id") is None or day2.get("latest_run_id") == ""


def test_actions_workflow_declares_denver_slots():
    path = Path(".github/workflows/remote-desk.yml")
    assert path.is_file(), "remote-desk workflow missing"
    raw = path.read_text(encoding="utf-8")
    crons = re.findall(r"cron:\s*['\"]([^'\"]+)['\"]", raw)
    # MST and MDT UTC mappings for Denver 7:00 / 9:00 / 14:15
    for cron in ("0 14 * * 1-5", "0 16 * * 1-5", "15 21 * * 1-5",
                 "0 13 * * 1-5", "0 15 * * 1-5", "15 20 * * 1-5"):
        assert cron in crons
    assert "trade-researcher --slot" in raw
    assert "trade-researcher --watch" not in raw
    assert "catalyst --slot" not in raw
    assert "remote_publish" in raw
    assert "origin/state" in raw or "state-out" in raw
    assert "workflow_dispatch" in raw
    assert "POLYGON_API_KEY" in raw  # scrub env on publish step
