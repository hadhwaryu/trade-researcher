"""Activities: side effects and I/O. Returns are path refs, not dossiers (R1)."""

from __future__ import annotations

import pickle
import re
from pathlib import Path

from temporalio import activity

from trade_researcher.dataflows.symbols import safe_ticker_component
from trade_researcher.default_config import build_default_config
from trade_researcher.temporal.models import DeskRunInput, SlotScanInput

_AS_OF = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _safe_as_of(as_of: str) -> str:
    if not _AS_OF.match(as_of or ""):
        raise ValueError(f"as_of must be YYYY-MM-DD, got {as_of!r}")
    return as_of


def _stage_dir(results_dir: str, ticker: str, as_of: str) -> Path:
    safe = safe_ticker_component(ticker)
    day = _safe_as_of(as_of)
    path = Path(results_dir) / ".temporal" / f"{safe}-{day}"
    path.mkdir(parents=True, exist_ok=True)
    # Refuse symlink tricks that land outside results_dir after mkdir.
    path.resolve().relative_to(Path(results_dir).resolve())
    return path


def _load_local_stage(path_str: str, results_dir: str):
    """Unpickle a stage file only when it stays under ``results_dir`` (operator-local)."""
    path = Path(path_str).resolve()
    root = Path(results_dir).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("temporal stage path escapes results_dir") from exc
    # Stage files are written by our own activities under results_dir/.temporal — not vendor input.
    return pickle.loads(path.read_bytes())  # nosec B301


@activity.defn
def collect_dossier(inp: DeskRunInput) -> dict:
    """Fetch the dossier and stage it on disk; return path refs only."""
    from trade_researcher.dataflows.config import run_config, set_config
    from trade_researcher.desk.signals import collect

    config = build_default_config()
    config["results_dir"] = inp.results_dir
    set_config(config)
    stage = _stage_dir(inp.results_dir, inp.ticker, inp.as_of)
    with run_config(config):
        dossier = collect(inp.ticker, inp.as_of, config.get("benchmark_ticker") or "SPY")
    dossier_path = stage / "dossier.pkl"
    dossier_path.write_bytes(pickle.dumps(dossier, protocol=pickle.HIGHEST_PROTOCOL))
    return {
        "ticker": inp.ticker,
        "as_of": inp.as_of,
        "results_dir": inp.results_dir,
        "dossier_path": str(dossier_path),
    }


@activity.defn
def run_langgraph(ref: dict) -> dict:
    """Run analysts → debate → judge from a staged dossier; stage the CatalystResult."""
    from trade_researcher.dataflows.config import run_config, set_config
    from trade_researcher.desk.runner import build_graph, build_llms, finalize_from_dossier

    config = build_default_config()
    config["results_dir"] = ref["results_dir"]
    set_config(config)
    dossier = _load_local_stage(ref["dossier_path"], ref["results_dir"])
    stage = _stage_dir(ref["results_dir"], ref["ticker"], ref["as_of"])
    result_path = stage / "result.pkl"
    try:
        quick, deep = build_llms(config)
        graph = build_graph(quick, deep, debate_rounds=1, judge_samples=int(config.get("judge_samples") or 1))
        with run_config(config):
            result = finalize_from_dossier(ref["ticker"], dossier, graph, config)
    except Exception as exc:  # noqa: BLE001 - match in-process analyze: record, do not raise forever
        from trade_researcher.desk.runner import CatalystResult

        result = CatalystResult(ref["ticker"], dossier=dossier, error=f"{type(exc).__name__}: {exc}")
    result_path.write_bytes(pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL))
    return {
        "ticker": ref["ticker"],
        "as_of": ref["as_of"],
        "results_dir": ref["results_dir"],
        "result_path": str(result_path),
        "error": result.error or "",
    }


@activity.defn(name="write_reports")
def write_desk_reports(ref: dict) -> str:
    """Write the usual report folder from a staged CatalystResult."""
    from trade_researcher.desk.report import write_reports

    result = _load_local_stage(ref["result_path"], ref["results_dir"])
    folder = write_reports(
        [result],
        ref["as_of"],
        ref["results_dir"],
        {ref["ticker"]: "temporal desk run"},
    )
    return str(folder)


@activity.defn
def run_slot_scan(inp: SlotScanInput) -> str:
    """Apply ``schedule.run_due`` (missed/failed/ran) for the current Denver slot."""
    from datetime import datetime

    from trade_researcher.desk.schedule import MT, run_due

    now = datetime.fromisoformat(inp.now_iso) if inp.now_iso else datetime.now(MT)

    def scan() -> None:
        # Slot scan body is invoked by CLI ``--slot`` / LaunchAgent today; the
        # activity records status via run_due. Full triage stays in that caller
        # until Schedule registration wires a dedicated scan callback.
        return None

    return run_due(now, scan, inp.results_dir)
