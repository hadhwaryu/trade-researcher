"""Catalyst Desk's Massive source against simulated responses, offline."""

import types

import pandas as pd
import pytest
import requests

from catalyst_desk.dataflows.sources import massive
from catalyst_desk.dataflows.sources.events import Block
from catalyst_desk.dataflows.sources.social import Feed
from catalyst_desk.desk.signals import Dossier, compute_signals


@pytest.fixture(autouse=True)
def keyed(monkeypatch):
    monkeypatch.setenv("MASSIVE_API_KEY", "mkey-secret")
    monkeypatch.delenv("POLYGON_API_KEY", raising=False)
    monkeypatch.setenv("MASSIVE_CALLS_PER_MINUTE", "1000")
    monkeypatch.setattr(massive, "_limiter", massive._Limiter())
    monkeypatch.setattr(massive, "_short_cache", {})


def _refusal(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(f"{status} for https://api.massive.com/x", response=response)


def test_requests_send_the_key_in_a_header_not_the_url(monkeypatch):
    seen = {}

    class Ok:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    monkeypatch.setattr(massive.requests, "get", lambda url, **k: seen.update(url=url, **k) or Ok())
    massive.get("/v1/related-companies/AAPL")
    assert seen["headers"]["Authorization"] == "Bearer mkey-secret"
    assert "mkey-secret" not in seen["url"] and "apiKey" not in seen["params"]


def test_polygon_key_name_also_works(monkeypatch):
    monkeypatch.delenv("MASSIVE_API_KEY")
    assert not massive.configured()
    monkeypatch.setenv("POLYGON_API_KEY", "p")
    assert massive.api_key() == "p"


def test_news_counts_this_tickers_sentiment_only(monkeypatch):
    def article(day, tones):
        return {"published_utc": f"2026-10-0{day}T12:00:00Z", "title": "t", "publisher": {"name": f"P{day}"},
                "insights": [{"ticker": t, "sentiment": s, "sentiment_reasoning": "why"} for t, s in tones]}

    monkeypatch.setattr(massive, "get", lambda path, params=None: {"results": [
        article(5, [("NVDA", "positive"), ("AMD", "negative")]),
        article(4, [("NVDA", "negative")]),
        article(3, [("NVDA", "positive")]),
        article(2, [("AMD", "positive")]),          # no insight for NVDA: unrated
    ]})
    block = massive.news("NVDA", "2026-10-06")
    m = block.metrics
    assert (m["articles"], m["positive"], m["negative"], m["neutral"]) == (4, 2, 1, 0)
    assert m["net_tone"] == 0.33
    assert any("unrated" in line for line in block.lines)


def test_a_plan_without_an_endpoint_is_reported_for_that_section_only(monkeypatch):
    def refuse(path, params=None):
        raise _refusal(403)

    monkeypatch.setattr(massive, "get", refuse)
    block = massive.news("NVDA", "2026-10-06")
    assert not block.available and "lacks this endpoint" in block.note
    assert "mkey-secret" not in block.note


def _interest(t, date, shares, dtc=2.0):
    return {"ticker": t, "settlement_date": date, "short_interest": shares, "days_to_cover": dtc}


def _volume(t, i, ratio):
    return {"ticker": t, "date": f"2026-09-{30 - i:02d}", "short_volume_ratio": ratio}


def test_prefetch_reads_short_data_for_the_whole_batch_in_two_requests(monkeypatch):
    calls = []

    def fake(path, params=None):
        calls.append((path, params))
        if "interest" in path:
            return {"results": [_interest("AAA", "2026-09-15", 1300), _interest("AAA", "2026-08-29", 1000),
                                _interest("BBB", "2026-09-15", 500)]}
        return {"results": [_volume("AAA", i, 60 if i < 5 else 40) for i in range(25)]}

    monkeypatch.setattr(massive, "get", fake)
    massive.prefetch(["aaa", "BBB"], "2026-10-06")
    assert len(calls) == 2
    assert calls[0][1]["ticker.any_of"] == "AAA,BBB"

    aaa = massive.short_flow("AAA", "2026-10-06").metrics
    assert len(calls) == 2                       # served from the prefetch
    assert aaa["si_change_vs_prior_report_pct"] == 30.0
    assert aaa["short_vol_ratio_5d_pct"] == 60.0 and aaa["short_vol_ratio_shift_pts"] == 20.0
    bbb = massive.short_flow("BBB", "2026-10-06").metrics
    assert bbb["short_interest"] == 500 and "short_vol_ratio_5d_pct" not in bbb


def _frame(closes):
    return pd.DataFrame({"Date": pd.date_range("2026-08-01", periods=len(closes)), "Close": closes})


def test_peer_moves_compare_the_stock_with_the_peer_median(monkeypatch):
    monkeypatch.setattr(massive, "peers", lambda t: ["P1", "P2", "P3"])
    rising = _frame([100.0] * 20 + [100 + i for i in range(1, 6)])        # +5% over 5, +5% over 20
    monkeypatch.setattr(massive.flow, "prices", lambda t, as_of: rising)
    mine = _frame([100.0] * 25)
    block = massive.peer_moves("ME", "2026-10-06", mine)
    assert block.metrics["peer_median_5d_pct"] == 5.0
    assert block.metrics["vs_peers_5d_pts"] == -5.0


def test_limiter_spaces_requests_to_the_configured_rate(monkeypatch):
    clock = {"now": 0.0}
    slept = []
    fake_time = types.SimpleNamespace(monotonic=lambda: clock["now"],
                                      sleep=lambda s: slept.append(s) or clock.__setitem__("now", clock["now"] + s))
    monkeypatch.setattr(massive, "time", fake_time)
    monkeypatch.setenv("MASSIVE_CALLS_PER_MINUTE", "2")
    limiter = massive._Limiter()
    for _ in range(3):
        limiter.wait()
    assert len(slept) == 1 and slept[0] == pytest.approx(60.05)


def _dossier(**blocks):
    d = Dossier("TEST", "2026-10-06")
    d.social = {"stocktwits": Feed("StockTwits", True, {"bullish": 40, "bearish": 5, "bull_share_labelled": 0.89,
                                                        "messages": 60})}
    d.blocks = {k: Block(k, True, v) for k, v in blocks.items()}
    compute_signals(d)
    return {s.code for s in d.signals}


def test_massive_flags():
    codes = _dossier(massive_news={"net_tone": -0.5, "positive": 1, "negative": 5, "neutral": 2},
                     peers={"vs_peers_20d_pts": -14.0, "peer_median_5d_pct": 6.2, "peers": ["A", "B"]},
                     short_flow={"si_change_vs_prior_report_pct": 22.0})
    assert {"NEWS_CROWD_DIVERGENCE", "OWN_MOVE_VS_PEERS", "SECTOR_MOVE", "SHORTS_BUILDING"} <= codes


def test_shorts_covering():
    assert "SHORTS_COVERING" in _dossier(short_flow={"si_change_vs_prior_report_pct": -30.0})


def test_covering_over_six_weeks_counts_even_when_the_last_report_barely_moved():
    codes = _dossier(short_flow={"si_change_vs_prior_report_pct": -5.2, "si_change_vs_3_reports_ago_pct": -56.2})
    assert "SHORTS_COVERING" in codes
