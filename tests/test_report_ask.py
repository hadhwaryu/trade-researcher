"""Ask about a saved run: local context only, mocked quick LLM."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trade_researcher.desk import report_ask


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "2026-10-07_174511"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(
        json.dumps([{"ticker": "NVDA", "setup": "Up / Setup", "usable_chance": 62}]),
        encoding="utf-8",
    )
    (folder / "NVDA.md").write_text(
        "# NVDA\nUp · Setup · usable 62%\n\nWatch $100.\n<script>x</script>\n",
        encoding="utf-8",
    )
    (folder / "summary.md").write_text("# Summary\nother names\n", encoding="utf-8")
    (folder / "secret.env").write_text("KEY=should-not-read\n", encoding="utf-8")
    (folder / "notes.txt").write_text("ignore me\n", encoding="utf-8")
    return folder


def test_gather_context_allowlists_ticker_files_only(tmp_path):
    folder = _folder(tmp_path)
    ctx = report_ask.gather_context(folder, "NVDA")
    assert "Up · Setup" in ctx
    assert "Watch $100" in ctx
    assert "usable 62%" in ctx or "62" in ctx
    assert "should-not-read" not in ctx
    assert "ignore me" not in ctx
    assert "other names" not in ctx  # summary skipped when ticker md exists


def test_gather_context_falls_back_to_summary_when_ticker_md_missing(tmp_path):
    folder = _folder(tmp_path)
    (folder / "NVDA.md").unlink()
    ctx = report_ask.gather_context(folder, "NVDA")
    assert "other names" in ctx
    assert "NVDA" in ctx or "run.json" in ctx.lower() or "Up / Setup" in ctx


def test_ask_rejects_empty_and_overlong_question(tmp_path):
    folder = _folder(tmp_path)
    root = tmp_path
    with pytest.raises(report_ask.AskError) as empty:
        report_ask.ask(root=root, run_id=folder.name, ticker="NVDA", question="  ", llm=object())
    assert empty.value.status == 400
    with pytest.raises(report_ask.AskError) as huge:
        report_ask.ask(
            root=root, run_id=folder.name, ticker="NVDA",
            question="x" * (report_ask.MAX_QUESTION_CHARS + 1), llm=object())
    assert huge.value.status == 400


def test_ask_rejects_bad_ticker_without_calling_llm(tmp_path):
    folder = _folder(tmp_path)

    class Boom:
        def invoke(self, *_a, **_k):
            raise AssertionError("LLM must not run")

    with pytest.raises(report_ask.AskError) as err:
        report_ask.ask(
            root=tmp_path, run_id=folder.name, ticker="../etc/passwd",
            question="Why Wait?", llm=Boom())
    assert err.value.status == 400


def test_ask_returns_model_answer_and_does_not_write_files(tmp_path):
    folder = _folder(tmp_path)
    before = (folder / "NVDA.md").read_text(encoding="utf-8")

    class Fake:
        def invoke(self, prompt, **_k):
            assert "do not invent" in prompt.lower() or "must not invent" in prompt.lower()
            assert "NVDA" in prompt
            return type("R", (), {"content": "Action is Setup because gates passed."})()

    out = report_ask.ask(
        root=tmp_path, run_id=folder.name, ticker="NVDA",
        question="What is the action?", llm=Fake())
    assert out["answer"] == "Action is Setup because gates passed."
    assert (folder / "NVDA.md").read_text(encoding="utf-8") == before
    assert not (folder / "ask.json").exists()


def test_ask_provider_error_is_clear(tmp_path):
    folder = _folder(tmp_path)

    class Broken:
        def invoke(self, *_a, **_k):
            raise RuntimeError("no key")

    with pytest.raises(report_ask.AskError) as err:
        report_ask.ask(
            root=tmp_path, run_id=folder.name, ticker="NVDA",
            question="Explain the kill", llm=Broken())
    assert err.value.status == 502
    assert "key" in err.value.message.lower() or "provider" in err.value.message.lower() or "llm" in err.value.message.lower()


def test_escape_answer_for_html():
    assert report_ask.escape_answer("<script>x</script>") == "&lt;script&gt;x&lt;/script&gt;"
