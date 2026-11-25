"""Compact Temporal payloads — never put dossiers or LLM prose here."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeskRunInput:
    """Workflow / activity argument: ticker, as-of date, reports root only."""

    ticker: str
    as_of: str
    results_dir: str


@dataclass(frozen=True)
class SlotScanInput:
    """One Denver slot fire: results root + optional ISO timestamp for run_due."""

    results_dir: str
    now_iso: str = ""
