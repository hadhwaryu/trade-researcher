"""R3 — watch starts DeskRunWorkflow instead of ThreadPoolExecutor.submit(_desk_run)."""

from __future__ import annotations

import inspect


def test_watch_desk_run_uses_temporal_client_not_thread_pool_submit():
    from trade_researcher.watch import loop

    src = inspect.getsource(loop.Watch._desk_run)
    assert "HUMAN TEMPORAL:" in src
    assert "start_from_verification" in src
    # Old in-process run_batch body stays as comments for comparison
    assert "#     results = run_batch" in src


def test_watch_may_still_queue_via_temporal_helper():
    from trade_researcher.temporal import watch_handoff

    assert callable(watch_handoff.start_from_verification)
