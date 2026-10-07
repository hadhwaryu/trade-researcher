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
    assert review.summary().startswith("2 calls checked: 50% went the way they leaned")
    assert "Were the chances right?" in review.html()


def test_the_last_call_of_the_day_counts_once(tmp_path):
    _write(tmp_path, [_call("X", 70), _call("X", 30)])
    assert [c["p_up"] for c in track.load(str(tmp_path))] == [30]


def test_nothing_saved_says_so(tmp_path):
    review = track.review(str(tmp_path), "2026-09-24", _prices({}))
    assert review.summary() == "No calls saved yet." and review.hit_rate is None


def test_numpy_numbers_from_the_metrics_are_saved(tmp_path):
    import numpy as np

    from catalyst_desk.desk.decision import Decision

    class Card:
        verified, catalyst_type = np.int64(55), "news"
        decision = Decision("No edge", np.int64(52), np.int64(54), "history", np.int64(3), 1, 0, "Low")

    class Dossier:
        def m(self, _):
            return {"close": np.float64(12.5)}

    class Result:
        ticker, outlook, dossier, verification = "X", Card(), Dossier(), None

    assert track.record([Result()], "2026-10-07", str(tmp_path)) == 1
    assert track.load(str(tmp_path))[0]["close"] == 12.5
