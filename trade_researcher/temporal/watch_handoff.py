"""Watch → DeskRunWorkflow handoff (R3)."""

from __future__ import annotations

from trade_researcher.temporal.client import start_desk_run_sync
from trade_researcher.temporal.models import DeskRunInput


def start_from_verification(ticker: str, as_of: str, results_dir: str, *, wait: bool = False) -> str:
    """Start a durable desk run for a watch alert (default fire-and-forget)."""
    return start_desk_run_sync(
        DeskRunInput(ticker=ticker, as_of=as_of, results_dir=results_dir),
        wait=wait,
    )
