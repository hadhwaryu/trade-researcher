"""Consumer detectors: App Store climbers and Wikipedia spikes, tied to tickers."""

import pytest

from trade_researcher.watch import consumer as c
from trade_researcher.watch.triggers import Trigger
from trade_researcher.watch.verify import Check, Verification, judge


@pytest.fixture(autouse=True)
def sec_names(monkeypatch):
    monkeypatch.setattr(c, "_companies", {"meta platforms": "META", "nike": "NKE", "crocs": "CROX"})


def test_publishers_map_to_tickers_by_name_or_alias():
    assert c.publisher_ticker("Meta Platforms, Inc.") == "META"
    assert c.publisher_ticker("Google LLC") == "GOOGL"
    assert c.publisher_ticker("Some Indie Studio") is None


def test_apps_that_enter_or_climb_the_chart_are_triggers():
    old = [{"rank": 40, "name": "Threads", "artist": "Meta Platforms, Inc."},
           {"rank": 12, "name": "Nike Run Club", "artist": "Nike, Inc."},
           {"rank": 30, "name": "Indie", "artist": "Some Indie Studio"}]
    new = [{"rank": 5, "name": "Threads", "artist": "Meta Platforms, Inc."},        # up 35
           {"rank": 10, "name": "Nike Run Club", "artist": "Nike, Inc."},           # up 2: not a climb
           {"rank": 20, "name": "HEYDUDE Shoes", "artist": "Retail Apps LLC"},     # new, by brand name
           {"rank": 2, "name": "Indie", "artist": "Some Indie Studio"}]             # no listed company
    out = c.app_triggers(new, "2026-10-05", old, "2026-10-06", {"HEYDUDE": "CROX"})
    assert [(t.ticker, t.source) for t in out] == [("META", c.APP_SOURCE), ("CROX", c.APP_SOURCE)]
    assert "up from #40 on 2026-10-05" in out[0].headline and "new in the top 100" in out[1].headline


def test_only_articles_titled_as_companies_count_from_the_top_list():
    assert c._company_title("Nike, Inc.", c._companies) == "NKE"
    assert c._company_title("Nike", c._companies) is None    # the goddess, or the word


def test_a_spike_needs_size_and_views():
    calm = [1000] * 120
    assert not c.is_spike(c.spike(calm))
    jumped = [1000] * 119 + [4000]
    s = c.spike(jumped)
    assert s["spike"] == 4.0 and c.is_spike(s)
    tiny = [10] * 119 + [100]                    # 10x, but 100 views is nobody
    assert not c.is_spike(c.spike(tiny))
    week = [1000] * 113 + [2500] * 7             # a week at 2.5x
    assert c.is_spike(c.spike(week))


def test_a_consumer_find_with_nothing_hard_behind_it_is_worth_a_deep_run():
    trigger = Trigger("CROX", c.APP_SOURCE, "HEYDUDE Shoes #20, new in the top 100", "k")
    checks = {"social": Check(False, ""), "news": Check(False, ""), "filing": Check(False, ""),
              "price": Check(False, "+0.4% today", {"change_pct": 0.4, "price": 90.0}),
              "float": Check(False, ""), "whale": Check(False, "")}
    v = Verification("CROX", [trigger], checks)
    judge(v)
    assert v.verdict == "CONSUMER" and v.worth_a_desk_run and "HEYDUDE" in v.reason
    v.checks["price"] = Check(True, "+14% today", {"change_pct": 14.0, "price": 100.0})
    judge(v)
    assert v.verdict != "CONSUMER"              # already moved: not early any more
