"""Temporal client helpers — start desk workflows."""

from __future__ import annotations

import asyncio
import uuid

from temporalio.client import Client

from trade_researcher.dataflows.symbols import safe_ticker_component
from trade_researcher.temporal import TASK_QUEUE
from trade_researcher.temporal.models import DeskRunInput
from trade_researcher.temporal.workflows import DeskRunWorkflow


async def connect(target_host: str = "localhost:7233") -> Client:
    return await Client.connect(target_host)


async def start_desk_run(
    inp: DeskRunInput,
    *,
    target_host: str = "localhost:7233",
    wait: bool = True,
) -> str:
    """Start (and optionally await) a DeskRunWorkflow for one ticker."""
    client = await connect(target_host)
    safe = safe_ticker_component(inp.ticker)
    # Unique id so watch re-alerts / same-day reruns do not collide.
    workflow_id = f"desk-run:{safe}:{inp.as_of}:{uuid.uuid4().hex[:8]}"
    handle = await client.start_workflow(
        DeskRunWorkflow.run,
        inp,
        id=workflow_id,
        task_queue=TASK_QUEUE,
    )
    if not wait:
        return handle.id
    return await handle.result()


def start_desk_run_sync(inp: DeskRunInput, *, target_host: str = "localhost:7233", wait: bool = True) -> str:
    return asyncio.run(start_desk_run(inp, target_host=target_host, wait=wait))


__all__ = ["TASK_QUEUE", "connect", "start_desk_run", "start_desk_run_sync"]
