"""The catalyst brief: timeline, verification ladder, edge, rating and the base rate, all in code."""

import pandas as pd

from trade_researcher.dataflows.sources import flow
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk.outlook import build, level, rating
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import CatalystCall, derive
from trade_researcher.desk.signals import Dossier, compute_signals

CALL = {
    "headline": "Vaxcyte raises $1B a day after its Phase 3 win",
    "blip": "b", "whats_happening": "Up 30.7% on the trial, then down 9.6% on the raise.",
    "under_the_radar": "New-share supply.", "primary_catalyst": "Q3 report", "catalyst_date": "2026-11-03",
    "horizon_days": 28, "horizon_reason": "r", "conviction": 60,
    "scenarios": [
        {"name": "Dilution breaks $62", "direction": "down", "probability_pct": 40, "move_pct": -12, "trigger": "a"},
        {"name": "Holds the range", "direction": "down", "probability_pct": 20, "move_pct": -4, "trigger": "b"},
        {"name": "Vol crush", "direction": "flat", "probability_pct": 15, "move_pct": 0, "trigger": "c"},
        {"name": "Reclaims $72", "direction": "up", "probability_pct": 25, "move_pct": 13, "trigger": "d"},
    ],
    "near_term": {"sessions": 3, "direction": "down", "probability_pct": 65, "move_low_pct": -2, "move_high_pct": -6,
                  "why": "Offering supply."},
    "watch": ["$62", "$72"], "invalidation": "close above $72",
}


def _result(**price):
    d = Dossier("PCVX", "2026-10-06", name="Vaxcyte, Inc.")
    d.social = {"stocktwits": Feed("StockTwits", True, {"msgs_per_day": 67, "bull_share_labelled": 0.25},
                                   timeline=[{"at": "2026-10-06T14:00Z", "kind": "social", "source": "StockTwits",
                                              "text": "busiest hour"}])}
    d.blocks = {
        "massive_news": Block("n", True, {"articles": 4}, timeline=[
            {"at": "2026-10-05T11:05:00Z", "kind": "wire", "source": "GlobeNewswire Inc.",
             "text": "Vaxcyte Announces Positive Phase 3 Results", "tickers": 1},
            {"at": "2026-10-05T13:00:00Z", "kind": "media", "source": "Barron's", "text": "Vaxcyte soars", "tickers": 1},
            {"at": "2026-10-06T12:00:00Z", "kind": "media", "source": "WSJ", "text": "Vaxcyte raise", "tickers": 2},
            {"at": "2026-10-06T15:00:00Z", "kind": "media", "source": "Zacks", "text": "10 stocks", "tickers": 9},
        ]),
        "sec": Block("s", True, {"offering_filings": 2}, timeline=[
            {"at": "2026-10-05T20:10:00.000Z", "kind": "primary", "source": "SEC 424B5", "text": "prospectus"}]),
        "earnings": Block("e", True, {"days_to_report": 28}, timeline=[
            {"at": "2026-11-03", "kind": "scheduled", "source": "Earnings", "text": "next quarterly report"}]),
        "options": Block("o", True, {"unusual_premium_usd": 557_000, "largest_unusual_premium_usd": 270_000,
                                     "implied_move_nearest_pct": 7.3}),
        "price": Block("p", True, {"close": 66.7, "ret_1d_pct": -9.6, "ret_5d_pct": 18.0, "ret_20d_pct": 25.0,
                                   "volume_vs_20d_avg": 4.6, "last_big_move_pct": 30.7, "last_big_move_sessions_ago": 1,
                                   "after_big_up_n": 10, "after_big_up_3d_same_pct": 40,
                                   "after_big_up_3d_avg_pct": -1.0, "after_big_up_5d_avg_pct": -2.0, **price},
                       timeline=[{"at": "2026-10-05", "kind": "market", "source": "Price", "text": "+30.7%"}]),
    }
    compute_signals(d)
    r = CatalystResult("PCVX", dossier=d, state={"call": CALL})
    r.derived = derive(CALL, d.coverage, 7.3)
    return r


def test_the_timeline_runs_oldest_first_and_includes_what_is_ahead():
    brief = _result().outlook
    sources = [m.source for m in brief.timeline]
    assert sources[0] == "GlobeNewswire Inc." and sources[-1] == "Earnings"
    assert sources.index("SEC 424B5") < sources.index("StockTwits")
    lines = dict(brief.sections())["WHEN IT SHOWED UP (Mountain Time, oldest first)"]
    assert lines[0].startswith("Oct 5 5:05 AM") and lines[-1].startswith("Nov 3 (ahead)")


def test_verification_ladder_scores_each_rung():
    brief = _result().outlook
    items = {i.label: i for i in brief.verification}
    assert items["Primary source"].points == 40                       # the 424B5
    assert items["Independent coverage"].points == 15                 # Barron's and WSJ; the 9-ticker roundup is not
    assert items["Market reaction"].points == 20                      # a big day and a $270K bet
    assert items["Crowd and consumers"].points == 0
    assert brief.verified == 75 and brief.level == "VERIFIED"


def test_edge_is_itemized_and_the_base_rate_counts_when_it_agrees():
    brief = _result().outlook
    items = {i.label: i for i in brief.edge_items}
    assert items["Odds lean"].points == 28                            # 35 points of lean, out of 50 for full
    assert items["Expected move"].points == 10                        # -2.4% of 5%
    assert items["Next-sessions call"].points == 10                   # 65% of 80%
    assert items["Base rate agrees"].points == 10                     # it kept going only 40% of the time: a fade
    assert items["Conviction"].points == 6
    assert brief.edge == 64 and brief.rating == "Strong setup"
    assert brief.score == round(0.4 * 75 + 0.6 * 64)


def test_the_brief_reads_as_a_story():
    sections = dict(_result().outlook.sections())
    assert list(sections)[:3] == ["DECISION", "SENTIMENT BOARD", "WHAT HAPPENED"]
    assert sections["WHAT HAPPENED"][0] == "Vaxcyte raises $1B a day after its Phase 3 win"
    assert sections["SENTIMENT BOARD"][-1].startswith("Overall ")
    assert sections["INTO THE CATALYST — by Nov 3 (28 days)"][1].startswith("40% · down -12% · Dilution breaks $62")


def test_ratings_read_both_scores():
    assert rating(75, 64) == "Strong setup" and rating(55, 45) == "Good setup"
    assert rating(20, 50) == "Speculative" and rating(80, 20) == "Real catalyst, no clear edge"
    assert rating(20, 20) == "Weak"
    assert level(70) == "VERIFIED" and level(14) == "UNCONFIRMED"


def test_a_call_without_the_new_fields_still_builds():
    old = {k: v for k, v in CALL.items() if k not in ("headline", "near_term")}
    CatalystCall(**old)                                              # the schema accepts it
    r = _result()
    r.state = {"call": old}
    brief = r.outlook
    assert brief.headline == "Q3 report (2026-11-03)" and brief.near == ""
    r.state = {}
    assert build(r) is None and r.rank_score == -1.0


def test_followthrough_counts_what_came_after_big_days():
    # Five +10% days, each followed by three +1% days.
    path = [100.0]
    for _ in range(5):
        path += [path[-1] * 1.10] + [path[-1] * 1.10 * 1.01 ** i for i in (1, 2, 3)] + [path[-1] * 1.10 * 1.01 ** 3] * 4
    out = flow.followthrough(pd.Series(path), threshold=0.05)
    assert out["after_big_up_n"] >= 4 and out["after_big_up_3d_same_pct"] == 100
    assert out["after_big_up_3d_avg_pct"] == 3.0


def test_late_evening_posts_are_not_ahead_and_duplicates_show_once():
    r = _result()
    d = r.dossier
    d.social["stocktwits"].timeline.append({"at": "2026-10-07T00:39:00Z", "kind": "social", "source": "StockTwits",
                                            "text": "evening post"})        # Oct 6 18:39 Mountain
    d.blocks["sec"].timeline.append(dict(d.blocks["sec"].timeline[0]))      # the same filing twice
    lines = dict(r.outlook.sections())["WHEN IT SHOWED UP (Mountain Time, oldest first)"]
    assert any(line.startswith("Oct 6 6:39 PM") and "(ahead)" not in line for line in lines)
    assert sum("SEC 424B5" in line for line in lines) == 1


def test_yahoo_outlets_count_toward_coverage():
    from trade_researcher.dataflows.sources import events

    text = ("## PCVX News:\n\n### Vaxcyte soars (source: Barron's, 2026-10-05 14:00 UTC)\n\n"
            "### Vaxcyte raise (source: The Wall Street Journal, 2026-10-06 13:00 UTC)\n")
    events_news = events.get_news_yfinance
    try:
        events.get_news_yfinance = lambda *a: text
        block = events.news("PCVX", "2026-10-06")
    finally:
        events.get_news_yfinance = events_news
    assert [e["source"] for e in block.timeline] == ["Barron's", "The Wall Street Journal"]
    assert block.metrics["articles"] == 2 and block.metrics["source"] == "yahoo"
    r = _result()
    r.dossier.blocks["news"] = block
    coverage = {i.label: i for i in r.outlook.verification}["Independent coverage"]
    assert coverage.detail.startswith("3 outlets") and coverage.points == 20   # Barron's twice, WSJ, Zacks no


def test_the_base_rate_matches_the_size_of_the_latest_move():
    # A volatile stock: 12% days are common, so a 9% drop is not a 2.5-sd day, yet it gets a base rate.
    import numpy as np

    rng = np.random.default_rng(0)
    close = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.05, 600)))
    close.iloc[-1] = close.iloc[-2] * 0.91
    frame = pd.DataFrame({"Date": pd.date_range("2024-01-01", periods=600), "Open": close, "High": close * 1.01,
                          "Low": close * 0.99, "Close": close, "Volume": 1e6})
    m = flow.price_action("X", frame, None).metrics
    assert m["last_big_move_pct"] == -9.0 and m["after_big_down_n"] >= 4


def _run(p_down, p_up, near_dir="down", near_p=60):
    call = {**CALL, "scenarios": [
        {"name": "Down", "direction": "down", "probability_pct": p_down, "move_pct": -10, "trigger": "a"},
        {"name": "Up", "direction": "up", "probability_pct": p_up, "move_pct": 10, "trigger": "b"},
        {"name": "Flat", "direction": "flat", "probability_pct": 100 - p_down - p_up, "move_pct": 0, "trigger": "c"}],
        "near_term": {**CALL["near_term"], "direction": near_dir, "probability_pct": near_p}}
    return call


def test_consensus_averages_the_runs_and_keeps_the_closest_text():
    from trade_researcher.desk.schemas import consensus

    runs = [_run(60, 20, near_p=70), _run(40, 30, near_p=60), _run(50, 25, near_p=50)]
    chosen, k = consensus(runs, 1.0, None)
    assert (k["p_down_pct"], k["p_up_pct"]) == (50, 25) and k["judge_runs"] == 3
    assert chosen is runs[2]                                              # the run nearest the average
    assert k["near_probability_pct"] == 60 and not k["split"] and k["lean_spread_pts"] == 30


def test_runs_leaning_opposite_ways_halve_the_edge():
    from trade_researcher.desk.schemas import consensus

    r = _result()
    call, r.derived = consensus([_run(70, 10), _run(10, 70, near_dir="up")], r.dossier.coverage, None)
    r.state = {"call": call}
    assert r.derived["split"]
    brief = r.outlook
    assert any("Judges split" in note for note in brief.edge_notes)
    assert brief.edge == sum(i.points for i in brief.edge_items) // 2
    assert "the judge runs disagreed" in brief.near


def test_roundups_and_sector_headlines_are_not_about_the_company():
    from trade_researcher.desk.outlook import names_company

    assert names_company("Vaxcyte soars on Phase 3", "PCVX", "Vaxcyte, Inc.")
    assert names_company("PCVX hits a 52-week high", "PCVX", "Vaxcyte, Inc.")
    assert not names_company("Constellation Energy leads the S&P 500 to a record", "STX", "Seagate Technology")
    assert not names_company("Biotech stocks tumble", "PCVX", "Vaxcyte, Inc.")


def test_an_earnings_8k_is_a_primary_source(monkeypatch):
    from trade_researcher.dataflows.sources import events

    recent = {"form": ["8-K"], "filingDate": ["2026-10-06"], "items": ["2.02,7.01,9.01"],
              "primaryDocDescription": [""], "acceptanceDateTime": ["2026-10-06T20:05:00.000Z"],
              "accessionNumber": ["0000016918-26-000123"], "primaryDocument": ["stz-8k.htm"]}
    monkeypatch.setattr(events.sec_edgar, "cik_for", lambda t: "0000016918")
    monkeypatch.setattr(events.sec_edgar, "_fetch_json", lambda url: {"filings": {"recent": recent}})
    block = events.sec_filings("STZ", "2026-10-06")
    assert [(e["kind"], e["text"]) for e in block.timeline] == [("primary", "2.02 results of operations (earnings)")]
    assert "sec.gov/Archives/edgar/data/16918/" in block.timeline[0]["url"]
    assert "stz-8k.htm" in block.timeline[0]["url"]
    r = _result()
    r.dossier.blocks["sec"] = block                 # accepted 20:05 UTC; at 20:18 New York it would be 00:18 UTC
    block.timeline[0]["at"] = "2026-10-07T00:18:00.000Z"
    assert {i.label: i for i in r.outlook.verification}["Primary source"].points == 40


def test_an_8k_the_watch_loop_caught_counts_as_a_primary_source():
    from datetime import UTC, datetime

    from trade_researcher.watch.triggers import Trigger
    from trade_researcher.watch.verify import Verification

    r = _result()
    r.dossier.blocks["sec"].timeline.clear()
    r.dossier.blocks["massive_news"].timeline = [e for e in r.dossier.blocks["massive_news"].timeline
                                                 if e["kind"] != "wire"]
    assert r.outlook.catalyst_type == "scheduled"           # nothing filed: the earnings date is the story
    flag = Trigger("PCVX", "SEC 8-K", "8-K by Vaxcyte: 1.01 material agreement signed", "sec:1",
                   at=datetime(2026, 10, 7, 4, 48, tzinfo=UTC))
    brief = build(r, Verification("PCVX", [flag], {}))
    primary = {i.label: i for i in brief.verification}["Primary source"]
    assert primary.points == 40 and "1.01" in primary.detail


def test_what_a_live_run_already_saw_is_not_ahead():
    from datetime import UTC, datetime

    from trade_researcher.desk.outlook import Moment

    day = datetime(2026, 10, 6)
    flag = Moment(datetime(2026, 10, 7, 4, 48, tzinfo=UTC), True, "flag", "Flagged by SEC 8-K", "8-K")  # 10:48 PM MDT
    assert flag.when(day) == "Oct 6 10:48 PM (ahead)"                                         # a past-dated run
    assert flag.when(day, seen_until=datetime(2026, 10, 7, 4, 49, tzinfo=UTC)) == "Oct 6 10:48 PM"  # live
    report = Moment(datetime(2026, 10, 27), False, "scheduled", "Earnings", "next report")
    assert report.when(day, seen_until=datetime(2026, 10, 7, 4, 49, tzinfo=UTC)) == "Oct 27 (ahead)"


def test_a_modest_move_on_heavy_volume_is_a_big_day():
    # A calm stock (1% daily) that closed +2.1% on 2.6x its usual volume after earnings.
    import numpy as np

    rng = np.random.default_rng(1)
    close = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, 600)))
    close.iloc[-1] = close.iloc[-2] * 1.021
    volume = pd.Series(1e6, index=close.index)
    volume.iloc[-1] = 2.6e6
    frame = pd.DataFrame({"Date": pd.date_range("2024-01-01", periods=600), "Open": close, "High": close * 1.01,
                          "Low": close * 0.99, "Close": close, "Volume": volume})
    block = flow.price_action("X", frame, None)
    m = block.metrics
    assert m["last_big_move_pct"] == 2.1 and m["last_big_move_sessions_ago"] == 0 and m["after_big_up_n"] >= 4
    assert any("big up days (over 1.7%)" in line for line in block.lines)
    volume.iloc[-1] = 1e6                       # the same move on ordinary volume is not one
    quiet = flow.price_action("X", frame.assign(Volume=volume), None).metrics
    assert "last_big_move_pct" not in quiet


def test_the_decision_opens_the_brief_in_plain_words():
    history = {"stage": "extended", "stage_text": "already moved: +18.0% in 5 days", "similar_5d_n": 40,
               "similar_5d_up_pct": 45, "similar_5d_median_pct": -0.8, "similar_5d_p25_pct": -5.0,
               "similar_5d_p75_pct": 3.1, "similar_10d_n": 40, "similar_10d_up_pct": 45,
               "similar_10d_median_pct": -1.2, "similar_10d_p25_pct": -7.0, "similar_10d_p75_pct": 4.0,
               "similar_42d_n": 40, "similar_42d_up_pct": 50,
               "similar_126d_n": 40, "similar_126d_up_pct": 52}
    brief = _result(**history).outlook
    dec = brief.decision
    lines = dict(brief.sections())["DECISION"]
    assert lines[0].startswith(f"{dec.display_setup}:") and "usable up" in lines[0] and "conviction" in lines[0]
    assert any(line.startswith("Usable:") for line in lines)
    assert any(line.startswith("Gates (") for line in lines)
    assert any(line.startswith("Chance recipe: After similar weeks") for line in lines)
    assert any(x.startswith("About-two-week target:") and "$" in x for x in lines)
    assert any(x.startswith("Starting point: rose 45% of the time over two weeks") for x in lines)
    assert any(x.startswith("Hype:") for x in lines)
    assert any(x.startswith("Next 2 weeks:") for x in lines)
    assert any(x.startswith("Next 6 months:") for x in lines)
    assert not any(x.startswith("Next 2 days:") for x in lines)
    assert any(x.startswith("Would change it: close above $72") for x in lines)
    assert dec.p_up < 45                                   # history 45%, judge down 65%
    assert dec.usable_up is not None and dec.conviction >= 0
    assert dec.target == round(66.7 * (1 - 1.2 / 100), 2)
    assert [h.sessions for h in dec.horizons] == [10, 42, 126]
    assert brief.plain.startswith(f"PCVX ($66.70): {dec.display_setup.lower()}.")
    assert "usable up" in brief.plain and "About-two-week target" in brief.plain
    assert "Hype:" in brief.plain
    assert brief.cells["moved"] == "+18.0% (very big for it)" and brief.cells["next5"] == "-0.8% (-5.0 to +3.1)"
    assert _result(similar_short_history_days=60).outlook.next_week == "too new to tell (60 days listed)"
    assert _result(similar_history_years=5.0).outlook.next_week == "no week like this in 5 years"


def test_signal_names_the_trade_and_its_strength():
    from trade_researcher.desk.outlook import signal

    assert signal(80, 65, 20, 60) == (3, "Strong bearish")
    assert signal(40, 65, 60, 20) == (2, "Moderate bullish")          # strong edge, story not verified enough
    assert signal(25, 30, 55, 25) == (1, "Weak bullish (unconfirmed story)")
    assert signal(90, 50, 40, 45) == (0, "No clear trade")            # odds too close
    assert signal(90, 20, 20, 60) == (0, "No clear trade")            # too little edge


def test_the_summary_puts_the_strongest_decision_first():
    from trade_researcher.desk.report import row_cells, summary_rows

    bull = _result(similar_10d_n=200, similar_10d_up_pct=58, similar_10d_median_pct=1.0, similar_10d_p25_pct=-3.0,
                   similar_10d_p75_pct=5.0, ret_20d_pct=25.0, above_50d_avg=True, normal_week_pct=6.0)
    bull.dossier.blocks["massive_news"].metrics.update({"articles": 9, "net_tone": 0.6})
    bull.dossier.blocks["options"].metrics.update({"unusual_premium_usd": 2_000_000,
                                                   "unusual_call_premium_usd": 1_800_000})
    bull.dossier.social["apewisdom"] = Feed(
        "ApeWisdom", True,
        {"mentions": 80, "baseline": 8, "multiple": 10, "on_board": True,
         "communities": ["stocks", "options"], "change_24h_x": 3.0})
    bull.dossier.social["stocktwits"].metrics.update({
        "msgs_per_day": 40, "last_24h_vs_prior_daily": 3.0, "unique_authors": 30, "top5_author_share": 0.3,
        "bull_share_labelled": 0.8, "messages": 40})
    up_call = {**CALL, "near_term": {**CALL["near_term"], "direction": "up", "probability_pct": 65}}
    bull.state = {"call": up_call}
    bull.derived = derive(up_call, bull.dossier.coverage, 7.3)
    flat = _result()
    flat.ticker = "FLAT"
    flat.state = {"call": {k: v for k, v in CALL.items() if k != "near_term"}}
    flat.derived = derive(flat.state["call"], flat.dossier.coverage, 7.3)
    rows = summary_rows([flat, bull])
    assert [r["ticker"] for r in rows] == ["PCVX", "FLAT"]
    cells = row_cells(rows[0])
    assert cells[:4] == ["1", "PCVX", "$66.70", "Up / Setup (3/3)"]
    assert cells[4].endswith("% usable up")
    assert cells[5].endswith("% chance up")  # raw
    assert cells[6].startswith("$")
    assert cells[7] in ("Building", "Emerging", "Peaking", "Thin", "Pump", "Quiet", "Real")
    assert cells[8].endswith("×") or cells[8] == "—"
    assert row_cells(rows[1])[3] == "Flat / No edge"


def test_the_move_stage_is_measured_against_the_stocks_own_normal_week():
    import numpy as np

    calm = pd.Series(100 * np.cumprod([1.01, 0.99] * 150))   # 1% days back and forth: a normal week is about 2.2%
    assert flow.move_stage(calm)["stage"] == "quiet"
    ran = calm.copy()
    ran.iloc[-5:] = ran.iloc[-6] * np.array([1.04, 1.08, 1.12, 1.16, 1.20])
    stage = flow.move_stage(ran)
    assert stage["stage"] == "extended" and "already moved: +20.0% in 5 days" in stage["stage_text"]
    jump = calm.copy()
    jump.iloc[-1] = jump.iloc[-2] * 1.03
    assert flow.move_stage(jump)["stage"] == "started"


def test_similar_weeks_report_what_followed_weeks_like_this_one():
    # A stock that always gives back half of an up week the following week.
    path, price = [], 100.0
    for i in range(120):
        for r in ([0.01] * 5 if i % 2 == 0 else [-0.005] * 5):
            price *= 1 + r
            path.append(price)
    close = pd.Series(path)
    close = close.iloc[: len(close) - 5]       # end on an up week
    out = flow.similar_weeks(close, horizons=(5,))
    assert out["similar_5d_n"] >= 30 and out["similar_5d_up_pct"] < 20 and out["similar_5d_median_pct"] < 0


def test_a_lean_too_weak_to_call_says_so():
    from trade_researcher.desk.outlook import call_cell

    assert call_cell({"p_up_pct": 35, "p_down_pct": 52}, "Nov 17 (41 days)", 0) == "→ Leans down, too weak to call"
    assert call_cell({"p_up_pct": 40, "p_down_pct": 45}, "Nov 17 (41 days)", 0) == "→ No clear call"


def test_the_report_page_tells_the_story_card_by_card():
    from trade_researcher.desk.html_report import render

    r = _result(similar_5d_n=40, similar_5d_up_pct=45, similar_5d_median_pct=-0.8, similar_5d_p25_pct=-5.0,
                similar_5d_p75_pct=3.1)
    r.dossier.history = [(f"2026-09-{i + 1:02d}", 60.0 + i, 1e6) for i in range(25)] + [("2026-10-05", 74.0, 4e6),
                                                                                          ("2026-10-06", 66.7, 4.6e6)]
    # Enrichment lives on the dossier so build()/decide() pick it up (outlook rebuilds each access).
    r.dossier.blocks["street"] = Block("Street / analyst (Yahoo)", True, {
        "available": True, "pill": "Street ↑ · +20% to $80 · 1 upgrade", "label": "Bullish", "value": 1,
        "target": 80.0, "target_text": "$80.00", "upside": 20.0, "upside_text": "+20.0%",
        "target_high_text": "$95.00", "target_low_text": "$60.00",
        "n_analysts": 12, "recommendation_key": "Buy", "recommendation_mean": 2.1,
        "note": "Buy · 12 analysts, Yahoo", "upgrades": 1, "downgrades": 0,
        "actions": [{"date": "2026-09-01", "firm": "Foo", "action": "upgraded", "to": "Buy",
                     "from": "Hold", "direction": 1, "url": "", "text": "Foo: upgraded Buy",
                     "price_target": 85.0, "prior_target": 70.0, "pt_action": "Raises"}],
        "rating_news": [],
        "related": {
            "stocktwits": "https://stocktwits.com/symbol/PCVX",
            "reddit": "https://www.reddit.com/search/?q=%24PCVX",
            "apewisdom": "https://apewisdom.io/stocks/PCVX/",
            "x_search": "https://x.com/search?q=%24PCVX",
            "yahoo": "https://finance.yahoo.com/quote/PCVX/analysis",
        },
    })
    r.dossier.social["apewisdom"] = Feed("ApeWisdom", True, {
        "available": True, "mentions": 15, "baseline": 5, "multiple": 3.0, "on_board": True,
        "upvotes": 1200,
        "communities": ["wallstreetbets", "stocks"], "by_subreddit": {"WSB": 12, "stocks": 3},
    })
    r.dossier.social["reddit"] = Feed("Reddit", True, {
        "posts": 2,
        "top_threads": [{
            "subreddit": "wallstreetbets", "title": "PCVX moon?", "comments": 40, "score": 120,
            "url": "https://www.reddit.com/r/wallstreetbets/comments/abc/pcvx/",
        }],
    })
    r.dossier.blocks["massive_news"].timeline[0]["url"] = "https://example.com/news"
    page = render([r], "2026-10-06", [("XYZ", "Chatter only", "skipped: only chatter <b>")],
                  record="<p>track body</p>", lookback="<p>lookback body</p>")
    for part in ("When it showed up", "How solid is the evidence?",
                 "What the price has done", "Paths &amp; base rate", "Act on (~2 weeks)",
                 "usable", "conviction",
                 "Hype", "Vaxcyte raises $1B", "callboard", "data-nav=\"board\"",
                 "<svg", "Also checked, not analysed", "Strongest catalyst call first",
                 "Invalidated if", "Were our last calls right?", "Track record",
                 "<title>Trade Researcher 2026-10-06</title>",
                 "As of 2026-10-06", "After similar weeks", "Street view",
                 "Where it's talked about", "What leans the call", "Why this call", "Against",
                 "Voices / upvotes", "Talk vs usual", "Sample / boards", "WSB 12",
                 "Related:", "stocktwits.com/symbol/PCVX", "example.com/news", "Top Reddit threads",
                 "reddit.com/r/wallstreetbets/comments/abc", "Buy · 12 analysts", "Hold → Buy",
                 "<td><b>Target</b></td>", "Raises $70.00 → $85.00",
                 "Show the ranges", "Dilution breaks $62", "→ about -12% (40%)",
                 "paths (not a second call)", "Base rate", "usually", "Mountain Time",
                 "Wire &amp; tape (Massive)", "Overall", "class=\"tick", "Longer range",
                 ">Today</th>", ">Usable</th>", ">Why</th>",
                 "class=\"gates\"", "Tradability: 3/3 Setup",
                 "text-overflow:ellipsis"):
        assert part in page, part
    # Landing: # → Ticker → Price → Today → Decision → Usable → Why
    head = page[page.index("class=\"callboard\""):page.index("</thead>")]
    landed = [">#</th>", ">Ticker</th>", ">Price</th>", ">Today</th>",
              ">Decision</th>", ">Usable</th>", ">Why</th>"]
    pos = -1
    for key in landed:
        nxt = head.index(key)
        assert nxt > pos, key
        pos = nxt
    for banned in (">Analyst</th>", ">Hype</th>", ">Evidence</th>",
                   ">~2w target</th>", ">~2m target</th>", ">~6m target</th>", ">Kill</th>"):
        assert banned not in head, banned
    row = page[page.index('class="pick"'):page.index("</tr>", page.index('class="pick"'))]
    dec = r.outlook.decision
    assert dec.display_setup in row
    assert dec.usable_text() in row
    assert 'class="why"' in row
    assert r.outlook.headline in row
    assert " / " in page  # Bias / Action compound in the Decision cell
    assert "(3/3)" in page or "(2/3)" in page or "(1/3)" in page or "(0/3)" in page
    assert "Bullish setup" not in page
    assert "Wait for confirmation" not in page
    assert ">~2w up</th>" not in page
    assert ">Street</th>" not in page
    assert "Sentiment, source by source" not in page
    assert "Social attention" not in page
    assert "Sources &amp; talk" not in page
    assert "Talk volume" not in page
    assert "Moves the call" not in page
    assert "Chance up in ~2 weeks" not in page
    assert "Historical landing (~2w)" not in page
    assert "Reddit by sub" not in page
    assert "ApeWisdom by board" not in page
    assert "helps this call" not in page
    assert "fights it" not in page
    assert " neither" not in page
    assert "Does not set Bullish/Bearish" not in page
    assert "Wrong if / what to watch" not in page
    assert "Would change it" not in page
    assert "What usually follows" not in page
    assert "Desk call into the catalyst" not in page
    assert "These are not the same thing" not in page
    assert "Fall 60%" not in page
    assert "If a" not in page
    assert "In about 2 days" not in page
    assert "What to expect from here" not in page
    assert "New York time" not in page
    assert "<h2>What happened</h2>" not in page
    assert page.count("Top Reddit threads") == 1
    # Order: Call → Why → Watch/kill → Evidence → Chatter/Massive → Price
    detail = page[page.index('id="detail-view"'):]
    assert detail.index("class=\"decision") < detail.index("inval-line")
    assert detail.index("Why this call") < detail.index("inval-line") or detail.index(
        'data-sec="why"') < detail.index('data-sec="watch"')
    assert detail.index("inval-line") < detail.index("How solid is the evidence?")
    assert detail.index("How solid is the evidence?") < detail.index("Street view")
    assert detail.index("Street view") < detail.index("Where it's talked about")
    assert detail.index("Where it's talked about") < detail.index("What leans the call")
    assert detail.index("What leans the call") < detail.index("Wire &amp; tape (Massive)")
    assert "only chatter &lt;b&gt;" in page                    # text is escaped
    assert '"ev": ["GlobeNewswire Inc.: Vaxcyte Announces Positive Phase 3 Results' in page.replace("&quot;", '"')
    # Skim order: board → detail cards → foot (lookback / track / screened) always in the page.
    assert page.index('id="board-view"') < page.index('id="detail-view"')
    assert page.index('id="detail-view"') < page.index('id="desk-foot"')
    assert page.index('class="callboard"') < page.index('class="card"')
    assert page.index("Were our last calls right?") < page.index("Track record")
    assert page.index("Track record") < page.index("Also checked, not analysed")
    assert 'id="desk-foot"' in page
    assert "<details class=\"appendix\" open><summary>Track record</summary>" in page
    assert "Chance up means" not in page
    assert "class=\"recipe\"" in page
    assert "After similar weeks" in page
    assert 'inval-line' in page


def _why_cell(page: str) -> str:
    start = page.index('class="why"')
    return page[start:page.index("</td>", start)]


def test_landing_why_is_the_headline_and_escapes_markup():
    from trade_researcher.desk.html_report import render

    r = _result()
    r.state = {"call": {**CALL, "headline": "Raise <b>now</b>"}}
    page = render([r], "2026-10-06")
    why = _why_cell(page)
    assert "Raise &lt;b&gt;now&lt;/b&gt;" in why
    assert "<b>" not in why


def test_landing_why_is_an_em_dash_when_the_headline_is_empty():
    from trade_researcher.desk.html_report import render

    r = _result()
    r.state = {"call": {**CALL, "headline": "", "primary_catalyst": "", "catalyst_date": ""}}
    assert r.outlook.headline == ""
    page = render([r], "2026-10-06")
    why = _why_cell(page)
    assert why.split(">")[-1] == "—"
    assert "Q3 report" not in why


class _Held:
    """A result whose brief stays put while the dossier price is cleared."""

    def __init__(self, result):
        self.ticker = result.ticker
        self.dossier = result.dossier
        self.derived = result.derived
        self.state = result.state
        self.verification = result.verification
        self.error = None
        self._brief = result.outlook

    @property
    def call(self):
        return self.state.get("call") or {}

    @property
    def outlook(self):
        return self._brief


def test_landing_price_and_today_are_em_dashes_when_missing():
    from trade_researcher.desk.html_report import render

    held = _Held(_result())
    held.dossier.blocks["price"].metrics.pop("close")
    held.dossier.blocks["price"].metrics.pop("ret_1d_pct")
    page = render([held], "2026-10-06")
    head = page[page.index('class="callboard"'):page.index("</thead>")]
    assert head.index(">Price</th>") < head.index(">Today</th>") < head.index(">Decision</th>")
    assert ">Analyst</th>" not in head
    row = page[page.index('class="pick"'):page.index("</tr>", page.index('class="pick"'))]
    cells = [part.split(">")[-1] for part in row.split("</td>")]
    assert cells[2] == "—" and cells[3] == "—"
    assert "$0.00" not in cells[2] and "0.0%" not in cells[3]


def test_card_shows_horizon_targets_and_unique_jumps():
    from trade_researcher.desk.html_report import _horizon_target, render

    first = _result()
    second = _result()
    second.ticker = "ZZZZ"
    page = render([first, second], "2026-10-06")
    assert "position:sticky" in page
    assert ">Previous</button>" in page
    assert "scrollIntoView" in page
    assert 'href="#PCVX-decision"' not in page
    assert 'href="#ZZZZ-price"' not in page
    for ticker in ("PCVX", "ZZZZ"):
        for section in ("decision", "evidence", "chatter", "price"):
            assert page.count(f'id="{ticker}-{section}"') == 1
            assert page.count(f'data-nav="{section}"') == 2
    card = page[page.index('id="PCVX"'):page.index('id="ZZZZ"')]
    dec = first.outlook.decision
    band = card[card.index('class="horizon-targets"'):card.index("</p>", card.index('class="horizon-targets"'))]
    for sessions, label in ((10, "~2w"), (42, "~2m"), (126, "~6m")):
        assert label in band
        assert _horizon_target(dec, sessions) in band
    assert "Invalidated if" in card
    assert "How solid is the evidence?" in card
    assert ">Hype</" in card or "Hype" in card


def test_a_source_with_no_data_has_no_direction():
    from trade_researcher.desk.decision import Reading
    from trade_researcher.desk.html_report import _leans_the_call

    dec = _result().outlook.decision
    dec.board = [Reading("News", 1, 0.8, "no reading", has_data=False)]
    html = _leans_the_call(dec, None)
    assert 'class="off"' in html
    assert 'title="mixed"' in html
    assert "↑" not in html and "↓" not in html


def _judgment(page: str) -> str:
    """Call-first lead: quiet Go/No marks + decision through Related (no judgment splash)."""
    art = page[page.index('<article class="card"'):page.index("</article>") + len("</article>")]
    if '<details class="story-section"' in art:
        return art[: art.index('<details class="story-section"')]
    return art


def _judged(action: str, *, gates=None, headline=None, clear_target: bool = False):
    from trade_researcher.desk.html_report import render

    held = _Held(_result())
    dec = held.outlook.decision
    dec.action = action
    if gates is not None:
        dec.gates = gates
    if headline is not None:
        held.outlook.headline = headline
    if clear_target:
        dec.target = None
    return render([held], "2026-10-06"), dec


def test_judgment_says_go_only_for_setup():
    page, dec = _judged("Setup")
    block = _judgment(page)
    assert ">Go<" in block
    assert dec.usable_text() in block
    for action in ("Wait", "Crowded", "No edge"):
        other, _ = _judged(action)
        got = _judgment(other)
        assert ">No<" in got
        assert ">Go<" not in got
        assert dec.usable_text() in got or _judged(action)[1].usable_text() in got


def test_judgment_lists_the_three_gates_or_none():
    page, dec = _judged("Setup")
    block = _judgment(page)
    assert [g.name for g in dec.gates] == ["Chance", "Evidence", "Sources"]
    assert block.count('class="gate ') == 3
    for g in dec.gates:
        assert g.name in block and g.mark in block
    flat, _ = _judged("No edge", gates=[])
    none = _judgment(flat)
    assert ">No<" in none
    assert 'class="gate ' not in none
    assert ">Chance<" not in none


def test_judgment_expects_the_headline_and_two_week_target():
    page, dec = _judged("Setup", headline="Raise <b>now</b>")
    block = _judgment(page)
    expect = block[block.index('class="expect"'):block.index("</p>", block.index('class="expect"'))]
    assert "Raise &lt;b&gt;now&lt;/b&gt;" in expect
    assert "<b>" not in expect
    assert dec.target_text() in block
    assert "~2m" not in block and "~6m" not in block
    empty, bare = _judged("Wait", headline="", clear_target=True)
    quiet = _judgment(empty)
    assert quiet.count("—") >= 2
    assert bare.target_text() == "—"
    assert "Q3 report" not in quiet


def test_row_opens_the_full_card_by_default():
    from trade_researcher.desk import html_report
    from trade_researcher.desk.html_report import render

    page = render([_result()], "2026-10-06")
    # Call-first: the story surface is always shown when the card is open.
    css = html_report._CSS
    assert ".card.is-open .full{display:block}" in css.replace("\n", "")
    assert ".card.is-open .full{display:none}" not in css.replace("\n", "")
    full = page[page.index('class="full"'):]
    assert "horizon-targets" in full and "~2m" in full and "~6m" in full


def test_full_card_lists_watch_blip_signals_debate_and_radar():
    from trade_researcher.desk.html_report import render
    from trade_researcher.desk.signals import Signal

    r = _result()
    call = dict(CALL)
    call["watch"] = ["$62", "$72", "<img onerror=1>"]
    call["blip"] = "Gap <b>fill</b> watch"
    r.state["call"] = call
    r.dossier.signals = [
        Signal("CROWDED_BULLISH", "crowd <b>one-sided</b>", "89% bull"),
        Signal("CONCENTRATED_CHATTER", "few voices", "top-5 42%"),
    ]
    r.state["debate"] = {
        "history": "Bull: higher <script>x</script>.\nBear: lower on puts.",
    }
    r.state["radar_report"] = (
        "| Metric | Value |\n|---|---|\n| Close | 66.7 |\n\n"
        "- **Crowded chatter** is the story the tape ignores.\n"
        "- Radar <script>r</script> note\n"
    )
    page = render([r], "2026-10-06")
    assert "$62" in page and "$72" in page
    assert "Invalidated if" in page or "close above $72" in page
    assert "&lt;img onerror=1&gt;" in page and "<img onerror=1>" not in page
    assert "Gap &lt;b&gt;fill&lt;/b&gt; watch" in page
    assert "crowd &lt;b&gt;one-sided&lt;/b&gt;" in page
    assert "CROWDED_BULLISH" in page and "CONCENTRATED_CHATTER" in page
    assert "Bull / Bear debate" in page
    assert "<script>x</script>" not in page
    assert "&lt;script&gt;x&lt;/script&gt;" in page
    assert "<script>r</script>" not in page
    assert "&lt;script&gt;r&lt;/script&gt;" in page
    assert "Radar: what is not being discussed" in page
    assert "Crowded chatter" in page


def test_another_companys_release_naming_it_is_not_its_own():
    r = _result()
    r.dossier.blocks["sec"].timeline.clear()
    news = r.dossier.blocks["massive_news"].timeline
    from trade_researcher.desk.outlook import timeline, verify_story

    def primary():
        d = r.dossier
        return {i.label: i for i in verify_story(d, timeline(d))}["Primary source"].points

    news[0] = {**news[0], "text": "Partner Corp Signs Supply Deal With Vaxcyte"}
    assert primary() == 0
    news[0] = {**news[0], "text": "Vaxcyte Announces Positive Phase 3 Results"}
    assert primary() == 35


# ---------------------------------------------------------------- the decision

def test_the_two_week_chance_starts_at_the_base_rate_and_moves_with_evidence():
    from trade_researcher.desk.decision import two_week_chance

    assert two_week_chance(56, 0, None) == 56                     # no evidence: the stock's own history
    assert two_week_chance(56, 0, 50) == 56                       # a coin-flip judge changes nothing
    assert two_week_chance(56, 60, None) > 65                     # a firmly bullish board lifts it
    assert two_week_chance(56, -60, 30) < 40                      # board and judge both down
    assert two_week_chance(56, 100, 95) == 80                     # held at 80% until calibrated
    assert two_week_chance(56, -100, 5) == 25


def test_the_board_reads_each_source_in_words():
    from trade_researcher.desk.decision import board, net_sentiment

    r = _result(ret_20d_pct=25.0, above_50d_avg=True, normal_week_pct=6.0)
    d = r.dossier
    d.blocks["massive_news"].metrics.update({"articles": 9, "net_tone": 0.6})
    d.blocks["options"].metrics.update({"unusual_premium_usd": 2_000_000, "unusual_call_premium_usd": 1_800_000})
    d.blocks["insiders"] = Block("i", True, {"open_market_buys": 2, "buy_value_usd": 900_000, "sales": 0})
    rows = {x.source: x for x in board(d)}
    assert rows["News"].arrow == "↑" and "9 articles this week, tone +0.60" in rows["News"].detail
    assert rows["Option bets"].arrow == "↑" and "90% on a rise" in rows["Option bets"].detail
    assert rows["Insiders"].arrow == "↑" and rows["Price trend"].arrow == "↑"
    assert rows["Reddit"].direction == 0                          # loudness only
    assert net_sentiment(list(rows.values())) > 40


def test_yahoo_headlines_hold_the_news_row_when_massive_has_no_tone():
    from trade_researcher.desk.decision import Reading, board, net_sentiment

    r = _result()
    d = r.dossier
    del d.blocks["massive_news"]
    d.blocks["news"] = Block("News", True, {"articles": 2, "source": "yahoo"})
    row = {x.source: x for x in board(d)}["News"]
    assert row.direction == 0 and row.strength == 0 and row.has_data
    assert row.detail == "2 Yahoo headlines this week, no scored tone"
    # Strength 0 still sits in the average, so a loud StockTwits row is diluted.
    alone = net_sentiment([Reading("StockTwits", 1, 1.0, "x")])
    assert net_sentiment([Reading("StockTwits", 1, 1.0, "x"), row]) < alone
    d.blocks["massive_news"] = Block("n", True, {"articles": 4, "net_tone": 0.6})
    scored = {x.source: x for x in board(d)}["News"]
    assert "tone +0.60" in scored.detail and "Yahoo" not in scored.detail


def test_setups_need_odds_evidence_and_agreeing_sources():
    from trade_researcher.desk.decision import (
        Reading,
        classify_action,
        classify_bias,
        decide,
        tradability_gates,
    )

    r = _result(similar_10d_n=200, similar_10d_up_pct=58, similar_10d_median_pct=1.0, similar_10d_p25_pct=-3.0,
                similar_10d_p75_pct=5.0, ret_20d_pct=25.0, above_50d_avg=True, normal_week_pct=6.0,
                similar_42d_n=80, similar_42d_up_pct=55, similar_126d_n=80, similar_126d_up_pct=53)
    d = r.dossier
    d.blocks["massive_news"].metrics.update({"articles": 9, "net_tone": 0.6})
    d.blocks["options"].metrics.update({"unusual_premium_usd": 2_000_000, "unusual_call_premium_usd": 1_800_000})
    up_call = {**CALL, "near_term": {**CALL["near_term"], "direction": "up", "probability_pct": 65}}
    strong = decide(d, up_call, r.derived, evidence=70)
    assert strong.bias == "Up" and strong.action == "Setup" and strong.setup == "Up / Setup"
    assert strong.display_setup == "Up / Setup (3/3)" and strong.gate_score == 3
    assert all(g.passed for g in strong.gates)
    assert strong.p_up >= 60 and strong.agree_up >= 2
    assert strong.usable_up is not None and strong.usable_up <= strong.p_up
    assert strong.conviction > 0 and "usable" in strong.usable_recipe.lower()
    assert strong.range_text() == "-3.0% to +5.0%" and strong.reasons_for[0].startswith(("News", "Option", "Price", "Elevated"))
    assert [h.sessions for h in strong.horizons] == [10, 42, 126]
    assert strong.horizon(10).p_up == strong.p_up          # primary horizon matches the setup chance
    thin = decide(d, up_call, r.derived, evidence=30)
    assert thin.bias == "Up" and thin.action == "Wait" and thin.setup == "Up / Wait"  # 2/3: evidence thin
    assert thin.gate_score == 2 and thin.display_setup == "Up / Wait (2/3)"
    assert [g.passed for g in thin.gates] == [True, False, True]  # Chance, Evidence, Sources
    assert thin.usable_up < thin.p_up                      # soft evidence + 2/3 haircuts usable
    assert thin.usable_penalty >= 6
    # One gate only → No edge (not Wait)
    lonely_gates = tradability_gates("Up", 70, 20, 0, 0)
    assert sum(1 for g in lonely_gates if g.passed) == 1
    assert classify_action("Up", 70, 20, 0, 0, "Building", "Thin hype") == "No edge"
    flat = _result()
    flat_dec = decide(flat.dossier, {}, flat.derived, evidence=80)
    assert flat_dec.bias == "Flat" and flat_dec.action == "No edge" and flat_dec.setup == "Flat / No edge"
    assert flat_dec.gate_score is None and flat_dec.gates == []
    assert Reading("News", 1, 0.1, "x").counts is False                               # too faint to count
    assert classify_bias(70, 40) == "Mixed"
    assert classify_bias(50, 52) == "Flat"
    assert classify_action("Up", 70, 70, 3, 0, "Peaking", "Real hype, peaking") == "Setup"
    assert classify_action("Up", 70, 70, 3, 0, "Peaking", "Pump risk") == "Crowded"
    assert classify_action("Mixed", 70, 70, 3, 0, "Building", "Real hype") == "Wait"
    assert classify_action("Up", 55, 70, 3, 0, "Building", "Thin hype") == "Wait"  # 2/3: chance soft
    assert classify_action("Up", 55, 30, 3, 0, "Building", "Thin hype") == "No edge"  # 1/3


def test_usable_chance_haircuts_raw_toward_a_coin_flip():
    from trade_researcher.desk.decision import conviction_score, usable_chance, usable_recipe_text

    clean, pen, why = usable_chance(70, 80, 3, "Thin hype", "support")
    assert clean == 70 and pen == 0 and not why
    soft, pen2, why2 = usable_chance(70, 30, 2, "Thin hype", "mixed")
    assert soft == 70 - pen2 and pen2 == 6 + 8  # gates 2/3 + soft evidence
    assert "gates 2/3" in why2 and "soft evidence" in "; ".join(why2)
    pump, pen3, _ = usable_chance(70, 80, 3, "Pump risk", "fight")
    assert pen3 == 10 + 8 and pump == 70 - pen3
    down, pen4, _ = usable_chance(25, 20, 1, "Thin hype", "mixed")
    assert down == 25 + pen4  # pulled up toward 50
    assert "Raw 70%" in usable_recipe_text(70, soft, pen2, why2)
    assert conviction_score(70, 3, 80, "support", "Thin hype") > conviction_score(55, 1, 30, "fight", "Pump risk")


def test_usable_chance_stops_at_neutral_from_both_directions():
    from trade_researcher.desk.decision import usable_chance, usable_recipe_text

    for raw, applied in ((43, 7), (57, 7), (50, 0)):
        usable, penalty, reasons = usable_chance(raw, 0, 0, "", "mixed")
        assert (usable, penalty) == (50, applied)
        assert reasons == ["gates 0/3", "thin evidence 0"]
        recipe = usable_recipe_text(raw, usable, penalty, reasons)
        if applied:
            assert "pulled 7 pts" in recipe
        else:
            assert "already neutral" in recipe


def test_oversized_haircuts_do_not_inflate_board_rank():
    from trade_researcher.desk.decision import usable_chance
    from trade_researcher.desk.report import summary_rows

    calls = []
    for ticker, raw, evidence, gates in (
        ("WEAKDOWN", 43, 0, 0),
        ("WEAKUP", 57, 0, 0),
        ("CLEARER", 60, 80, 3),
    ):
        result = _Held(_result())
        result.ticker = ticker
        decision = result.outlook.decision
        decision.action = "Wait"
        decision.conviction = 40
        decision.p_up = raw
        decision.usable_up, _, _ = usable_chance(raw, evidence, gates, "", "mixed")
        calls.append(result)

    assert [row["ticker"] for row in summary_rows(calls)] == ["CLEARER", "WEAKDOWN", "WEAKUP"]

    # The existing action tier takes priority over chance extremity.
    calls[0].outlook.decision.action = "Setup"
    assert summary_rows(calls)[0]["ticker"] == "WEAKDOWN"


def test_each_catalyst_type_gets_its_own_checklist():
    from trade_researcher.desk.outlook import evidence, timeline
    from trade_researcher.watch.triggers import Trigger
    from trade_researcher.watch.verify import Verification

    r = _result()
    d = r.dossier
    d.social["stocktwits"].metrics.update({"top5_author_share": 0.3, "last_24h_vs_prior_daily": 3.0})
    d.social["reddit"] = Feed("Reddit", True, {"posts": 5})
    social = Verification("PCVX", [Trigger("PCVX", "StockTwits trending", "h", "k")], {})
    kind, items = evidence(d, timeline(d, social), social)
    labels = [i.label for i in items]
    assert kind == "social" and labels[0] == "Talked about on several platforms"
    assert {i.label: i.points for i in items}["Many voices, not a few accounts"] == 20
    assert sum(i.out_of for i in items) == 100
    app = Verification("PCVX", [Trigger("PCVX", "App Store climb", "h", "k")], {})
    assert evidence(d, timeline(d, app), app)[0] == "consumer"
    filing = Verification("PCVX", [Trigger("PCVX", "SEC 8-K", "h", "k")], {})
    kind, items = evidence(d, timeline(d, filing), filing)
    assert kind == "filing" and items[0].label == "Primary source"
    for kind_, items_ in (evidence(d, timeline(d, v), v) for v in (app, filing)):
        assert sum(i.out_of for i in items_) == 100, kind_
