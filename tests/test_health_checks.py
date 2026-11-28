"""Offline checks for ``desk.health`` roster and gap wording."""

from __future__ import annotations

from trade_researcher.desk import health


def test_reddit_keyless_check_uses_retired_note(monkeypatch):
    monkeypatch.setattr(health.social, "_hot_via_rss", lambda retry=True: None)
    monkeypatch.setattr(health.social, "_hot_rss_gap", "retired")
    check = health._reddit_keyless()
    assert check.status == "failed"
    assert "retired" in check.detail.lower()
    assert "REDDIT_CLIENT_ID" in check.detail and "REDDIT_CLIENT_SECRET" in check.detail


def test_street_check_ok_and_failed(monkeypatch):
    monkeypatch.setattr(
        health.street, "fetch",
        lambda *_a, **_k: {"available": True, "note": "Buy · 10 analysts, Yahoo", "n_analysts": 10},
    )
    ok = health._street()
    assert ok.source.startswith("Street")
    assert ok.status == "ok"
    assert "Buy" in ok.detail

    monkeypatch.setattr(
        health.street, "fetch",
        lambda *_a, **_k: {"available": False, "note": "Yahoo Finance request failed: Boom"},
    )
    bad = health._street()
    assert bad.status == "failed"
    assert "Yahoo" in bad.detail


def test_run_checks_includes_street_row(monkeypatch):
    class Immediate:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def submit(self, fn):
            class Fut:
                def result(self_inner):
                    return []

            return Fut()

        def map(self, fn, names, checks):
            return [health.Check(n, "ok", "stub") for n in names]

    monkeypatch.setattr(health, "ThreadPoolExecutor", Immediate)
    monkeypatch.setattr(health, "_massive", lambda: [])
    results = health.run_checks({"quick_think_llm": "x", "deep_think_llm": "y"})
    assert any(c.source.startswith("Street") for c in results)
