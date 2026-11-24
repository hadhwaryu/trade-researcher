"""The watch loop, offline: detectors' parsing, the verdicts, and which tickers a pass checks."""

import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta

import pytest

from trade_researcher.watch import loop, triggers as tr
from trade_researcher.watch.triggers import PostImpact, Trigger
from trade_researcher.watch.verify import Check, Verification, judge

VALID = {"PCVX", "FIGR", "U", "AMD", "NVDA", "INTC", "SMH", "XLV", "BOXL", "TSLA"}
NAMES = {"PCVX": "Vaxcyte, Inc.", "FIGR": "Figure Technology Solutions, Inc.", "U": "Unity Software Inc.",
         "BOXL": "Boxlight Corp"}


@pytest.fixture(autouse=True)
def symbols(monkeypatch):
    monkeypatch.setattr(tr, "valid_tickers", lambda: VALID)
    monkeypatch.setattr(tr, "company_name", lambda t: NAMES.get(t, ""))
    monkeypatch.setattr(tr, "ticker_for_cik", lambda cik: {"1624512": "BOXL"}.get(str(int(cik))))


def _article(title, tickers, publisher="GlobeNewswire Inc.", tone=None, id_=None):
    insights = [{"ticker": t, "sentiment": tone} for t in tickers] if tone else []
    return {"id": id_ or title, "title": title, "tickers": tickers, "publisher": {"name": publisher},
            "insights": insights, "article_url": "https://example.com/a"}


# ---------------------------------------------------------------- news

def test_a_company_press_release_is_a_trigger():
    found = tr.news_triggers([_article("Vaxcyte Announces Pricing of Public Offering", ["PCVX"], tone="positive")],
                             VALID)
    assert [(t.ticker, t.source) for t in found] == [("PCVX", "Massive news")]
    assert found[0].headline.startswith("press release: Vaxcyte") and "tone positive" in found[0].headline


def test_someone_elses_release_tagged_to_a_ticker_is_not():
    found = tr.news_triggers([_article("Bake3D Introduces an AI Motion Engine for Games", ["U"])], VALID)
    assert found == []


def test_law_firm_notices_and_calendar_notices_are_skipped():
    articles = [_article("Vaxcyte Securities Fraud Class Action - Investors who lost money", ["PCVX"]),
                _article("Figure Technology to Release Third Quarter Results on October 29", ["FIGR"])]
    assert tr.news_triggers(articles, VALID) == []


def test_two_publishers_make_a_story_and_a_roundup_does_not():
    articles = [_article("AMD wins a hyperscaler order", ["AMD"], publisher="Reuters", id_="1"),
                _article("AMD shares jump on order", ["AMD", "NVDA"], publisher="Benzinga", id_="2"),
                _article("Ten stocks to watch", ["AMD", "NVDA", "INTC", "TSLA", "SMH"], publisher="Zacks", id_="3")]
    found = tr.news_triggers(articles, VALID)
    assert [t.ticker for t in found] == ["AMD"]
    assert found[0].headline.startswith("2 articles from 2 publishers")


# ----------------------------------------------------------------- SEC

_FEED = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>8-K - Boxlight Corp (0001624512) (Filer)</title>
<link rel="alternate" href="https://www.sec.gov/a-index.htm"/>
<summary type="html">&lt;b&gt;Filed:&lt;/b&gt; 2026-10-06 &lt;br&gt;Item 1.01: Entry into a Material Definitive
Agreement &lt;br&gt;Item 9.01: Financial Statements</summary><id>urn:acc-1</id></entry>
<entry><title>8-K - Boxlight Corp (0001624512) (Filer)</title>
<summary type="html">&lt;br&gt;Item 8.01: Other Events &lt;br&gt;Item 5.02: Departure</summary><id>urn:acc-2</id></entry>
<entry><title>8-K - QuasarEdge Acquisition Corp (0001624512) (Filer)</title>
<summary type="html">&lt;br&gt;Item 1.01: Agreement</summary><id>urn:acc-spac</id></entry>
<entry><title>8-K - Unknown Co (0009999999) (Filer)</title>
<summary type="html">&lt;br&gt;Item 1.01: Agreement</summary><id>urn:acc-3</id></entry>
</feed>"""


def test_sec_feed_keeps_market_moving_items_of_listed_filers():
    found = tr.sec_triggers(ET.fromstring(_FEED))
    assert [(t.ticker, t.key) for t in found] == [("BOXL", "sec:urn:acc-1")]
    assert "1.01 material agreement signed" in found[0].headline and found[0].url.endswith("a-index.htm")


# --------------------------------------------------------------- posts

class _Reader:
    def __init__(self, impact):
        self.impact = impact

    def with_structured_output(self, schema):
        impact = self.impact

        class Bound:
            def invoke(self, prompt):
                return impact

        return Bound()


def test_a_post_becomes_triggers_for_the_tickers_it_concerns():
    llm = _Reader(PostImpact(market_moving=True, tickers=["intc", "SMH", "ZZZZ"], direction="up",
                             why="A government stake in Intel."))
    found = tr._post_triggers(llm, "Trump", "Trump (Truth Social)", [("p1", "Intel is doing great. $TSLA too", "u")])
    assert [t.ticker for t in found] == ["TSLA", "INTC", "SMH"]           # cashtags, then the model's, valid only
    assert all(t.direction == "up" and t.key.startswith("post:p1:") for t in found)


def test_a_political_post_gives_nothing():
    llm = _Reader(PostImpact(market_moving=False, tickers=["SPY"], direction="unclear", why="Politics."))
    assert tr._post_triggers(llm, "Trump", "Trump (Truth Social)", [("p2", "MY RALLIES ARE GREAT", "u")]) == []


def test_trump_feed_reads_new_posts_oldest_first(monkeypatch):
    rss = """<rss><channel>
      <item><title>t</title><description><![CDATA[<p>Newest post about Intel and chips</p>]]></description>
        <guid>g2</guid><link>l2</link><pubDate>Tue, 06 Oct 2026 15:25:01 +0000</pubDate></item>
      <item><title>t</title><description><![CDATA[<p>Older post about tariffs on pharma</p>]]></description>
        <guid>g1</guid><link>l1</link><pubDate>Tue, 06 Oct 2026 14:00:00 +0000</pubDate></item>
      <item><title>t</title><description><![CDATA[<p>Too old to be news to the loop</p>]]></description>
        <guid>g0</guid><link>l0</link><pubDate>Mon, 05 Oct 2026 10:00:00 +0000</pubDate></item>
    </channel></rss>"""

    class Response:
        content = rss.encode()

        def raise_for_status(self):
            pass

    monkeypatch.setattr(tr.requests, "get", lambda *a, **k: Response())
    posts = tr.trump_posts(datetime(2026, 10, 6, tzinfo=UTC))
    assert [p[0] for p in posts] == ["g1", "g2"]
    assert posts[1][1] == "Newest post about Intel and chips"


def test_x_first_poll_only_sets_the_mark(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "tok")
    monkeypatch.setattr(tr, "x_posts", lambda since: ([("9", "elonmusk", "$TSLA up", "u")], "9"))
    state = {}
    assert tr.x_followed(None, state) == [] and state["x_since_id"] == "9"
    assert [t.ticker for t in tr.x_followed(None, state)] == ["TSLA"]


# ------------------------------------------------------------- verdicts

def _v(sources=("StockTwits trending",), filing=False, news=False, price=False, change=0.0, crowd=False,
       whale=False, small=False, price_known=True, last=25.0):
    triggers = [Trigger("TSLA", s, "h", f"k{i}") for i, s in enumerate(sources)]
    checks = {"social": Check(crowd, "crowd"), "news": Check(news, "news"), "filing": Check(filing, "filing"),
              "price": Check(price if price_known else None, "price", {"change_pct": change, "price": last}),
              "float": Check(small, "float"), "whale": Check(whale, "whale")}
    v = Verification("TSLA", triggers, checks)
    judge(v)
    return v


def test_verdicts():
    assert _v(sources=("SEC 8-K",)).verdict == "EARLY"
    assert _v(news=True, price=True, change=4).verdict == "CONFIRMED"
    assert _v(filing=True, price=True, change=-14).verdict == "PRICED_IN"
    assert _v(sources=("Trump (Truth Social)",)).verdict == "EARLY"
    assert _v(sources=("Massive movers",), price=True, change=12).verdict == "UNEXPLAINED_MOVE"
    assert _v(crowd=True).verdict == "RUMOR"
    assert _v().verdict == "NOISE"
    assert _v(sources=("SEC 8-K",), price_known=False).verdict == "NO_PRICE"


def test_desk_runs_go_to_real_setups_and_whale_backed_rumors():
    assert _v(sources=("SEC 8-K",)).worth_a_desk_run
    assert not _v(crowd=True).worth_a_desk_run
    assert _v(crowd=True, whale=True).worth_a_desk_run
    assert not _v(filing=True, price=True, change=-14).worth_a_desk_run
    assert not _v(sources=("SEC 8-K",), last=0.10).worth_a_desk_run        # sub-dollar: logged only


def test_score_rewards_several_sources_and_whales():
    assert _v(sources=("SEC 8-K", "Massive news"), whale=True).score == 5
    assert _v(sources=("SEC 8-K",)).score == 3


# ---------------------------------------------------------------- loop

def test_market_hours_set_the_interval():
    ny_open = datetime(2026, 10, 6, 14, 0, tzinfo=UTC)          # 10:00 in New York, a Tuesday
    assert loop.market_open(ny_open) and loop.interval_minutes(ny_open) == 5
    assert loop.interval_minutes(ny_open + timedelta(hours=8)) == 30
    assert not loop.market_open(datetime(2026, 10, 10, 15, 0, tzinfo=UTC))   # Saturday


def test_pick_puts_multi_source_first_caps_a_busy_feed_and_honours_cooldown(tmp_path):
    state = loop.WatchState(tmp_path / "s.json", checked={"NVDA": time.time()})
    new = [Trigger(f"S{i}", "SEC 8-K", "h", f"sec{i}") for i in range(10)]
    new += [Trigger("AMD", "Reddit hot posts", "h", "rd"), Trigger("AMD", "Massive movers", "h", "mv"),
            Trigger("NVDA", "Massive news", "h", "nw")]
    chosen = loop.pick(new, state, cooldown_hours=3, max_checks=20, per_source=6)
    tickers = [t for t, _ in chosen]
    assert tickers[0] == "AMD"                                    # two sources at once
    assert sum(t.startswith("S") for t in tickers) == 6           # one feed's share
    assert "NVDA" not in tickers and "nw" in state.seen           # cooled down: noted, not alerted
    assert "sec9" not in state.seen                               # left for the next pass


def test_state_round_trips_and_forgets_old_keys(tmp_path):
    path = tmp_path / "watch" / "state.json"
    state = loop.WatchState(path, seen={"new": time.time(), "old": 0.0}, marks={"x_since_id": "5"})
    state.save()
    again = loop.WatchState.load(path)
    assert set(again.seen) == {"new"} and again.marks == {"x_since_id": "5"}


def test_news_check_falls_back_to_yahoo_headlines_that_name_the_company(monkeypatch):
    from trade_researcher.dataflows.sources.events import Block
    from trade_researcher.watch import verify

    monkeypatch.setattr(verify.massive, "configured", lambda: True)
    monkeypatch.setattr(verify.massive, "get", lambda *a, **k: {"results": []})
    monkeypatch.setattr(verify, "company_name", lambda t: "ArriVent BioPharma, Inc.")
    headlines = [{"at": "2026-10-06T12:00:00Z", "kind": "media", "source": "Zacks", "text": "Biotech stocks slide"},
                 {"at": "2026-10-06T13:00:00Z", "kind": "media", "source": "GlobeNewswire",
                  "text": "ArriVent Announces Program Update from the Phase 3 FURVENT Trial"}]
    monkeypatch.setattr(verify.events, "news", lambda *a, **k: Block("News", True, timeline=headlines))
    check = verify.check_news("AVBP", "2026-10-06")
    assert check.hit and "1 headline naming the company" in check.detail and "FURVENT" in check.detail
    monkeypatch.setattr(verify.events, "news", lambda *a, **k: Block("News", True, timeline=headlines[:1]))
    assert verify.check_news("AVBP", "2026-10-06").hit is False          # a sector headline is not about it


def test_triage_sends_the_best_real_setups_deep_and_says_why_the_rest_are_not():
    def named(ticker, **kw):
        v = _v(**kw)
        v.ticker = ticker
        return v

    early = named("EARLY", sources=("SEC 8-K", "StockTwits trending"), filing=True, crowd=True)
    confirmed = named("CONF", sources=("SEC 8-K", "Massive news"), filing=True, news=True, price=True, change=3.0)
    also = named("ALSO", sources=("Massive news",), news=True, price=True, change=2.0)
    priced = named("DONE", sources=("Massive news",), news=True, price=True, change=14.0)
    noise = named("NOISE")
    penny = named("PENNY", sources=("SEC 8-K",), filing=True, last=0.4)
    out = {v.ticker: why for v, why in loop.triage([noise, priced, also, penny, confirmed, early], deep=2)}
    assert [t for t, why in out.items() if why == "deep"] == ["EARLY", "CONF"]
    assert out["ALSO"].startswith("skipped: qualified, but only the best 2")
    assert "--top" in out["ALSO"]
    assert "already moved 10%+" in out["DONE"] and "nothing else backs it" in out["NOISE"]
    assert out["PENNY"] == "skipped: under $5 a share"


def test_news_backed_by_yahoo_says_so():
    v = _v(sources=("StockTwits trending",), price=True, change=3.0)
    v.checks["news"] = Check(True, "0 articles in 24h; Yahoo: 2 headlines naming the company, e.g. Barron's: x")
    judge(v)
    assert "news (Yahoo: 2 headlines naming the company)" in v.reason and "0 articles" not in v.reason


def test_volume_is_judged_against_the_time_of_day():
    from trade_researcher.watch.verify import day_share

    ny = loop._NY
    assert day_share(datetime(2026, 10, 7, 10, 0, tzinfo=ny)) == pytest.approx(0.147, abs=0.01)   # 30 minutes in
    assert 0.55 < day_share(datetime(2026, 10, 7, 13, 0, tzinfo=ny)) < 0.7
    assert day_share(datetime(2026, 10, 7, 17, 0, tzinfo=ny)) == 1.0                              # after the close
    assert day_share(datetime(2026, 10, 10, 11, 0, tzinfo=ny)) == 1.0                             # a Saturday
