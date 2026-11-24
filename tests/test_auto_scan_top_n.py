"""Auto-scan top-N: default deep cap, --top, no padding, empty result, slot wiring."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from trade_researcher import cli
from trade_researcher.watch.triggers import Trigger
from trade_researcher.watch.verify import Check, Verification, judge

runner = CliRunner()


def _qualifying(ticker: str, sources: tuple[str, ...] = ("Massive news",)) -> Verification:
    triggers = [Trigger(ticker, s, "h", f"k-{ticker}-{i}") for i, s in enumerate(sources)]
    checks = {
        "social": Check(False, ""),
        "news": Check(True, "news"),
        "filing": Check(False, ""),
        "price": Check(True, "price", {"change_pct": 3.0, "price": 25.0}),
        "float": Check(False, ""),
        "whale": Check(False, ""),
    }
    v = Verification(ticker, triggers, checks)
    judge(v)
    return v


def _noise(ticker: str) -> Verification:
    triggers = [Trigger(ticker, "StockTwits trending", "h", f"k-{ticker}")]
    checks = {
        "social": Check(False, ""),
        "news": Check(False, ""),
        "filing": Check(False, ""),
        "price": Check(True, "price", {"change_pct": 0.2, "price": 25.0}),
        "float": Check(False, ""),
        "whale": Check(False, ""),
    }
    v = Verification(ticker, triggers, checks)
    judge(v)
    return v


def _patch_scan_deps(monkeypatch, tmp_path: Path, triaged, cheap: int = 0):
    class FakeWatch:
        def __init__(self, *a, **k):
            pass

        def scan(self, deep, max_checks=40):
            self.deep = deep
            FakeWatch.last_deep = deep
            return list(triaged), cheap

        def log_folder(self):
            return tmp_path

    class _Review:
        def summary(self):
            return "ok"

    monkeypatch.setattr("trade_researcher.watch.loop.Watch", FakeWatch)
    monkeypatch.setattr("trade_researcher.desk.track.review", lambda *a, **k: _Review())
    monkeypatch.setattr(cli, "load_watchlist", lambda *a, **k: [])
    monkeypatch.setattr(cli, "show", lambda *a, **k: None)
    monkeypatch.setattr(cli, "write_reports", lambda *a, **k: tmp_path)
    monkeypatch.setattr(cli, "_open", lambda *a, **k: None)
    monkeypatch.setattr(
        cli,
        "run_config",
        lambda *a, **k: {
            "results_dir": str(tmp_path),
            "llm_provider": "deepseek",
            "quick_think_llm": "q",
            "deep_think_llm": "d",
            "watchlist_file": None,
            "data_cache_dir": str(tmp_path / "cache"),
        },
    )
    return FakeWatch


def test_no_ticker_scan_defaults_to_top_5(monkeypatch):
    seen: dict[str, int] = {}

    def fake_scan(deep, *a, **k):
        seen["deep"] = deep

    monkeypatch.setattr(cli, "scan", fake_scan)
    result = runner.invoke(cli.app, [])
    assert result.exit_code == 0, result.output
    assert seen["deep"] == 5


def test_top_flag_caps_deep_runs(monkeypatch):
    seen: dict[str, int] = {}

    def fake_scan(deep, *a, **k):
        seen["deep"] = deep

    monkeypatch.setattr(cli, "scan", fake_scan)
    result = runner.invoke(cli.app, ["--top", "3"])
    assert result.exit_code == 0, result.output
    assert seen["deep"] == 3


def test_fewer_qualifiers_than_top_does_not_pad(monkeypatch, tmp_path, capsys):
    a, b = _qualifying("AAA"), _qualifying("BBB")
    noise = _noise("ZZZ")
    triaged = [(a, "deep"), (b, "deep"), (noise, "skipped: nothing confirms it")]
    _patch_scan_deps(monkeypatch, tmp_path, triaged)
    batch: list[list[str]] = []

    def fake_batch(names, *a, **k):
        batch.append(list(names))
        return []

    monkeypatch.setattr(cli, "run_batch", fake_batch)
    cli.scan(deep=5, parallel=1, rounds=1, save=False, provider=None, quick=None, deep_model=None)
    assert batch == [["AAA", "BBB"]]
    out = capsys.readouterr().out
    assert "AAA" in out and "BBB" in out
    assert out.count("full analysis") == 2 or "Deep runs" in out


def test_zero_qualifiers_says_so_and_runs_no_tickers(monkeypatch, tmp_path, capsys):
    noise = _noise("ZZZ")
    triaged = [(noise, "skipped: nothing confirms it")]
    _patch_scan_deps(monkeypatch, tmp_path, triaged)
    called = []

    def fake_batch(names, *a, **k):
        called.append(list(names))
        return []

    monkeypatch.setattr(cli, "run_batch", fake_batch)
    cli.scan(deep=5, parallel=1, rounds=1, save=False, provider=None, quick=None, deep_model=None)
    assert called == []
    out = capsys.readouterr().out
    assert "Nothing worth a deep run" in out


def test_due_slot_runs_scan_with_same_top_cap(monkeypatch, tmp_path):
    """R3: a due --slot starts one scan with the CLI top-N cap, not watch mode."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    mt = ZoneInfo("America/Denver")
    # A weekday 9:00 Denver slot time (within the 20-minute window).
    due = datetime(2026, 11, 20, 9, 5, tzinfo=mt)  # Friday

    seen: dict = {}

    def fake_scan(deep, *a, **k):
        seen["deep"] = deep
        seen["scan"] = True

    def boom_watch(*a, **k):
        raise AssertionError("watch mode must not run for --slot")

    monkeypatch.setattr(cli, "scan", fake_scan)
    monkeypatch.setattr(cli, "watch_loop", boom_watch)
    monkeypatch.setattr(
        cli,
        "run_config",
        lambda *a, **k: {
            "results_dir": str(tmp_path),
            "llm_provider": "deepseek",
            "quick_think_llm": "q",
            "deep_think_llm": "d",
        },
    )

    class _Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return due if tz is None else due

    # _run_slot calls datetime.now(MT) from the cli module binding.
    monkeypatch.setattr(cli, "datetime", _Frozen)
    result = runner.invoke(cli.app, ["--slot", "--top", "4"])
    assert result.exit_code == 0, result.output
    assert seen.get("scan") is True
    assert seen.get("deep") == 4
