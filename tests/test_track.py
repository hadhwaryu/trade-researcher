"""The track record: calls saved, then scored against the close two weeks later."""

import json

import pandas as pd

from catalyst_desk.desk import track


def _prices(paths: dict[str, list[float]]):
    def fetch(ticker, _today):
        closes = paths.get(ticker)
        if closes is None:
            return None
        return pd.DataFrame({"Date": pd.bdate_range("2026-09-01", periods=len(closes)), "Close": closes})
    return fetch


def _write(tmp_path, rows):
    target = track.path(str(tmp_path))
    target.parent.mkdir(parents=True)
    target.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _call(ticker, p_up, setup="Wait for confirmation", kind="news", day="2026-09-01", sources=("Massive news",)):
    return {"ticker": ticker, "as_of": day, "close": 100.0, "setup": setup, "p_up": p_up, "prior": 54,
            "sentiment": 0, "evidence": 50, "catalyst_type": kind, "sources": list(sources)}


def test_calls_are_scored_two_weeks_later(tmp_path):
    _write(tmp_path, [
        _call("UP", 70, "Bullish setup"),                 # rose: a hit
        _call("DOWN", 30, "Bearish setup", "filing"),     # rose: a miss
        _call("NEW", 60, day="2026-09-15"),               # not 10 sessions old yet
        _call("GONE", 60),                                # no prices
    ])
    rising = [100.0 + i for i in range(18)]
    review = track.review(str(tmp_path), "2026-09-24", _prices({"UP": rising, "DOWN": rising, "NEW": rising}))
    assert len(review.scored) == 2 and review.pending == 1 and review.missing == 1
    assert review.hit_rate == 50
    assert {g: rate for g, _, rate in review.by("setup")} == {"Bullish setup": 100, "Bearish setup": 0}
    assert review.brier == round(((0.7 - 1) ** 2 + (0.3 - 1) ** 2) / 2, 3)
    assert review.calibration() == [("under 40%", 1, 30, 100), ("60% and up", 1, 70, 100)]
    assert review.summary().startswith("2 calls checked at 2 weeks: 50% went the way they leaned")
    assert "Were the 2-week chances right?" in review.html()


def test_the_last_call_of_the_day_counts_once(tmp_path):
    _write(tmp_path, [_call("X", 70), _call("X", 30)])
    assert [c["p_up"] for c in track.load(str(tmp_path))] == [30]


def test_nothing_saved_says_so(tmp_path):
    review = track.review(str(tmp_path), "2026-09-24", _prices({}))
    assert review.summary() == "No calls saved yet." and review.hit_rate is None


def test_numpy_numbers_from_the_metrics_are_saved(tmp_path):
    import numpy as np

    from catalyst_desk.desk.decision import Decision, Horizon

    class Card:
        verified, catalyst_type = np.int64(55), "news"
        decision = Decision(
            "Flat · No edge", np.int64(52), np.int64(54), "history", np.int64(3), 1, 0, "Low",
            bias="Flat", action="No edge",
            phase="Quiet", hype_verdict="No hype", hype_score=10, horizons=[
                Horizon(10, "2 weeks", 52, 54, "h"), Horizon(42, "2 months", 55, 54, "h"),
                Horizon(126, "6 months", 53, 52, "h")])

    class Dossier:
        def m(self, key):
            return {"close": np.float64(12.5)} if key == "price" else {}

    class Result:
        ticker, outlook, dossier, verification = "X", Card(), Dossier(), None

    assert track.record([Result()], "2026-10-07", str(tmp_path)) == 1
    saved = track.load(str(tmp_path))[0]
    assert saved["close"] == 12.5 and saved["phase"] == "Quiet"
    assert saved["horizons"]["10"]["p_up"] == 52


def test_lookback_scores_recent_prior_calls(tmp_path):
    _write(tmp_path, [
        {**_call("UP", 70, "Bullish setup", day="2026-09-01"),
         "horizons": {"2": {"p_up": 70, "prior": 52, "hype_outlook": "h"},
                      "10": {"p_up": 70, "prior": 54, "hype_outlook": "h"}}},
        {**_call("DOWN", 30, "Bearish setup", day="2026-09-01"),
         "horizons": {"2": {"p_up": 30, "prior": 52, "hype_outlook": "h"},
                      "10": {"p_up": 30, "prior": 54, "hype_outlook": "h"}}},
        {**_call("NEW", 60, day="2026-09-18"),
         "horizons": {"2": {"p_up": 60, "prior": 52, "hype_outlook": "h"},
                      "10": {"p_up": 60, "prior": 54, "hype_outlook": "h"}}},
        # Same day as the new run — must be skipped.
        {**_call("UP", 55, day="2026-09-24"),
         "horizons": {"2": {"p_up": 55, "prior": 52, "hype_outlook": "h"}}},
    ])
    # 14 business days from 2026-09-01 ends on 2026-09-18 — enough for Sep 1 + 2 sessions,
    # not enough for Sep 18 + 2 sessions.
    rising = [100.0 + i for i in range(14)]
    lb = track.lookback(str(tmp_path), ["UP", "DOWN", "NEW"], "2026-09-24",
                        _prices({"UP": rising, "DOWN": rising, "NEW": rising}),
                        as_of="2026-09-24")
    by = {(r["ticker"], r["as_of"]): r for r in lb.rows}
    assert set(by) == {("UP", "2026-09-01"), ("DOWN", "2026-09-01"), ("NEW", "2026-09-18")}
    assert by[("UP", "2026-09-01")]["verdict"] == "right" and by[("UP", "2026-09-01")]["sessions"] == 2
    assert by[("DOWN", "2026-09-01")]["verdict"] == "wrong"
    assert by[("NEW", "2026-09-18")]["verdict"] == "too_soon"
    assert "Right" in lb.html()
    assert "prior call" in lb.summary()


def test_lookback_caps_at_three_prior_days(tmp_path):
    rows = [
        {**_call("X", 60, day=f"2026-09-0{d}"),
         "horizons": {"2": {"p_up": 60, "prior": 52, "hype_outlook": "h"}}}
        for d in (1, 2, 3, 4, 5)
    ]
    _write(tmp_path, rows)
    rising = [100.0 + i for i in range(40)]
    lb = track.lookback(str(tmp_path), ["X"], "2026-09-30", _prices({"X": rising}),
                        as_of="2026-09-30", prior_days=3)
    assert [r["as_of"] for r in lb.rows] == ["2026-09-05", "2026-09-04", "2026-09-03"]


def test_lookback_empty_when_no_history(tmp_path):
    lb = track.lookback(str(tmp_path), ["ZZ"], "2026-09-24", _prices({}), as_of="2026-09-24")
    assert lb.rows == [] and "No prior-day Catalyst calls" in lb.summary()


def test_review_scores_each_horizon_when_bars_exist(tmp_path):
    _write(tmp_path, [{
        **_call("UP", 70, "Bullish setup"),
        "phase": "Building", "hype_verdict": "Real hype, still building",
        "mentions": 80, "mentions_baseline": 10,
        "horizons": {"10": {"p_up": 70, "prior": 54, "hype_outlook": "building"},
                     "42": {"p_up": 55, "prior": 54, "hype_outlook": "may cool"},
                     "126": {"p_up": 53, "prior": 52, "hype_outlook": "aged"}},
    }])
    rising = [100.0 + i for i in range(160)]
    review = track.review(str(tmp_path), "2026-11-20", _prices({"UP": rising}))
    assert len(review.scored) == 1 and review.scored[0]["hit"] is True
    assert len(review.by_horizon[10]) == 1 and len(review.by_horizon[42]) == 1
    assert {g: rate for g, _, rate in review.by("setup")} == {"Bullish setup": 100}
    assert "By decision" in review.html() and "By hype verdict" in review.html()
