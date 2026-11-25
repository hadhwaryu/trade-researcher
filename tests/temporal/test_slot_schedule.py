"""R4 — SlotScanWorkflow + Denver Schedule contract."""

from __future__ import annotations

import inspect
from datetime import datetime
from zoneinfo import ZoneInfo

MT = ZoneInfo("America/Denver")


def test_slot_scan_workflow_importable():
    from trade_researcher.temporal.workflows import SlotScanWorkflow

    assert SlotScanWorkflow is not None


def test_denver_schedule_spec_matches_existing_slots():
    from trade_researcher.desk.schedule import SLOTS
    from trade_researcher.temporal.schedules import denver_slot_specs

    specs = denver_slot_specs()
    assert len(specs) == 3
    times = {(s["hour"], s["minute"]) for s in specs}
    assert times == set(SLOTS)
    assert all(s["timezone"] == "America/Denver" for s in specs)
    assert all(set(s["days_of_week"]) == {1, 2, 3, 4, 5} for s in specs)


def test_slot_late_start_is_missed_without_scan(tmp_path):
    from trade_researcher.desk.schedule import GRACE, run_due

    calls = []
    late = datetime(2026, 10, 9, 7, 21, tzinfo=MT)
    assert late - datetime(2026, 10, 9, 7, 0, tzinfo=MT) > GRACE
    assert run_due(late, lambda: calls.append("scan"), str(tmp_path)) == "missed"
    assert calls == []


def test_run_due_keeps_human_temporal_comparison():
    from trade_researcher.desk import schedule

    src = inspect.getsource(schedule.run_due)
    assert "HUMAN TEMPORAL:" in src
    assert "# try:" in src
    assert "# except Exception" in src
