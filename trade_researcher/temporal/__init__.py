"""Temporal control plane for durable desk runs (Phase 1).

Runtime needs ``temporal server start-dev`` plus a worker process. The Cursor
Temporal plugin/skill is not part of this runtime.
"""

from __future__ import annotations

TASK_QUEUE = "trade-researcher"

__all__ = ["TASK_QUEUE"]
