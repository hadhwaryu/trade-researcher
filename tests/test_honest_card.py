"""Honest card: provenance, source status, scenario drivers — chance math unchanged."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from tests.test_outlook import CALL, _result
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import provenance
from trade_researcher.desk.html_report import card_html, scenario_list
from trade_researcher.desk.schemas import CatalystCall, Scenario, derive
from trade_researcher.desk.signals import Dossier

_WHEN = datetime(2026, 11, 21, 19, 23, 36, tzinfo=ZoneInfo("America/Denver"))


def test_scenario_requires_drivers_field():
    s = Scenario(
        name="Beat", direction="up", probability_pct=60, move_pct=8,
        trigger="EPS above street", drivers="guidance raise + volume",
    )
    assert s.drivers == "guidance raise + volume"
    # Older fixtures without drivers still load.
    bare = Scenario(name="a", direction="flat", probability_pct=50, move_pct=0, trigger="t")
    assert bare.drivers == ""
    CatalystCall(**CALL)  # CALL has no drivers keys


def test_derive_unchanged_without_drivers():
    k = derive(CALL, 0.8, 7.3)
    assert k["p_up_pct"] == 25
    assert k["p_down_pct"] == 60
    assert k["expected_move_pct"] == -2.4


def test_classify_status_vocabulary():
    assert provenance.classify(available=False, note="options are a live snapshot; left out of a past-dated run") == "not_read"
    assert provenance.classify(available=False, note="reddit timeout") == "unavailable"
    assert provenance.classify(available=False, note="no listed options") == "empty"
    assert provenance.classify(available=True, note="", has_body=True) == "ok"
    assert provenance.classify(available=True, note="", has_body=False) == "empty"


def test_attach_provenance_assigns_ids_and_status():
    d = Dossier("AAA", "2026-10-06")
    d.social = {
        "stocktwits": Feed("StockTwits", True, {"msgs_per_day": 10}, posts=["hi"]),
        "reddit": Feed("Reddit", False, note="API down"),
    }
    d.blocks = {
        "options": Block("Options", False, note="options are a live snapshot; left out of a past-dated run"),
        "earnings": Block("Earnings", False, note="no earnings calendar for this symbol"),
    }
    rows = provenance.attach(d)
    assert [r["id"] for r in rows] == ["s1", "s2", "s3", "s4"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["StockTwits"]["status"] == "ok"
    assert by_name["Reddit"]["status"] == "unavailable"
    assert by_name["Options"]["status"] == "not_read"
    assert by_name["Earnings"]["status"] == "empty"
    # Idempotent.
    assert provenance.attach(d)[0]["id"] == "s1"


def test_gaps_say_unavailable_or_not_read():
    d = Dossier("AAA", "2026-10-06")
    d.social = {"reddit": Feed("Reddit", False, note="boom")}
    d.blocks = {"options": Block("Options", False, note="left out of a past-dated run")}
    provenance.attach(d)
    gaps = "\n".join(d.gaps())
    assert "unavailable" in gaps
    assert "not_read" in gaps
    assert "[s" in gaps


def test_gaps_say_empty_when_looked():
    d = Dossier("AAA", "2026-10-06")
    d.blocks = {"earnings": Block("Earnings", False, note="no earnings calendar for this symbol")}
    provenance.attach(d)
    assert any("empty" in g for g in d.gaps())


def test_successful_zero_content_feed_is_empty_not_ok():
    """R3/R6: HTTP success with {messages: 0} and no posts is looked-and-empty."""
    d = Dossier("AAA", "2026-10-06")
    d.social = {
        "stocktwits": Feed(
            "StockTwits", True, {"messages": 0},
            note="no messages for $AAA up to 2026-10-06"),
    }
    rows = provenance.attach(d)
    assert rows[0]["status"] == "empty"
    assert any("empty" in g for g in d.gaps())
    assert provenance.classify(available=False, note="no route to host") == "unavailable"


def test_scenario_list_shows_drivers_and_trigger():
    call = {
        "scenarios": [
            {"name": "Beat", "direction": "up", "probability_pct": 60, "move_pct": 10,
             "trigger": "EPS print", "drivers": "margin expand"},
            {"name": "Miss", "direction": "down", "probability_pct": 40, "move_pct": -8,
             "trigger": "cut guide", "drivers": "demand fade"},
        ],
    }
    html = scenario_list(call, {"scenario_probabilities": [60, 40]})
    assert "drivers margin expand" in html
    assert "if EPS print" in html
    assert "drivers demand fade" in html


def test_provenance_and_sources_escape_markup():
    r = _result()
    provenance.attach(r.dossier)
    r.dossier.social["stocktwits"].platform = "ST <script>"
    html = card_html(r, 1, run_settings={
        "as_of": "2026-10-06", "version": "0.1.0", "llm_provider": "deepseek",
        "quick_think_llm": "q", "deep_think_llm": "d", "vendors": ["ST <script>"],
    })
    body = html.split("</style>", 1)[-1]
    assert "<script>" not in body
    assert "&lt;script&gt;" in html
    assert "provenance-strip" in html
    assert "Sources" in html


def test_run_json_includes_run_settings(tmp_path, monkeypatch):
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk.report import write_reports

    monkeypatch.setattr(flow, "prices", lambda *_a, **_k: None)
    r = _result()
    folder = write_reports(
        [r], "2026-10-06", str(tmp_path), saved_at=_WHEN,
        config={"llm_provider": "deepseek", "quick_think_llm": "deepseek-flash",
                "deep_think_llm": "deepseek-v4-pro", "judge_samples": 2},
        debate_rounds=1,
    )
    payload = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    settings = payload["run_settings"]
    assert settings["as_of"] == "2026-10-06"
    assert settings["llm_provider"] == "deepseek"
    assert settings["quick_think_llm"] == "deepseek-flash"
    assert settings["deep_think_llm"] == "deepseek-v4-pro"
    assert settings["judge_samples"] == 2
    assert settings["debate_rounds"] == 1
    assert "version" in settings
    assert isinstance(settings["vendors"], list)
    assert isinstance(payload["tickers"], list)
    assert payload["tickers"][0]["ticker"] == "PCVX"
    page = (folder / "PCVX.html").read_text(encoding="utf-8")
    assert "provenance-strip" in page
    assert "Sources" in page
    md = (folder / "PCVX.md").read_text(encoding="utf-8")
    assert "## Sources" in md
    assert "[s" in md


def test_run_settings_has_no_secret_values(tmp_path, monkeypatch):
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk.report import write_reports

    monkeypatch.setattr(flow, "prices", lambda *_a, **_k: None)
    folder = write_reports([_result()], "2026-10-06", str(tmp_path), saved_at=_WHEN)
    raw = (folder / "run.json").read_text(encoding="utf-8").lower()
    for bad in ("sk-", "bearer ", "begin private", "api_key=", "massive_api"):
        assert bad not in raw
    settings = json.loads((folder / "run.json").read_text(encoding="utf-8"))["run_settings"]
    blob = json.dumps(settings).upper()
    assert "DEEPSEEK_API" not in blob
    assert "MASSIVE_API" not in blob


def test_legacy_run_json_list_still_loads(tmp_path):
    from trade_researcher.desk.dashboard import _setups_from_payload, list_runs

    root = tmp_path / "reports"
    folder = root / "2026-10-06_120000"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(
        json.dumps([{"ticker": "AAA", "setup": "Up · Setup"}]), encoding="utf-8")
    (folder / "report.html").write_text("<html></html>", encoding="utf-8")
    assert _setups_from_payload([{"ticker": "AAA", "setup": "Up · Setup"}])["Up · Setup"] == 1
    wrapped = {"run_settings": {"as_of": "2026-10-06"}, "tickers": [{"ticker": "BBB", "setup": "Down · Wait"}]}
    assert _setups_from_payload(wrapped)["Down · Wait"] == 1
    runs = list_runs(root)
    assert runs and runs[0]["setups"].get("Up · Setup") == 1


def test_list_runs_reads_wrapped_run_json(tmp_path):
    from trade_researcher.desk.dashboard import list_runs

    root = tmp_path / "reports"
    folder = root / "2026-10-07_130000"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps({
        "run_settings": {"as_of": "2026-10-07"},
        "tickers": [
            {"ticker": "BBB", "setup": "Down · Wait"},
            {"ticker": "CCC", "setup": "Up · Setup"},
        ],
    }), encoding="utf-8")
    (folder / "report.html").write_text("<html></html>", encoding="utf-8")
    runs = list_runs(root)
    assert runs and runs[0]["tickers"] == ["BBB", "CCC"]
    assert runs[0]["setups"].get("Down · Wait") == 1
    assert runs[0]["setups"].get("Up · Setup") == 1


def test_brief_scenarios_include_drivers():
    r = _result()
    r.call["scenarios"][0]["drivers"] = "margin expand"
    r.call["scenarios"][0]["trigger"] = "EPS print"
    from trade_researcher.desk.outlook import build
    card = build(r)
    joined = "\n".join(card.scenarios)
    assert "drivers margin expand" in joined
    assert "if EPS print" in joined


def test_card_shows_data_gaps_with_status_words():
    r = _result()
    r.dossier.social = {"reddit": Feed("Reddit", False, note="boom <b>x</b>")}
    r.dossier.blocks = {
        "options": Block("Options", False, note="left out of a past-dated run"),
        "earnings": Block("Earnings", False, note="no earnings calendar for this symbol"),
    }
    provenance.attach(r.dossier)
    html = card_html(r, 1)
    assert "data-gaps" in html
    assert "unavailable" in html
    assert "not_read" in html
    assert "empty" in html
    assert "<b>x</b>" not in html.split("</style>", 1)[-1]
    assert "&lt;b&gt;x&lt;/b&gt;" in html or "boom" in html


def test_sources_markdown_escapes_markup():
    d = Dossier("AAA", "2026-10-06")
    d.social = {"stocktwits": Feed("ST <script>alert(1)</script>", True, {"msgs_per_day": 1}, posts=["hi"])}
    provenance.attach(d)
    md = provenance.sources_markdown(d)
    assert "<script>" not in md
    assert "&lt;script&gt;" in md
    from trade_researcher.desk.report import _escape_md
    assert "<script>" not in _escape_md(d.gaps()[0] if d.gaps() else "")


def test_card_omits_provenance_without_settings():
    html = card_html(_result(), 1, run_settings=None)
    assert "provenance-strip" not in html
