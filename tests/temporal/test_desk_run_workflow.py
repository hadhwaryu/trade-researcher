"""R1, R2, R10, R11 — DeskRunWorkflow contracts (offline; no Temporal download)."""

from __future__ import annotations

import dataclasses
import inspect

from temporalio.common import RetryPolicy


def test_desk_run_input_is_compact_no_dossier_or_llm_blob():
    from trade_researcher.temporal.models import DeskRunInput

    fields = {f.name for f in dataclasses.fields(DeskRunInput)}
    assert fields == {"ticker", "as_of", "results_dir"}
    assert "dossier" not in fields
    assert "call" not in fields
    assert "state" not in fields


def test_desk_run_workflow_and_activities_are_importable():
    from temporalio.activity import _Definition

    from trade_researcher.temporal.activities import (
        collect_dossier,
        run_langgraph,
        write_desk_reports,
    )
    from trade_researcher.temporal.workflows import DeskRunWorkflow

    assert DeskRunWorkflow is not None
    assert collect_dossier is not None
    assert run_langgraph is not None
    assert write_desk_reports is not None
    assert _Definition.must_from_callable(write_desk_reports).name == "write_reports"


def test_desk_run_workflow_runs_activities_in_order():
    """R1: workflow source schedules collect → langgraph → write (no ephemeral server)."""
    from trade_researcher.temporal.workflows import DeskRunWorkflow

    src = inspect.getsource(DeskRunWorkflow.run)
    i_collect = src.index("collect_dossier")
    i_graph = src.index("run_langgraph")
    i_write = src.index("write_desk_reports")
    assert i_collect < i_graph < i_write


def test_desk_activity_retry_policy_configured():
    """R2: RetryPolicy allows multiple attempts for transient vendor/LLM failures."""
    from trade_researcher.temporal.workflows import desk_activity_retry

    policy = desk_activity_retry()
    assert isinstance(policy, RetryPolicy)
    assert policy.maximum_attempts >= 3
    src = inspect.getsource(
        __import__("trade_researcher.temporal.workflows", fromlist=["DeskRunWorkflow"]).DeskRunWorkflow.run
    )
    assert "desk_activity_retry" in src
    assert "retry_policy" in src


def test_workflow_modules_do_not_import_decision_math():
    """R10: decision stays out of the workflow sandbox module."""
    import importlib

    mod = importlib.import_module("trade_researcher.temporal.workflows")
    src = inspect.getsource(mod)
    assert "desk.decision" not in src
    assert "from trade_researcher.desk import decision" not in src
    assert "decision.decide" not in src


def test_analyze_keeps_human_temporal_comparison_comment():
    """R5: prior catch-and-drop remains as commented comparison above the live path."""
    from trade_researcher.desk import runner

    src = inspect.getsource(runner.analyze)
    assert "HUMAN TEMPORAL:" in src
    assert "# try:" in src
    assert "# except Exception" in src
