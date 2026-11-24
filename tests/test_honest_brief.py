"""The brief may claim an explanation only from articles that fit the move."""

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.desk.decision import board, decide, net_sentiment, two_week_chance
from trade_researcher.desk.outlook import evidence, timeline
from trade_researcher.desk.signals import Dossier


def _story(date: str, title: str, tone: str, publisher: str = "Zacks") -> dict:
    return {"date": date, "title": title, "tone": tone, "publisher": publisher, "kind": "media"}


def _price_move(**price) -> Dossier:
    """A down week with no recent filing, so the checklist is the price-move one."""
    metrics = {
        "close": 99.86, "ret_1d_pct": -15.2, "ret_5d_pct": -24.0, "stage": "started",
        "volume_vs_20d_avg": 1.6, "similar_10d_n": 34, "similar_10d_up_pct": 68,
        **price,
    }
    d = Dossier("CRDO", "2026-11-21", name="Credo Technology Group Holding Ltd")
    d.blocks["price"] = Block("p", True, metrics)
    return d


def _news(d: Dossier, stories: list[dict], net_tone: float) -> None:
    timeline_rows = [
        {"at": f"{s['date']}T12:00:00Z", "kind": "media", "source": s["publisher"],
         "text": s["title"], "tone": s["tone"], "tickers": 2}
        for s in stories
    ]
    d.blocks["massive_news"] = Block(
        "Massive news", True,
        {"articles": len(stories), "net_tone": net_tone, "stories": stories,
         "positive": sum(s["tone"] == "positive" for s in stories),
         "negative": sum(s["tone"] == "negative" for s in stories)},
        timeline=timeline_rows,
    )


def _explanation(d: Dossier):
    _kind, items = evidence(d, timeline(d))
    return next(i for i in items if i.label == "An explanation found")


def test_missing_story_list_keeps_the_stored_tone():
    d = _price_move()
    d.blocks["massive_news"] = Block(
        "n", True, {"articles": 2, "net_tone": 0.6},
        timeline=[{"at": "2026-11-20T12:00:00Z", "kind": "media", "source": "Zacks",
                   "text": "CRDO slides", "tone": "negative", "tickers": 1}])
    news = next(r for r in board(d) if r.source == "News")
    assert news.direction > 0 and "tone +0.60" in news.detail

    quiet = _price_move()
    quiet.blocks["massive_news"] = Block("n", True, {"articles": 0, "stories": [], "net_tone": None})
    quiet.blocks["news"] = Block("News", True, {"articles": 2, "source": "yahoo"})
    row = next(r for r in board(quiet) if r.source == "News")
    assert row.direction == 0 and "Yahoo" in row.detail


def test_mismatched_articles_do_not_explain_or_vote():
    d = _price_move()
    _news(d, [
        _story("2026-11-20", "Applied Materials Tops Estimates", "positive", "Zacks"),
        _story("2026-11-20", "CRDO vs MRVL: Which AI Stock Is Better", "positive"),
        _story("2026-11-01", "CRDO downgraded on a guide cut", "negative"),
    ], net_tone=0.83)
    item = _explanation(d)
    news = next(r for r in board(d) if r.source == "News")
    assert item.points == 0
    assert "nothing explains" in item.detail
    assert news.direction == 0 and news.strength == 0 and news.has_data
    assert "match" in news.detail
    assert d.m("massive_news")["net_tone"] == 0.83


def test_matching_article_or_filing_can_explain():
    d = _price_move()
    _news(d, [
        _story("2026-11-20", "CRDO slides as the sector is sold", "negative"),
        _story("2026-11-20", "Applied Materials Tops Estimates", "positive", "Zacks"),
    ], net_tone=0.5)
    item = _explanation(d)
    news = next(r for r in board(d) if r.source == "News")
    assert item.points == 30
    assert news.direction < 0
    assert d.m("massive_news")["net_tone"] == 0.5

    filed = _price_move()
    _news(filed, [
        _story("2026-11-20", "CRDO vs MRVL: Which AI Stock Is Better", "positive"),
    ], net_tone=1.0)
    filed.blocks["massive_news"].timeline.append({
        "at": "2026-11-18T15:00:00Z", "kind": "wire", "source": "GlobeNewswire",
        "text": "Credo Announces a routine product update", "tone": "positive", "tickers": 1,
    })
    release = _explanation(filed)
    assert release.points == 30
    assert "release" in release.detail or "filing" in release.detail


def _scenario_math(odds: str) -> str:
    from trade_researcher.desk.outlook import _odds_math

    return _odds_math(odds)


def test_decision_line_shows_scenario_math():
    from tests.test_outlook import _result
    from trade_researcher.desk.html_report import decision_box

    brief = _result().outlook
    dec = brief.decision
    setup, raw = dec.setup, dec.p_up
    math = _scenario_math(brief.odds)
    html = decision_box(dec, brief)
    decision = "\n".join(dict(brief.sections())["DECISION"])
    assert math in html and brief.rating in html
    assert math in decision and brief.rating in decision
    assert dec.setup == setup and dec.p_up == raw


def test_decision_box_escapes_vendor_text():
    from tests.test_outlook import _result
    from trade_researcher.desk.html_report import decision_box

    brief = _result().outlook
    brief.odds = '60% down, 25% up, expected -2.4% <script>alert(1)</script>'
    brief.rating = 'Real catalyst <b>no clear edge</b>'
    html = decision_box(brief.decision, brief)
    assert "&lt;script&gt;" in html and "&lt;b&gt;no clear edge&lt;/b&gt;" in html
    assert "<script>" not in html
    assert "catalyst <b>no clear edge</b>" not in html


def test_insider_line_dates_the_sales():
    from trade_researcher.dataflows.sources.events import sale_window

    d = _price_move()
    value = 66_418_254
    d.blocks["insiders"] = Block("Insiders", True, {
        "sales": 15, "sale_value_usd": value, "open_market_buys": 0,
        "sale_start": "2026-10-01", "sale_end": "2026-10-27",
        "sale_price_low": 155.32, "sale_price_high": 226.18,
    })
    row = next(r for r in board(d) if r.source == "Insiders")
    assert row.direction == -1
    assert row.strength == min(1.0, value / 50_000_000)
    assert "2026-10-01" in row.detail and "2026-10-27" in row.detail
    assert "155.32" in row.detail and "226.18" in row.detail
    span = sale_window([
        {"Start Date": "2026-10-27", "Text": "Sale at price 155.32 - 168.02 per share.", "Value": 100},
        {"Start Date": "2026-10-01", "Text": "Sale at price 205.00 per share.", "Value": 100},
        {"Start Date": "2026-10-06", "Text": "Sale at price 211.06 - 226.18 per share.", "Value": 100},
    ])
    assert span["sale_start"] == "2026-10-01" and span["sale_end"] == "2026-10-27"
    assert span["sale_price_low"] == 155.32 and span["sale_price_high"] == 226.18


def test_thin_hype_does_not_say_building():
    from trade_researcher.dataflows.sources.social import Feed

    d = _price_move()
    d.social["stocktwits"] = Feed(
        "StockTwits", True,
        {"msgs_per_day": 40, "last_24h_vs_prior_daily": 4, "messages": 80,
         "unique_authors": 70, "bull_share_labelled": 0.72})
    dec = decide(d, {}, {}, evidence=65)
    ten = next(h for h in dec.horizons if h.sessions == 10)
    assert dec.hype_verdict == "Thin hype"
    assert "building" not in ten.hype_outlook.lower()
    assert dec.p_up == two_week_chance(68, net_sentiment(board(d)), None)


def test_news_gap_is_in_the_brief():
    from trade_researcher.desk.html_report import decision_box
    from trade_researcher.desk.outlook import build
    from trade_researcher.desk.runner import CatalystResult
    from trade_researcher.desk.schemas import derive

    d = _price_move()
    note = "news unavailable <script>"
    d.blocks["news"] = Block("News", False, note=note)
    call = {"headline": "CRDO sold off", "scenarios": [
        {"name": "Bounce", "direction": "up", "probability_pct": 60, "move_pct": 4, "trigger": "a"},
        {"name": "Fade", "direction": "down", "probability_pct": 40, "move_pct": -6, "trigger": "b"},
    ]}
    result = CatalystResult("CRDO", dossier=d, state={"call": call})
    result.derived = derive(call, d.coverage, None)
    brief = build(result)
    text = "\n".join(line for _heading, lines in brief.sections() for line in lines)
    assert "General news is a gap" in text and note in text
    html = decision_box(brief.decision, brief)
    assert "General news is a gap" in html and "&lt;script&gt;" in html
    assert "<script>" not in html


def test_chance_formula_unchanged_when_articles_qualify():
    d = _price_move()
    _news(d, [
        _story("2026-11-20", "CRDO slides as the sector is sold", "negative"),
        _story("2026-11-19", "Credo falls with the connectivity group", "negative", "Barron's"),
    ], net_tone=-1.0)
    dec = decide(d, {}, {}, evidence=65)
    sentiment = net_sentiment(board(d))
    assert dec.p_up == two_week_chance(68, sentiment, None)
    assert d.m("massive_news")["net_tone"] == -1.0
