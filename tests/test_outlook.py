"""The catalyst brief: timeline, verification ladder, edge, rating and the base rate, all in code."""

import pandas as pd

from catalyst_desk.dataflows.sources import flow
from catalyst_desk.dataflows.sources.events import Block
from catalyst_desk.dataflows.sources.social import Feed
from catalyst_desk.desk.outlook import build, level, rating
from catalyst_desk.desk.runner import CatalystResult
from catalyst_desk.desk.schemas import CatalystCall, derive
from catalyst_desk.desk.signals import Dossier, compute_signals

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
    lines = dict(brief.sections())["WHERE IT SHOWED UP (New York time, oldest first)"]
    assert lines[0].startswith("Oct 5 07:05") and lines[-1].startswith("Nov 3 (ahead)")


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
    assert sections["THE CATALYST"] == ["Vaxcyte raises $1B a day after its Phase 3 win"]
    near = sections["NEXT FEW SESSIONS"]
    assert near[0] == "DOWN over the next 3 sessions (65%): -2% to -6%"
    assert near[2].startswith("Base rate: after its 10 past big up days")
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
                                            "text": "evening post"})        # Oct 6 20:39 in New York
    d.blocks["sec"].timeline.append(dict(d.blocks["sec"].timeline[0]))      # the same filing twice
    lines = dict(r.outlook.sections())["WHERE IT SHOWED UP (New York time, oldest first)"]
    assert any(line.startswith("Oct 6 20:39 ") and "(ahead)" not in line for line in lines)
    assert sum("SEC 424B5" in line for line in lines) == 1


def test_yahoo_outlets_count_toward_coverage():
    from catalyst_desk.dataflows.sources import events

    text = ("## PCVX News:\n\n### Vaxcyte soars (source: Barron's, 2026-10-05 14:00 UTC)\n\n"
            "### Vaxcyte raise (source: The Wall Street Journal, 2026-10-06 13:00 UTC)\n")
    events_news = events.get_news_yfinance
    try:
        events.get_news_yfinance = lambda *a: text
        block = events.news("PCVX", "2026-10-06")
    finally:
        events.get_news_yfinance = events_news
    assert [e["source"] for e in block.timeline] == ["Barron's", "The Wall Street Journal"]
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
    from catalyst_desk.desk.schemas import consensus

    runs = [_run(60, 20, near_p=70), _run(40, 30, near_p=60), _run(50, 25, near_p=50)]
    chosen, k = consensus(runs, 1.0, None)
    assert (k["p_down_pct"], k["p_up_pct"]) == (50, 25) and k["judge_runs"] == 3
    assert chosen is runs[2]                                              # the run nearest the average
    assert k["near_probability_pct"] == 60 and not k["split"] and k["lean_spread_pts"] == 30


def test_runs_leaning_opposite_ways_halve_the_edge():
    from catalyst_desk.desk.schemas import consensus

    r = _result()
    call, r.derived = consensus([_run(70, 10), _run(10, 70, near_dir="up")], r.dossier.coverage, None)
    r.state = {"call": call}
    assert r.derived["split"]
    brief = r.outlook
    assert any("Judges split" in note for note in brief.edge_notes)
    assert brief.edge == sum(i.points for i in brief.edge_items) // 2
    assert "the judge runs disagreed" in brief.near


def test_roundups_and_sector_headlines_are_not_about_the_company():
    from catalyst_desk.desk.outlook import names_company

    assert names_company("Vaxcyte soars on Phase 3", "PCVX", "Vaxcyte, Inc.")
    assert names_company("PCVX hits a 52-week high", "PCVX", "Vaxcyte, Inc.")
    assert not names_company("Constellation Energy leads the S&P 500 to a record", "STX", "Seagate Technology")
    assert not names_company("Biotech stocks tumble", "PCVX", "Vaxcyte, Inc.")
