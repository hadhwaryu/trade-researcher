"""Worker entrypoint — polls ``trade-researcher`` for desk workflows."""

from __future__ import annotations

import asyncio
import concurrent.futures

from temporalio.client import Client
from temporalio.worker import Worker

from trade_researcher.temporal import TASK_QUEUE
from trade_researcher.temporal.activities import (
    collect_dossier,
    run_langgraph,
    run_slot_scan,
    write_desk_reports,
)
from trade_researcher.temporal.workflows import DeskRunWorkflow, SlotScanWorkflow


async def run_worker(target_host: str = "localhost:7233") -> None:
    client = await Client.connect(target_host)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as activity_executor:
        worker = Worker(
            client,
            task_queue=TASK_QUEUE,
            workflows=[DeskRunWorkflow, SlotScanWorkflow],
            activities=[collect_dossier, run_langgraph, write_desk_reports, run_slot_scan],
            activity_executor=activity_executor,
        )
        await worker.run()


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
