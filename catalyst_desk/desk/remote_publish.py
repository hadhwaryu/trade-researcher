"""Publish schedule status and desk.json board artifacts for the remote ``state`` tree.

Used by GitHub Actions (and tests). Does not call Massive or LLMs. Never writes env secrets
into published JSON.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

# Env var names that must never appear as values in published JSON.
_SECRET_ENV_NAMES = (
    "MASSIVE_API_KEY",
    "POLYGON_API_KEY",
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "REDDIT_CLIENT_SECRET",
    "X_BEARER_TOKEN",
    "YOUTUBE_API_KEY",
    "GITHUB_TOKEN",
    "CATALYST_DASHBOARD_ACCESS_SECRET",
)

_SLOT_RE = re.compile(r"^\d{2}:\d{2}$")
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _secret_values() -> list[str]:
    out = []
    for name in _SECRET_ENV_NAMES:
        val = os.environ.get(name) or ""
        if len(val) >= 8:
            out.append(val)
    return out


def scrub_text(text: str) -> str:
    """Replace known secret env values with a redaction marker."""
    scrubbed = text
    for secret in _secret_values():
        if secret and secret in scrubbed:
            scrubbed = scrubbed.replace(secret, "***")
    return scrubbed


def _load_day(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"date": "", "slots": [], "latest_run_id": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"date": "", "slots": [], "latest_run_id": None}
    if not isinstance(data, dict):
        return {"date": "", "slots": [], "latest_run_id": None}
    slots = data.get("slots") if isinstance(data.get("slots"), list) else []
    clean = []
    for row in slots:
        if not isinstance(row, dict):
            continue
        status = row.get("status")
        if status not in {"ran", "missed", "failed", "pending"}:
            continue
        clean.append({
            "slot": str(row.get("slot") or ""),
            "status": status,
            "run_id": row.get("run_id"),
        })
    return {
        "date": str(data.get("date") or ""),
        "slots": clean,
        "latest_run_id": data.get("latest_run_id"),
    }


def _upsert_slot(day: dict[str, Any], slot: str, status: str, run_id: str | None) -> None:
    slots = list(day.get("slots") or [])
    found = False
    for row in slots:
        if row.get("slot") == slot:
            row["status"] = status
            row["run_id"] = run_id
            found = True
            break
    if not found:
        slots.append({"slot": slot, "status": status, "run_id": run_id})
    # Stable order by slot clock.
    slots.sort(key=lambda r: str(r.get("slot") or ""))
    day["slots"] = slots


def publish_run(
    *,
    state_dir: str | Path,
    day: str,
    slot: str,
    status: str,
    run_id: str | None = None,
    desk_path: str | Path | None = None,
) -> dict[str, Any]:
    """Write/merge one slot into ``state/schedule/YYYY-MM-DD.json`` and optionally a board.

    ``status`` is ``ran``, ``missed``, or ``failed``. A board is written only for ``ran``
    when ``desk_path`` points at a desk.json file.
    """
    if not _DAY_RE.match(day or ""):
        raise ValueError(f"invalid day: {day!r}")
    if not _SLOT_RE.match(slot or ""):
        raise ValueError(f"invalid slot: {slot!r}")
    if status not in {"ran", "missed", "failed"}:
        raise ValueError(f"invalid status: {status!r}")

    root = Path(state_dir)
    schedule_dir = root / "schedule"
    schedule_dir.mkdir(parents=True, exist_ok=True)
    day_path = schedule_dir / f"{day}.json"
    day_doc = _load_day(day_path)
    day_doc["date"] = day

    board_out: Path | None = None
    effective = status
    if status == "ran":
        if desk_path is None or not Path(desk_path).is_file():
            # Scan "succeeded" but wrote no board — do not advertise ran on the remote day file.
            effective = "failed"
            _upsert_slot(day_doc, slot, effective, None)
        else:
            src = Path(desk_path)
            raw = scrub_text(src.read_text(encoding="utf-8"))
            try:
                payload = json.loads(raw)
            except ValueError as exc:
                raise ValueError("desk.json is not valid JSON after scrub") from exc
            if not isinstance(payload, dict):
                raise ValueError("desk.json root must be an object")
            rid = run_id or f"{day}_{slot.replace(':', '')}"
            board_dir = root / "boards" / rid
            board_dir.mkdir(parents=True, exist_ok=True)
            board_out = board_dir / "desk.json"
            board_out.write_text(
                scrub_text(json.dumps(payload, indent=2, ensure_ascii=False)),
                encoding="utf-8",
            )
            day_doc["latest_run_id"] = rid
            _upsert_slot(day_doc, slot, effective, rid)
    else:
        _upsert_slot(day_doc, slot, effective, None)

    day_path.write_text(
        scrub_text(json.dumps(day_doc, indent=2, ensure_ascii=False)) + "\n",
        encoding="utf-8",
    )
    # Pointer for the Worker (slice 2): latest successful board id for the day.
    if board_out is not None:
        latest = root / "boards" / "latest.json"
        latest.write_text(
            scrub_text(json.dumps({
                "date": day,
                "slot": slot,
                "run_id": day_doc.get("latest_run_id"),
                "path": f"boards/{day_doc.get('latest_run_id')}/desk.json",
            }, indent=2))
            + "\n",
            encoding="utf-8",
        )

    return {"board_path": board_out, "schedule_path": day_path, "day": day_doc}


def _newest_desk_json(results_dir: str | Path) -> tuple[str | None, Path | None]:
    """Return (run_id, desk.json path) for the newest catalyst run folder that has desk.json."""
    root = Path(results_dir) / "catalyst"
    if not root.is_dir():
        return None, None
    folders = sorted((p for p in root.iterdir() if p.is_dir()), reverse=True)
    for folder in folders:
        desk = folder / "desk.json"
        if desk.is_file():
            return folder.name, desk
    return None, None


def publish_latest_from_results(
    *,
    results_dir: str | Path,
    state_dir: str | Path,
    day: str | None = None,
    slot: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Publish using the last local schedule row and newest desk.json when status is ran."""
    from .schedule import load_slots

    rows = load_slots(str(results_dir))
    if not rows and not (day and slot and status):
        raise ValueError("no schedule rows and no day/slot/status override")
    if rows:
        last = rows[-1]
        day = day or last["date"]
        slot = slot or last["slot"]
        status = status or last["status"]
    assert day and slot and status
    run_id, desk = (None, None)
    if status == "ran":
        run_id, desk = _newest_desk_json(results_dir)
    return publish_run(
        state_dir=state_dir,
        day=day,
        slot=slot,
        status=status,
        run_id=run_id,
        desk_path=desk,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI: ``python -m catalyst_desk.desk.remote_publish --results-dir … --state-dir …``."""
    import argparse

    parser = argparse.ArgumentParser(description="Publish Catalyst desk artifacts for the remote state tree")
    parser.add_argument("--results-dir", required=True)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--day")
    parser.add_argument("--slot")
    parser.add_argument("--status", choices=("ran", "missed", "failed"))
    args = parser.parse_args(argv)
    result = publish_latest_from_results(
        results_dir=args.results_dir,
        state_dir=args.state_dir,
        day=args.day,
        slot=args.slot,
        status=args.status,
    )
    print(json.dumps({
        "schedule_path": str(result["schedule_path"]),
        "board_path": str(result["board_path"]) if result["board_path"] else None,
        "latest_run_id": (result["day"] or {}).get("latest_run_id"),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
