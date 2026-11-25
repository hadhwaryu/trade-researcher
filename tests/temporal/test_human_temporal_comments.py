"""R5 — replaced sites keep HUMAN TEMPORAL: comparison blocks (old code on top)."""

from __future__ import annotations

import inspect


def _assert_human_temporal(src: str) -> None:
    assert "HUMAN TEMPORAL:" in src
    assert "# try:" in src or "# for attempt" in src or "#     try:" in src


def test_analyze_has_human_temporal_block():
    from trade_researcher.desk import runner

    _assert_human_temporal(inspect.getsource(runner.analyze))


def test_watch_desk_run_has_human_temporal_block():
    from trade_researcher.watch import loop

    _assert_human_temporal(inspect.getsource(loop.Watch._desk_run))


def test_schedule_run_due_has_human_temporal_block():
    from trade_researcher.desk import schedule

    _assert_human_temporal(inspect.getsource(schedule.run_due))


def test_yahoo_yf_retry_has_human_temporal_block():
    from trade_researcher.dataflows.vendors.yahoo import common

    src = inspect.getsource(common.yf_retry)
    assert "HUMAN TEMPORAL:" in src
    assert "# for attempt in range" in src
    assert "#             time.sleep(delay)" in src
