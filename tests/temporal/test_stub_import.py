"""Task 1: temporal package imports without talking to a server."""

from __future__ import annotations


def test_temporalio_is_installed():
    import temporalio

    assert temporalio.__name__ == "temporalio"


def test_trade_researcher_temporal_exports_task_queue():
    from trade_researcher import temporal

    assert temporal.TASK_QUEUE == "trade-researcher"
