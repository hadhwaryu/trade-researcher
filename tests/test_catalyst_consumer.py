"""Consumer attention: brand lookup, pageview trends, the App Store match, and the social-arbitrage flags."""

import requests

from trade_researcher.dataflows.sources import consumer
from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk.signals import Dossier, compute_signals, consumer_score


def _series(base, last28=None, last7=None, days=120):
    """A flat series at ``base``, with the last 28 and last 7 days overridden."""
    s = [base] * days
    if last28 is not None:
        s[-28:] = [last28] * 28
    if last7 is not None:
        s[-7:] = list(last7) if isinstance(last7, list) else [last7] * 7
    return s


def test_trend_metrics_measure_surge_trend_and_spikiness():
    m = consumer.trend_metrics(_series(100, last28=150, last7=200))
    assert m["baseline_daily_90d"] == 100 and m["avg_daily_7d"] == 200
    assert m["surge_7d"] == 2.0
    assert m["trend_4w"] == round((21 * 150 + 7 * 200) / (56 * 100 / 2), 2)
    assert m["peak_day_share_7d"] == round(1 / 7, 2)
    assert len(m["weekly_views_8w"]) == 8 and m["weekly_views_8w"][-1] == 1400


def test_trend_metrics_spot_a_one_day_spike():
    m = consumer.trend_metrics(_series(100, last7=[100] * 6 + [1000]))
    assert m["peak_day_share_7d"] >= 0.4


def test_core_words_drop_legal_suffixes():
    assert consumer.core_words("NIKE, Inc.") == ["nike"]
    assert consumer.core_words("Meta Platforms, Inc.") == ["meta", "platforms"]


def test_pageviews_fill_missing_days_with_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(consumer, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    monkeypatch.setattr(consumer, "_get", lambda url, params=None: {"items": [
        {"timestamp": "2026100400", "views": 7}, {"timestamp": "2026100500", "views": 9}]})
    assert consumer.pageviews("Crocs", "2026-10-06", days=4) == [0, 0, 7, 9]
    # Cached for the date: a second read does not fetch.
    monkeypatch.setattr(consumer, "_get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched")))
    assert consumer.pageviews("Crocs", "2026-10-06", days=4) == [0, 0, 7, 9]


def test_pageviews_of_an_article_with_no_record_are_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(consumer, "get_config", lambda: {"data_cache_dir": str(tmp_path)})
    response = requests.Response()
    response.status_code = 404

    def not_found(url, params=None):
        raise requests.HTTPError("404", response=response)

    monkeypatch.setattr(consumer, "_get", not_found)
    assert consumer.pageviews("Nothing", "2026-10-06", days=3) == [0, 0, 0]


def test_brand_pages_keep_owned_brands_and_drop_generic_products(monkeypatch):
    def claim(*ids):
        return [{"mainsnak": {"datavalue": {"value": {"id": i}}}} for i in ids]

    entities = {
        "Q1": {"claims": {"P1830": claim("Q2"), "P355": claim("Q3"), "P1056": claim("Q4", "Q5")}},
        "Q2": {"sitelinks": {"enwiki": {"title": "Air Jordan"}}, "claims": {"P279": []}},  # a brand modeled as a class
        "Q3": {"sitelinks": {"enwiki": {"title": "Converse (brand)"}}},
        "Q4": {"sitelinks": {"enwiki": {"title": "Footwear"}}, "claims": {"P279": []}},   # generic: dropped
        "Q5": {"sitelinks": {}},                                                          # no article: dropped
    }
    monkeypatch.setattr(consumer, "_entities", lambda ids, props: {i: entities[i] for i in ids})
    pages = consumer.brand_pages("Q1")
    assert [(p.title, p.kind) for p in pages] == [("Air Jordan", "brand"), ("Converse (brand)", "subsidiary")]


def test_brands_file_overrides_the_lookup(monkeypatch, tmp_path):
    brands = tmp_path / "brands.json"
    brands.write_text('{"crox": ["Crocs", "Heydude"]}')
    monkeypatch.setattr(consumer, "get_config", lambda: {"data_cache_dir": str(tmp_path), "brands_file": str(brands)})
    pages, source = consumer.pages_for("CROX", "Crocs, Inc.")
    assert [p.title for p in pages] == ["Crocs", "Heydude"] and source == "brands file"


def test_app_matches_by_publisher_or_brand():
    chart = [{"rank": 1, "name": "Muse from Meta", "artist": "Meta Platforms, Inc."},
             {"rank": 5, "name": "Instagram", "artist": "Instagram, Inc."},
             {"rank": 9, "name": "Metamorph Puzzle", "artist": "Indie Games"},
             {"rank": 20, "name": "Duolingo: Language Lessons", "artist": "Duolingo"}]
    found = consumer.app_matches(chart, "Meta Platforms, Inc.", ["Meta Platforms", "Instagram"])
    assert [a["rank"] for a in found] == [1, 5]
    assert [a["rank"] for a in consumer.app_matches(chart, "Duolingo, Inc.", ["Duolingo"])] == [20]


def _dossier(wiki=None, apps=None, st=None, price=None, earn=None):
    d = Dossier("TEST", "2026-10-06")
    d.social = {"stocktwits": Feed("StockTwits", True, st or {}), "reddit": Feed("Reddit", True, {"posts": 0})}
    d.consumer = {"wikipedia": Feed("Wikipedia", True, wiki or {}), "app_store": Feed("App Store", True, apps or {})}
    d.blocks = {"price": Block("p", True, price or {}), "earnings": Block("e", True, earn or {})}
    compute_signals(d)
    return d


def _codes(d):
    return {s.code for s in d.signals}


RISING = {"avg_daily_7d": 2400, "baseline_daily_90d": 1000, "surge_7d": 2.4, "trend_4w": 1.6,
          "peak_day_share_7d": 0.16, "top_mover": "Brand 2.4x"}


def test_awareness_gap_when_consumers_turn_and_traders_do_not():
    d = _dossier(wiki=RISING, st={"msgs_per_day": 3}, price={"ret_20d_pct": 4.0}, earn={"days_to_report": 30})
    assert {"CONSUMER_SURGE", "TREND_BUILDING", "AWARENESS_GAP", "TREND_INTO_EARNINGS"} <= _codes(d)
    assert "TREND_PRICED" not in _codes(d)
    assert d.consumer_score == 61   # surge 37 (2.4x of 2.5x) + trend 24 (1.6x of 2x)


def test_a_trend_already_in_the_price_is_priced_not_a_gap():
    d = _dossier(wiki=RISING, price={"ret_20d_pct": 40.0})
    assert "TREND_PRICED" in _codes(d) and "AWARENESS_GAP" not in _codes(d)


def test_a_one_day_spike_is_not_a_surge():
    spike = {**RISING, "trend_4w": 1.05, "peak_day_share_7d": 0.55}
    d = _dossier(wiki=spike)
    assert "CONSUMER_ONE_DAY_SPIKE" in _codes(d)
    assert not {"CONSUMER_SURGE", "AWARENESS_GAP"} & _codes(d)


def test_a_fading_trend_into_earnings():
    fading = {"avg_daily_7d": 600, "baseline_daily_90d": 1000, "surge_7d": 0.6, "trend_4w": 0.65,
              "peak_day_share_7d": 0.15}
    d = _dossier(wiki=fading, earn={"days_to_report": 20})
    assert {"TREND_FADING", "TREND_INTO_EARNINGS"} <= _codes(d)


def test_thin_pages_are_not_read_as_a_trend():
    d = _dossier(wiki={**RISING, "baseline_daily_90d": 12})
    assert _codes(d) == {"CONSUMER_DATA_THIN"} and d.consumer_score == 0


def test_app_climbing_counts_toward_the_score():
    apps = {"apps_in_top100": 1, "best_rank": 11, "best_climb_vs_week": 30, "new_entries_vs_week": 0,
            "compared_with": "2026-09-29"}
    d = _dossier(apps=apps)
    assert "APP_CLIMBING" in _codes(d)
    assert consumer_score({}, apps) == 18


def test_description_brands_read_brand_lists():
    assert consumer.description_brands(
        "It offers products under the e.l.f. Cosmetics, e.l.f. Skin, Well People, Naturium, and Rhode brand names. "
        "The company sells online.", "e.l.f. Beauty, Inc.") == [
        "e.l.f. Cosmetics", "e.l.f. Skin", "Well People", "Naturium", "Rhode"]
    assert consumer.description_brands("footwear for kids under the Crocs and HEYDUDE Brands in the US",
                                       "Crocs, Inc.") == ["HEYDUDE"]           # the company's own name is left out
    assert consumer.description_brands("It owns three brands: Celsius, Alani Nu, and Rockstar Energy. It sells",
                                       "Celsius Holdings, Inc.") == ["Alani Nu", "Rockstar Energy"]


def test_a_named_brand_counts_only_when_its_article_names_the_company(monkeypatch):
    results = {
        "HEYDUDE crocs": {"1": {"index": 1, "title": "Hey Dude", "extract": "Hey Dude is a shoe brand owned by Crocs."}},
        "Rockstar celsius": {"1": {"index": 1, "title": "Rockstar Games", "extract": "A video game publisher."}},
        "Alani Nu celsius": {"1": {"index": 1, "title": "Alani (disambiguation)", "extract": "Celsius Holdings...",
                                   "pageprops": {"disambiguation": ""}},
                             "2": {"index": 2, "title": "Alani", "extract": "Alani, a brand of Celsius."}},
    }
    monkeypatch.setattr(consumer, "_get", lambda url, params: {"query": {"pages": results[params["gsrsearch"]]}})
    pages = consumer.named_brand_pages(["HEYDUDE"], "Crocs, Inc.")
    assert [(p.title, p.kind) for p in pages] == [("Hey Dude", "named")]
    assert consumer.named_brand_pages(["Rockstar"], "Celsius Holdings, Inc.") == []
    assert consumer.named_brand_pages(["Alani Nu"], "Celsius Holdings, Inc.") == []   # part of the name is not it


def test_revenue_reads_quarters_and_growth_on_a_year_earlier(monkeypatch):
    from trade_researcher.dataflows.sources import events

    values = {("2025-03-31", 0): 900e6, ("2025-06-30", 0): 1000e6, ("2025-06-30", 1): 1900e6,
              ("2026-03-31", 0): 990e6, ("2026-06-30", 0): 1200e6}
    monkeypatch.setattr(events.sec_edgar, "line_items", lambda *a: {"Revenue": (values, "USD")})
    block = events.revenue("CROX", "2026-10-06")
    assert block.available
    assert block.metrics["last_quarter_end"] == "2026-06-30"
    assert block.metrics["last_quarter_revenue_m"] == 1200 and block.metrics["yoy_growth_pct"] == 20.0
    assert block.metrics["growth_by_quarter_pct"][-2] == "2026-03-31:10.0"


def test_massive_profile_reads_size_and_business(monkeypatch):
    from trade_researcher.dataflows.sources import massive

    seen = {}

    def fake_get(path, params=None):
        seen.update(path=path, params=params)
        return {"results": {"market_cap": 5.6e9, "total_employees": 7900, "sic_description": "RUBBER & PLASTICS FOOTWEAR",
                            "description": "Crocs and HEYDUDE brands.", "homepage_url": "https://www.crocs.com"}}

    monkeypatch.setattr(massive, "get", fake_get)
    block = massive.profile("crox", "2026-09-30")
    assert seen == {"path": "/v3/reference/tickers/CROX", "params": {"date": "2026-09-30"}}
    assert block.metrics == {"market_cap_bn": 5.6, "employees": 7900, "industry": "Rubber & Plastics Footwear"}
    assert block.lines[0] == "Business: Crocs and HEYDUDE brands."
