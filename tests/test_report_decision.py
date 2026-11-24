"""summary.md and the ticker file lead with the code decision, not a second rank."""

import json
from types import SimpleNamespace

import pandas as pd

from tests.test_outlook import CALL, _result
from trade_researcher.desk.decision import Gate
from trade_researcher.desk.report import disagreement_line, judgment_sentence
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import derive

_ESSAY = "ESSAYTOKEN the judge explains the move in prose"


def _dec(**kw):
    base = {"display_setup": "Down · Wait (2/3)", "action": "Wait", "act_up": 42,
            "gates": [Gate("Chance", False, "58% (need ≤40)")],
            "usable_text": lambda: "42% usable up", "target_text": lambda: "$60.00",
            "chance_recipe": "", "usable_recipe": ""}
    base.update(kw)
    return SimpleNamespace(**base)


def _card(dec):
    return SimpleNamespace(decision=dec)


def test_the_summary_line_names_a_failed_gate_only_when_it_is_not_a_setup():
    wait = judgment_sentence(_card(_dec()))
    assert wait == ("Down · Wait (2/3). 42% usable up. Target $60.00. "
                    "Failed: Chance 58% (need ≤40).")
    setup = judgment_sentence(_card(_dec(
        display_setup="Down · Setup (3/3)", action="Setup",
        gates=[Gate("Chance", False, "58% (need ≤40)")],
        usable_text=lambda: "35% usable up")))
    assert setup == "Down · Setup (3/3). 35% usable up. Target $60.00."
    assert "Failed:" not in setup
    crowded = judgment_sentence(_card(_dec(
        display_setup="Up · Crowded (2/3)", action="Crowded", act_up=61,
        gates=[Gate("Chance", True, "61% ≥ 60"), Gate("Evidence", False, "40/100 (need ≥50)")],
        usable_text=lambda: "55% usable up", target_text=lambda: "$10.00")))
    assert "Failed: Evidence 40/100 (need ≥50)." in crowded


def test_disagreement_line_names_the_usable_chance():
    down_code = _dec(act_up=35, usable_text=lambda: "35% usable up")
    call = {"near_term": {"direction": "up", "probability_pct": 80, "why": _ESSAY}}
    line = disagreement_line(down_code, call, {})
    assert line == ("The judge's near-term read is up (80%). "
                    "The number that counts is 35% usable up.")
    assert _ESSAY not in line
    assert disagreement_line(down_code, {"near_term": {"direction": "down", "probability_pct": 70}}, {}) is None
    flat = _dec(act_up=50, usable_text=lambda: "50% usable up")
    assert disagreement_line(flat, call, {}) is None
    assert disagreement_line(down_code, {"near_term": {"direction": "flat", "probability_pct": 80}}, {}) is None


def test_disagreement_line_does_not_copy_the_judge_essay():
    call = {**CALL, "near_term": {**CALL["near_term"], "direction": "up", "probability_pct": 80, "why": _ESSAY}}
    r = _result(similar_10d_n=20, similar_10d_up_pct=25, similar_10d_median_pct=-4.0,
                similar_10d_p25_pct=-8.0, similar_10d_p75_pct=-1.0)
    r.state = {"call": call, "trend_report": "trend notes that belong in the appendix"}
    r.derived = derive(call, r.dossier.coverage, 7.3)
    dec = r.outlook.decision
    assert dec.act_up <= 45 and call["near_term"]["direction"] == "up"
    from trade_researcher.desk.report import _ticker_markdown

    text = _ticker_markdown(r)
    lead, _, appendix = text.partition("## Appendix")
    assert "The judge's near-term read is up (80%)." in lead
    assert f"The number that counts is {dec.usable_text()}." in lead
    assert _ESSAY not in lead
    assert "trend notes that belong in the appendix" in appendix


def test_ticker_file_leads_with_the_decision_and_appends_the_essays():
    from trade_researcher.desk.report import _ticker_markdown

    r = _result()
    r.state = {**r.state, "call_text": "the model essay", "trend_report": "trend notes",
               "debate": {"history": "bull versus bear"}}
    text = _ticker_markdown(r)
    dec = r.outlook.decision
    lead, _, appendix = text.partition("## Appendix")
    assert lead.index("## Decision") < lead.index("## Is the catalyst real?")
    assert lead.index("## Is the catalyst real?") < lead.index("## Would prove it wrong")
    assert f"{dec.display_setup}." in lead
    assert dec.usable_text() in lead
    assert "Failed: Chance 41% (need ≤40)." in lead
    assert "After similar weeks" in lead
    assert "usable 47%" in lead
    assert "VERIFIED (75/100)" in lead
    assert "Primary source" in lead
    assert "close above $72" in lead
    assert "the model essay" not in lead
    assert "trend notes" in appendix
    assert "bull versus bear" in appendix
    assert "the model essay" in appendix


def test_markdown_does_not_rank_by_edge():
    from trade_researcher.desk.report import _summary_markdown, _ticker_markdown, summary_rows

    r = _result()
    text = _ticker_markdown(r)
    summary = _summary_markdown("2026-10-06", summary_rows([r]), None, _empty_review())
    for blob in (text, summary):
        assert "0.4 × verified" not in blob
        assert "rank score" not in blob
    assert "## Catalyst briefs" not in summary
    assert "## In plain words" not in summary


def test_summary_is_the_table_and_one_line_per_ticker():
    from trade_researcher.desk.report import _summary_markdown, summary_rows

    r = _result()
    text = _summary_markdown("2026-10-06", summary_rows([r]), {"AMD": "volume spike"}, _empty_review())
    assert text.startswith("# Trade Researcher — 2026-10-06")
    assert "| # | Ticker | Price | Decision |" in text
    assert "## The call" in text
    line = next(row for row in text.splitlines() if row.startswith("- **PCVX**"))
    assert line == ("- **PCVX**: Down · Wait (2/3). 47% usable up. Target —. "
                    "Failed: Chance 41% (need ≤40).")
    assert "## Catalyst briefs" not in text
    assert "- AMD: volume spike" in text
    assert "## Past calls" in text


def test_summary_includes_how_often_each_label_was_right():
    from trade_researcher.desk.track import Review

    scored = Review(scored=[
        {"action": "Setup", "hit": True, "p_up": 70, "rose": True},
        {"action": "Setup", "hit": False, "p_up": 70, "rose": False},
        {"action": "Wait", "hit": True, "p_up": 40, "rose": False},
    ])
    text = scored.decision_record()
    assert "- Setup: 2 calls, 50% went their way" in text
    assert "- Wait: 1 call, 100% went their way" in text
    waiting = Review(pending=2)
    assert "10 sessions old" in waiting.decision_record()
    assert "No calls saved yet." in Review().decision_record()


def test_a_failed_run_does_not_invent_a_decision(tmp_path, monkeypatch):
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk.report import write_reports

    monkeypatch.setattr(flow, "prices", lambda *_a, **_k: None)
    failed = CatalystResult("ZZZ", error="ValueError: boom")
    folder = write_reports([failed], "2026-11-21", str(tmp_path))
    summary = (folder / "summary.md").read_text(encoding="utf-8")
    ticker = (folder / "ZZZ.md").read_text(encoding="utf-8")
    assert "- **ZZZ**: ValueError: boom" in summary
    assert "usable up" not in summary
    assert "**Run failed:** ValueError: boom" in ticker
    assert "## Decision" not in ticker


def test_written_summary_includes_a_scored_label(tmp_path, monkeypatch):
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk import track
    from trade_researcher.desk.report import write_reports

    def fetch(ticker, _today):
        if ticker != "HIST":
            return None
        closes = [100.0 + i for i in range(30)]
        return pd.DataFrame({"Date": pd.bdate_range("2026-09-01", periods=len(closes)), "Close": closes})

    monkeypatch.setattr(flow, "prices", fetch)
    target = track.path(str(tmp_path))
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps({
        "ticker": "HIST", "as_of": "2026-09-01", "close": 100.0, "setup": "Up · Setup",
        "action": "Setup", "p_up": 70, "prior": 54, "sentiment": 0, "evidence": 50,
        "catalyst_type": "news", "sources": ["by request"],
    }) + "\n", encoding="utf-8")
    folder = write_reports([_result()], "2026-11-21", str(tmp_path))
    text = (folder / "summary.md").read_text(encoding="utf-8")
    assert "- Setup: 1 call, 100% went their way" in text
    assert "## Catalyst briefs" not in text


def _empty_review():
    from trade_researcher.desk.track import Review

    return Review()
