"""DeskRunWorkflow — durable collect → LangGraph → write (R1, R2, R10)."""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from trade_researcher.temporal.activities import (
        collect_dossier,
        run_langgraph,
        run_slot_scan,
        write_desk_reports,
    )
    from trade_researcher.temporal.models import DeskRunInput, SlotScanInput


def desk_activity_retry() -> RetryPolicy:
    """Retry transient vendor/LLM failures without re-driving the whole CLI."""
    return RetryPolicy(
        initial_interval=timedelta(seconds=1),
        backoff_coefficient=2.0,
        maximum_interval=timedelta(seconds=60),
        maximum_attempts=5,
    )


@workflow.defn
class DeskRunWorkflow:
    """One ticker through the desk; activity results stay path-refs, not dossiers."""

    @workflow.run
    async def run(self, inp: DeskRunInput) -> str:
        policy = desk_activity_retry()
        timeout = timedelta(minutes=30)
        collected = await workflow.execute_activity(
            collect_dossier,
            inp,
            start_to_close_timeout=timeout,
            retry_policy=policy,
        )
        analyzed = await workflow.execute_activity(
            run_langgraph,
            collected,
            start_to_close_timeout=timeout,
            retry_policy=policy,
        )
        return await workflow.execute_activity(
            write_desk_reports,
            analyzed,
            start_to_close_timeout=timeout,
            retry_policy=policy,
        )


@workflow.defn
class SlotScanWorkflow:
    """Weekday slot: run_due semantics (grace → missed) then scan (R4)."""

    @workflow.run
    async def run(self, inp: SlotScanInput) -> str:
        return await workflow.execute_activity(
            run_slot_scan,
            inp,
            start_to_close_timeout=timedelta(minutes=45),
            retry_policy=desk_activity_retry(),
        )
