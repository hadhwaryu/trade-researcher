"""Report story visual: call-first card, chapter scroll highlight, collapsible dense sections."""

from __future__ import annotations

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import html_report
from trade_researcher.desk.html_report import render
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import derive
from trade_researcher.desk.signals import Dossier, compute_signals

CALL = {
    "headline": "Vaxcyte raises $1B a day after its Phase 3 win",
    "blip": "b", "whats_happening": "w", "under_the_radar": "u",
    "primary_catalyst": "Q3 report", "catalyst_date": "2026-11-03",
    "horizon_days": 28, "horizon_reason": "r", "conviction": 60,
    "scenarios": [
        {"name": "Dilution", "direction": "down", "probability_pct": 40, "move_pct": -12, "trigger": "a"},
        {"name": "Reclaim", "direction": "up", "probability_pct": 60, "move_pct": 13, "trigger": "d"},
    ],
    "near_term": {"sessions": 3, "direction": "down", "probability_pct": 65,
                  "move_low_pct": -2, "move_high_pct": -6, "why": "supply"},
    "watch": ["$62"], "invalidation": "close above $72",
}

_SHARED = (
    "--ink", "--ink-muted", "--line", "--up", "--down", "--good", "--gap",
    "--font-call", "--font-ui", "--font-num", "--radius",
)


def _result():
    d = Dossier("PCVX", "2026-10-06", name="Vaxcyte, Inc.")
    d.social = {"stocktwits": Feed("StockTwits", True, {"msgs_per_day": 67, "bull_share_labelled": 0.25})}
    d.blocks = {
        "massive_news": Block("n", True, {
            "articles": 1, "net_tone": 0.5, "positive": 1, "negative": 0, "neutral": 0,
            "wire_count": 1, "media_count": 0, "days": 14,
            "stories": [], "deals": [],
        }),
        "peers": Block("p", True, {
            "peers": ["P1"], "peer_rows": [{"ticker": "P1", "ret_5d_pct": 3.0, "ret_20d_pct": 5.0}],
            "vs_peers_5d_pts": -2.0, "peer_median_5d_pct": 3.0, "ret_5d_pct": 1.0,
        }),
        "short_flow": Block("s", True, {
            "short_interest": 1_500_000, "days_to_cover": 2.5,
            "si_change_vs_prior_report_pct": 12.0, "short_vol_ratio_5d_pct": 45.0,
            "short_vol_ratio_shift_pts": 3.0,
        }),
        "short": Block("ys", True, {"short_pct_float": 8.2}),
        "sec": Block("s", True, {"offering_filings": 0}),
        "earnings": Block("e", True, {"days_to_report": 28}),
        "options": Block("o", True, {"unusual_premium_usd": 0}),
        "price": Block("p", True, {
            "close": 66.7, "ret_1d_pct": -9.6, "ret_5d_pct": 18.0, "ret_20d_pct": 25.0,
            "volume_vs_20d_avg": 4.6, "volume_vs_prior": 3.2, "high": 70.0, "low": 64.0,
        }),
        "massive_calendar": Block("c", True, {"next_earnings": "2026-11-03"}),
        "street": Block("Street / analyst (Yahoo)", True, {
            "available": True, "pill": "Street ↑ · +20% to $80", "label": "Bullish", "value": 1,
            "target": 80.0, "target_text": "$80.00", "upside": 20.0, "upside_text": "+20.0%",
            "n_analysts": 12, "recommendation_key": "Buy", "recommendation_mean": 2.1,
            "note": "Buy · 12 analysts", "upgrades": 1, "downgrades": 0,
            "actions": [], "rating_news": [],
            "related": {"yahoo": "https://finance.yahoo.com/quote/PCVX/analysis"},
        }),
    }
    compute_signals(d)
    r = CatalystResult("PCVX", dossier=d, state={"call": CALL})
    r.derived = derive(CALL, d.coverage, 7.3)
    return r


def _full_card(page: str) -> str:
    art = page[page.index('<article class="card"'):page.index("</article>") + len("</article>")]
    return art[art.index('<div class="full">'):]


def test_full_card_first_viewport_is_call_then_kill():
    """R1: ticker → setup → chance · bias · action → kill, before Street/evidence/timeline/price."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    head = full.index('class="head"')
    setup = full.index('class="setup"')
    metrics = full.index("call-metrics")
    kill = full.index("kill-line")
    street = full.index("Street view")
    evidence = full.index("How solid is the evidence?")
    timeline = full.index("When it showed up")
    price = full.index("What the price has done")
    assert head < setup < metrics < kill < evidence
    assert kill < timeline < price
    assert kill < street  # Street lives under Chatter / Massive after Watch
    chunk = full[metrics:kill]
    assert "bias" in chunk.lower()
    assert "action" in chunk.lower()
    assert "chance" in chunk.lower() or "%" in chunk
    assert "close above $72" in full[kill:evidence]


def test_full_card_point_form_section_hierarchy():
    """desk-researcher-ux R9 / report-call-first: chapter order; fields kept; no outline labels."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    order = ("call", "why", "watch", "evidence", "chatter", "price")
    positions = []
    for sec in order:
        marker = f'data-sec="{sec}"'
        assert marker in full, f"missing section {sec}"
        positions.append(full.index(marker))
    assert positions == sorted(positions)
    for label in ("Call", "Why", "Watch / kill", "Evidence / gaps", "Chatter / Massive"):
        assert f'class="sec-label">{label}</h2>' not in full
    assert "call-metrics" in full
    assert "close above $72" in full
    assert "Street view" in full
    assert "How solid is the evidence?" in full
    assert "Wire &amp; tape" in full or "Massive" in full
    assert "What the price has done" in full
    # Chance/bias/action still present and not invented.
    assert "bias" in full.lower() and "action" in full.lower()


def test_chapter_nav_sticky_and_scroll_highlight():
    """R2: sticky chapter nav + JS/CSS hooks that mark the in-view chapter."""
    page = render([_result()], "2026-10-06")
    css = html_report._CSS
    assert "position:sticky" in css or "position: sticky" in css
    assert ".card-nav" in css
    assert ".card-nav button.is-active" in css.replace(" ", "") or "button.is-active" in css
    full = _full_card(page)
    for chapter in ("decision", "evidence", "chatter", "price"):
        assert f'data-nav="{chapter}"' in full
        assert f'data-chapter="{chapter}"' in page
    assert "IntersectionObserver" in page
    spy = page[page.index("function chapterSpy"):page.index("chapterSpy();")]
    assert "querySelectorAll('[data-chapter=" in spy
    assert "querySelector('[data-chapter=" not in spy


def test_dense_sections_collapsible_decision_open():
    """R3 / call-first R5: evidence, timeline, Street collapsible and start closed; call open."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    assert full.count('class="story-section"') >= 3
    for label in ("How solid is the evidence?", "When it showed up", "Street view"):
        assert label in full
        idx = full.index(label)
        tag = full[full.rfind("<details", 0, idx):full.index(">", full.rfind("<details", 0, idx)) + 1]
        assert "story-section" in tag
        assert " open" not in tag and 'open="' not in tag
    first_story = full.index('<details class="story-section"')
    decision = full[full.index('id="PCVX-decision"'):first_story]
    assert "<details" not in decision
    assert "call-metrics" in decision
    assert "kill-line" in decision


def test_story_beats_use_semantic_color_not_pill_hero():
    """R4: semantic up/down/good/gap; ticker ink; call-metrics/kill styled; no pill hero."""
    css = html_report._CSS
    compact = css.replace(" ", "")
    for tok in ("--up:", "--down:", "--good:", "--gap:"):
        assert tok in compact or tok.replace(":", ": ") in css
    assert ".head .t" in css
    rule_start = css.find(".head .t")
    rule = css[rule_start:css.find("}", rule_start) + 1]
    assert "var(--ink)" in rule
    assert "var(--accent)" not in rule and "var(--brand)" not in rule
    assert ".call-metrics" in css
    assert ".kill-line" in css
    assert "border-radius:999px" not in _rule_body(css, ".call-metrics")
    for bad in ("border-radius:14px", "border-radius:12px", "border-radius:10px", "border-radius:8px"):
        assert bad not in compact
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    assert 'class="t"' in full[full.index('class="head"'):full.index('class="setup"')]


def _rule_body(css: str, selector: str) -> str:
    i = css.find(selector)
    if i < 0:
        return ""
    brace = css.find("{", i)
    end = css.find("}", brace)
    return css[brace:end + 1] if brace >= 0 and end >= 0 else ""


def test_no_remote_assets_and_shared_tokens():
    """R7: shared desk tokens; no remote fonts/stylesheets/frameworks."""
    page = render([_result()], "2026-10-06")
    css = html_report._CSS
    for name in _SHARED:
        assert name in css, f"missing token {name}"
    blob = css + page
    assert "fonts.googleapis" not in blob
    assert "cdn.jsdelivr" not in blob.lower()
    assert "unpkg.com" not in blob
    assert "@import" not in css
    assert "stylesheet" not in page.lower() or 'rel="stylesheet"' not in page.lower()


def test_full_card_polish_readable_measure_no_horizontal_clip():
    """desk-run-landing R7/R8: story measure, wrapping grids, fields kept."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    assert 'class="card-story' in full
    css = html_report._CSS.replace(" ", "")
    assert ".card-story{" in css
    assert "minmax(0,1fr)" in css
    assert "overflow-wrap:anywhere" in css or "overflow-wrap:break-word" in css
    main = _rule_body(html_report._CSS, "main")
    assert "overflow-x:hidden" not in main.replace(" ", "")
    # Existing story fields still on the card after polish.
    for needle in (
        "Street view", "How solid is the evidence?", "When it showed up",
        "What the price has done", "close above $72", "call-metrics",
    ):
        assert needle in full
    assert "bias" in full.lower() and "action" in full.lower()


def test_batch_intro_keeps_a_readable_measure_inside_the_panel():
    page = render([_result()], "2026-10-06")
    assert '<div class="report-intro">' in page
    rule = _rule_body(html_report._CSS, ".report-intro > p")
    assert "max-width:42rem" in rule.replace(" ", "")
