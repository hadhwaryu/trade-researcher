"""Weekday scan slots: on time runs, a late wake is missed, a failure does not block the next slot."""

from datetime import datetime
from zoneinfo import ZoneInfo

MT = ZoneInfo("America/Denver")


def test_weekday_slots_are_three_scan_times():
    from trade_researcher.desk.schedule import SLOTS, launchd_plist

    assert SLOTS == ((7, 0), (9, 0), (14, 15))
    plist = launchd_plist(["/usr/bin/trade-researcher", "--slot"])
    assert "com.trade.researcher.scan" in plist
    assert "<integer>7</integer>" in plist
    assert "<integer>9</integer>" in plist
    assert "<integer>14</integer>" in plist
    assert "<integer>15</integer>" in plist
    assert "--watch" not in plist
    assert "--slot" in plist
    with_dir = launchd_plist(["/usr/bin/catalyst", "--slot"], workdir="/Users/me/catalyst-desk")
    assert "<key>WorkingDirectory</key><string>/Users/me/catalyst-desk</string>" in with_dir
    assert "API_KEY" not in with_dir
    # Monday through Friday only (launchd Weekday 1–5). Three slots each day.
    import re
    weekdays = re.findall(r"<key>Weekday</key>\s*<integer>(\d+)</integer>", plist)
    assert weekdays and set(weekdays) == {"1", "2", "3", "4", "5"}
    assert len(weekdays) == 15
    saturday = datetime(2026, 10, 10, 7, 0, tzinfo=MT)
    calls = []
    from trade_researcher.desk.schedule import run_due

    assert run_due(saturday, lambda: calls.append("scan"), "/tmp/unused-schedule") == "skip"
    assert calls == []


def test_a_late_start_is_missed_and_does_not_scan(tmp_path):
    from trade_researcher.desk.schedule import load_slots, run_due

    calls = []
    late = datetime(2026, 10, 9, 7, 21, tzinfo=MT)
    assert run_due(late, lambda: calls.append("scan"), str(tmp_path)) == "missed"
    assert calls == []
    assert load_slots(str(tmp_path)) == [{"date": "2026-10-09", "slot": "07:00", "status": "missed"}]


def test_an_on_time_wake_scans_and_records_ran(tmp_path):
    from trade_researcher.desk.schedule import load_slots, run_due

    calls = []
    on_time = datetime(2026, 10, 9, 7, 20, tzinfo=MT)
    assert run_due(on_time, lambda: calls.append("scan"), str(tmp_path)) == "ran"
    assert calls == ["scan"]
    assert load_slots(str(tmp_path)) == [{"date": "2026-10-09", "slot": "07:00", "status": "ran"}]


def test_already_recorded_slot_is_not_rerun_or_remarked_missed(tmp_path):
    """A second --slot for the same date+slot must not scan again or flip ran→missed."""
    from trade_researcher.desk.dashboard import today_slot_statuses
    from trade_researcher.desk.schedule import load_slots, run_due

    calls = []

    def scan():
        calls.append("scan")

    first = datetime(2026, 10, 9, 7, 1, tzinfo=MT)
    assert run_due(first, scan, str(tmp_path)) == "ran"
    assert calls == ["scan"]

    still_grace = datetime(2026, 10, 9, 7, 5, tzinfo=MT)
    assert run_due(still_grace, scan, str(tmp_path)) == "ran"
    assert calls == ["scan"]

    after_grace = datetime(2026, 10, 9, 7, 25, tzinfo=MT)
    assert run_due(after_grace, scan, str(tmp_path)) == "ran"
    assert calls == ["scan"]
    assert load_slots(str(tmp_path)) == [{"date": "2026-10-09", "slot": "07:00", "status": "ran"}]
    strip = today_slot_statuses(load_slots(str(tmp_path)), today="2026-10-09")
    assert strip[0] == {"slot": "07:00", "status": "ran"}


def test_already_missed_slot_is_not_rescanned(tmp_path):
    from trade_researcher.desk.schedule import load_slots, run_due

    calls = []
    late = datetime(2026, 10, 9, 7, 21, tzinfo=MT)
    assert run_due(late, lambda: calls.append("scan"), str(tmp_path)) == "missed"
    assert run_due(datetime(2026, 10, 9, 7, 40, tzinfo=MT),
                   lambda: calls.append("scan"), str(tmp_path)) == "missed"
    assert calls == []
    assert load_slots(str(tmp_path)) == [{"date": "2026-10-09", "slot": "07:00", "status": "missed"}]


def test_already_failed_slot_is_not_retried_in_the_same_slot(tmp_path):
    """Same date+slot stays failed; recovery is the next scheduled slot, not a re-fire."""
    from trade_researcher.desk.schedule import load_slots, run_due

    def boom():
        raise RuntimeError("vendor down")

    morning = datetime(2026, 10, 9, 7, 1, tzinfo=MT)
    assert run_due(morning, boom, str(tmp_path)) == "failed"
    calls = []
    still_grace = datetime(2026, 10, 9, 7, 10, tzinfo=MT)
    assert run_due(still_grace, lambda: calls.append("scan"), str(tmp_path)) == "failed"
    assert calls == []
    assert load_slots(str(tmp_path)) == [{"date": "2026-10-09", "slot": "07:00", "status": "failed"}]


def test_install_deletes_the_previous_launch_agent(tmp_path):
    """The old weekday plist must leave disk, or login starts both jobs."""
    from trade_researcher.desk.schedule import LABEL, install_schedule

    old = tmp_path / "com.catalystdesk.scan.plist"
    old.write_text("old agent", encoding="utf-8")
    dest = tmp_path / f"{LABEL}.plist"
    removed = install_schedule(dest, ["/usr/bin/trade-researcher", "--slot"], workdir="/work")
    assert removed == [old]
    assert not old.exists()
    assert dest.is_file()
    text = dest.read_text(encoding="utf-8")
    assert "com.trade.researcher.scan" in text
    assert "--slot" in text
    assert "/work" in text

    again = install_schedule(dest, ["/usr/bin/trade-researcher", "--slot"])
    assert again == []
    assert dest.is_file()


def test_dashboard_keepalive_plist_runs_dashboard(tmp_path):
    from trade_researcher.desk.schedule import DASHBOARD_LABEL, install_dashboard

    dest = tmp_path / f"{DASHBOARD_LABEL}.plist"
    install_dashboard(dest, ["/usr/bin/trade-researcher", "--dashboard"], workdir="/work")
    text = dest.read_text(encoding="utf-8")
    assert DASHBOARD_LABEL in text
    assert "--dashboard" in text
    assert "KeepAlive" in text
    assert "API_KEY" not in text


def test_a_failed_scan_is_recorded_and_the_next_slot_still_runs(tmp_path):
    from trade_researcher.desk.schedule import load_slots, run_due

    def boom():
        raise RuntimeError("vendor down")

    morning = datetime(2026, 10, 9, 7, 1, tzinfo=MT)
    assert run_due(morning, boom, str(tmp_path)) == "failed"
    calls = []
    later = datetime(2026, 10, 9, 9, 0, tzinfo=MT)
    assert run_due(later, lambda: calls.append("scan"), str(tmp_path)) == "ran"
    assert calls == ["scan"]
    statuses = [row["status"] for row in load_slots(str(tmp_path))]
    assert statuses == ["failed", "ran"]
