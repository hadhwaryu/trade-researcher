"""Personal watchlist file: merge into runs and mark board rows."""

from __future__ import annotations

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import derive
from trade_researcher.desk.signals import Dossier, compute_signals

CALL = {
    "headline": "Watchlist name",
    "blip": "b", "whats_happening": "h", "under_the_radar": "u",
    "primary_catalyst": "c", "catalyst_date": "2026-11-03",
    "horizon_days": 28, "horizon_reason": "r", "conviction": 60,
    "scenarios": [
        {"name": "a", "direction": "up", "probability_pct": 40, "move_pct": 10, "trigger": "t"},
        {"name": "b", "direction": "down", "probability_pct": 30, "move_pct": -8, "trigger": "t"},
        {"name": "c", "direction": "flat", "probability_pct": 20, "move_pct": 0, "trigger": "t"},
        {"name": "d", "direction": "up", "probability_pct": 10, "move_pct": 5, "trigger": "t"},
    ],
    "near_term": {"sessions": 3, "direction": "up", "probability_pct": 55, "move_low_pct": 1, "move_high_pct": 3,
                  "why": "w"},
    "watch": ["$1"], "invalidation": "x",
}


def _result(ticker: str = "NVDA"):
    d = Dossier(ticker, "2026-10-06", name=ticker)
    d.social = {"stocktwits": Feed("StockTwits", True, {"msgs_per_day": 1, "bull_share_labelled": 0.5})}
    d.blocks = {
        "price": Block("p", True, {"close": 100.0, "ret_1d_pct": 1.0, "ret_5d_pct": 2.0, "ret_20d_pct": 3.0,
                                   "volume_vs_prior": 1.5}),
        "sec": Block("s", True, {"offering_filings": 0}),
        "earnings": Block("e", True, {"days_to_report": 40}),
        "options": Block("o", True, {"unusual_premium_usd": 0}),
    }
    compute_signals(d)
    r = CatalystResult(ticker, dossier=d, state={"call": CALL})
    r.derived = derive(CALL, d.coverage, 5.0)
    return r


def test_watchlist_missing_or_empty_returns_nothing(tmp_path):
    from trade_researcher.desk import watchlist as wl

    assert wl.load(tmp_path / "missing.txt") == []
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")
    assert wl.load(empty) == []


def test_watchlist_skips_invalid_lines(tmp_path, caplog):
    from trade_researcher.desk import watchlist as wl

    path = tmp_path / "watchlist.txt"
    path.write_text("NVDA\n../etc/passwd\npltr\n# comment\n\nFOO/BAR\nAAPL\n", encoding="utf-8")
    names = wl.load(path)
    assert names == ["NVDA", "PLTR", "AAPL"]
    assert "skipped" in caplog.text.lower() or "invalid" in caplog.text.lower()


def test_watchlist_merged_and_marked(tmp_path):
    from trade_researcher.desk import desk_home, watchlist as wl

    path = tmp_path / "watchlist.txt"
    path.write_text("NVDA\nTSLA\n", encoding="utf-8")
    names = wl.load(path)
    assert "NVDA" in names and "TSLA" in names

    # Merge into an existing batch without inventing when file is empty elsewhere.
    batch = ["AMD"]
    merged = wl.merge_into(batch, names)
    assert merged == ["AMD", "NVDA", "TSLA"]

    desk = desk_home.build([_result("AMD"), _result("NVDA")], watchlist=set(names))
    by_t = {row["ticker"]: row for row in desk["tickers"]}
    assert by_t["NVDA"]["watchlist"] is True
    assert by_t["AMD"]["watchlist"] is False
    html = desk_home.render_board(desk)
    assert "★" in html
