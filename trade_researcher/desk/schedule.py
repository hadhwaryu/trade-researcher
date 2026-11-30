"""Weekday scan clock. Decides scan, missed, or skip. Does not talk to launchd."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

MT = ZoneInfo("America/Denver")
SLOTS = ((7, 0), (9, 0), (14, 15))
GRACE = timedelta(minutes=20)
LABEL = "com.trade.researcher.scan"
DASHBOARD_LABEL = "com.trade.researcher.dashboard"
# Loaded at login from ~/Library/LaunchAgents. Delete these when installing LABEL.
PREVIOUS_LABELS = ("com.catalystdesk.scan",)


def slots_path(results_dir: str) -> Path:
    return Path(results_dir) / "schedule" / "slots.jsonl"


def load_slots(results_dir: str) -> list[dict]:
    target = slots_path(results_dir)
    if not target.is_file():
        return []
    rows = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        if isinstance(row, dict) and row.get("status") in {"missed", "failed", "ran"}:
            rows.append({"date": str(row.get("date") or ""), "slot": str(row.get("slot") or ""),
                         "status": row["status"]})
    return rows


def _append(results_dir: str, row: dict) -> None:
    target = slots_path(results_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=True) + "\n")


def _slot_dt(day, hour: int, minute: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=MT)


def run_due(now: datetime, scan, results_dir: str) -> str:
    """Scan the slot this clock belongs to, or record missed. Weekends do nothing."""
    local = now.astimezone(MT)
    if local.weekday() > 4:
        return "skip"
    due = [_slot_dt(local.date(), hour, minute) for hour, minute in SLOTS if
           _slot_dt(local.date(), hour, minute) <= local]
    if not due:
        return "skip"
    slot = due[-1]
    late = local - slot
    label = slot.strftime("%H:%M")
    day = slot.date().isoformat()
    prior = None
    for existing in load_slots(results_dir):
        if existing["date"] == day and existing["slot"] == label:
            prior = existing["status"]
    if prior is not None:
        return prior
    row = {"date": day, "slot": label}
    if late > GRACE:
        row["status"] = "missed"
        _append(results_dir, row)
        return "missed"
    # HUMAN TEMPORAL: SlotScanWorkflow + Schedule can drive this slot; activity RetryPolicy
    # retries transient scan failures instead of a one-shot catch → "failed".
    # try:
    #     scan()
    # except Exception:
    #     row["status"] = "failed"
    #     _append(results_dir, row)
    #     return "failed"
    # row["status"] = "ran"
    # _append(results_dir, row)
    # return "ran"
    try:
        scan()
    except Exception:
        row["status"] = "failed"
        _append(results_dir, row)
        return "failed"
    row["status"] = "ran"
    _append(results_dir, row)
    return "ran"


def launchd_plist(program: list[str], workdir: str | None = None) -> str:
    """Calendar agent. Weekday 1–5 is Monday–Friday. The program is ``--slot``, never ``--watch``."""
    intervals = []
    for weekday in range(1, 6):
        for hour, minute in SLOTS:
            intervals.append(
                "        <dict>\n"
                f"            <key>Weekday</key><integer>{weekday}</integer>\n"
                f"            <key>Hour</key><integer>{hour}</integer>\n"
                f"            <key>Minute</key><integer>{minute}</integer>\n"
                "        </dict>"
            )
    args = "\n".join(f"        <string>{escape(part)}</string>" for part in program)
    folder = ""
    if workdir:
        folder = f"    <key>WorkingDirectory</key><string>{escape(workdir)}</string>\n"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0"><dict>\n'
        "    <key>Label</key><string>" + LABEL + "</string>\n"
        + folder
        + "    <key>ProgramArguments</key>\n    <array>\n"
        f"{args}\n    </array>\n"
        "    <key>StartCalendarInterval</key>\n    <array>\n"
        + "\n".join(intervals)
        + "\n    </array>\n</dict></plist>\n"
    )


def install_schedule(dest: Path, program: list[str], workdir: str | None = None) -> list[Path]:
    """Write ``dest`` and delete older agent plists in the same folder.

    Returns the plist paths that were removed. A file that stays on disk is
    loaded again at the next login, so both weekday jobs would run.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    removed = []
    for label in PREVIOUS_LABELS:
        previous = dest.parent / f"{label}.plist"
        if previous.is_file() and previous.resolve() != dest.resolve():
            previous.unlink()
            removed.append(previous)
    dest.write_text(launchd_plist(program, workdir), encoding="utf-8")
    return removed


def dashboard_plist(program: list[str], workdir: str | None = None) -> str:
    """KeepAlive agent for ``--dashboard`` on login (no secrets in the plist)."""
    args = "\n".join(f"        <string>{escape(a)}</string>" for a in program)
    folder = ""
    if workdir:
        folder = (
            "    <key>WorkingDirectory</key>"
            f"<string>{escape(workdir)}</string>\n"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0"><dict>\n'
        f"    <key>Label</key><string>{DASHBOARD_LABEL}</string>\n"
        + folder
        + "    <key>ProgramArguments</key>\n    <array>\n"
        f"{args}\n    </array>\n"
        "    <key>RunAtLoad</key><true/>\n"
        "    <key>KeepAlive</key><true/>\n"
        "</dict></plist>\n"
    )


def install_dashboard(dest: Path, program: list[str], workdir: str | None = None) -> None:
    """Write the dashboard KeepAlive LaunchAgent plist."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(dashboard_plist(program, workdir), encoding="utf-8")
