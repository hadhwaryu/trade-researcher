"""Report call-first card: call → metrics → kill → Related, then dense story."""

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


def test_first_viewport_is_call_metrics_kill_then_related():
    """R1: ticker → setup → metrics → kill, then Related, before dense sections."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    head = full.index('class="head"')
    setup = full.index('class="setup"')
    metrics = full.index("call-metrics")
    kill = full.index("kill-line")
    related = full.index('class="related"')
    street = full.index("Street view")
    evidence = full.index("How solid is the evidence?")
    price = full.index("What the price has done")
    assert head < setup < metrics < kill < related
    assert related < evidence
    assert related < street
    assert related < price
    chunk = full[metrics:kill]
    assert "bias" in chunk.lower()
    assert "action" in chunk.lower()
    assert "usable" in chunk.lower() and "raw" in chunk.lower()
    assert "chance " not in chunk.lower()
    assert "close above $72" in full[kill:related]


def test_related_strip_under_call_above_dense():
    """R2: Related strip lists known click-outs under the call, above dense story."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    related_at = full.index('class="related"')
    block = full[related_at:related_at + 800]
    assert "Related:" in block
    for label in ("StockTwits", "Reddit", "ApeWisdom", "X search", "Yahoo analysis"):
        assert label in block
    assert "stocktwits.com/symbol/PCVX" in block
    # First Related must sit before Evidence chapter body.
    assert related_at < full.index("How solid is the evidence?")


def test_one_call_first_surface_no_pre_story_splash():
    """R3: no separate judgment splash; Go/No + gates + target live with the call."""
    page = render([_result()], "2026-10-06")
    css = html_report._CSS.replace(" ", "")
    # Full story is the card — not toggled behind a judgment-only hero.
    assert ".card.is-open .full{display:none}" not in css
    assert 'class="judgment"' not in page
    full = _full_card(page)
    assert "call-metrics" in full
    assert 'class="call-marks"' in full
    assert 'class="verdict"' in full
    # Go/No (Setup vs not) still readable on the call surface.
    assert ">Go<" in full or ">No<" in full
    assert 'class="expect"' in full and 'class="target"' in full


def test_no_outline_sec_labels_chapters_carry_nav():
    """R4: no Call/Why/Watch/Evidence/Chatter outline labels; chapters navigate."""
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    for label in ("Call", "Why", "Watch / kill", "Evidence / gaps", "Chatter / Massive"):
        assert f'class="sec-label">{label}</h2>' not in full
        assert f">{label}</h2>" not in full or label == "What the price has done"
    for chapter in ("decision", "evidence", "chatter", "price"):
        assert f'data-nav="{chapter}"' in full
        assert f'data-chapter="{chapter}"' in page
    # Fields still present.
    for needle in (
        "call-metrics", "close above $72", "Street view",
        "How solid is the evidence?", "What the price has done",
    ):
        assert needle in full


def test_dense_sections_start_collapsed_call_open():
    """R5: evidence/timeline/Street/debate/radar start collapsed; call stays open."""
    r = _result()
    r.state["debate"] = {"history": "Bull says up.\nBear says down."}
    r.state["radar_report"] = "Nobody is talking about dilution risk."
    page = render([r], "2026-10-06")
    full = _full_card(page)
    first_details = full.index('<details class="story-section"')
    lead = full[:first_details]
    assert "call-metrics" in lead
    assert "kill-line" in lead
    assert 'class="related"' in lead
    assert "<details" not in lead
    for label in (
        "How solid is the evidence?",
        "When it showed up",
        "Street view",
        "Bull / Bear debate",
        "Radar: what is not being discussed",
    ):
        assert label in full
        idx = full.index(label)
        open_tag = full.rfind("<details", 0, idx)
        assert open_tag != -1
        tag = full[open_tag:full.index(">", open_tag) + 1]
        assert "story-section" in tag
        assert " open" not in tag and 'open="' not in tag


def _rule_body(css: str, selector: str) -> str:
    i = css.find(selector)
    if i < 0:
        return ""
    brace = css.find("{", i)
    end = css.find("}", brace)
    return css[brace:end + 1] if brace >= 0 and end >= 0 else ""


def test_type_jobs_semantic_color_low_radius():
    """R6: serif on setup (and ticker); mono metrics; semantic color; radius ≤2."""
    from trade_researcher.desk.desk_css import TYPE_BASE

    css = html_report._CSS
    page = render([_result()], "2026-10-06")
    full = _full_card(page)
    assert ".setup" in TYPE_BASE and "var(--font-call)" in TYPE_BASE.replace(" ", "")
    # Serif is for the setup sentence — not quiet Go/No / generic .verdict / .call.
    serif_line = next(
        ln for ln in TYPE_BASE.replace("\n", "").split("}")
        if "font-family:var(--font-call)" in ln.replace(" ", "")
    )
    assert ".verdict" not in serif_line
    assert ".call," not in serif_line.replace(" ", "") and not serif_line.replace(" ", "").startswith(".call{")
    assert "var(--font-ui)" in _rule_body(css, ".call-marks .verdict")
    assert "var(--font-num)" in css
    compact = css.replace(" ", "")
    for tok in ("--up:", "--down:", "--good:", "--gap:"):
        assert tok in compact or tok.replace(":", ": ") in css
    assert "border-radius:999px" not in _rule_body(css, ".call-metrics")
    for bad in ("border-radius:14px", "border-radius:12px", "border-radius:10px", "border-radius:8px"):
        assert bad not in compact
    assert "--radius:2px" in compact or "--radius: 2px" in css
    head = full[full.index('class="head"'):full.index('class="setup"')]
    assert 'class="t"' in head


def test_no_remote_assets_shared_tokens_board_untouched():
    """R7–R8: shared tokens, no remote assets; escape still applied on Related/marks."""
    page = render([_result()], "2026-10-06")
    css = html_report._CSS
    for name in _SHARED:
        assert name in css, f"missing token {name}"
    blob = css + page
    assert "fonts.googleapis" not in blob
    assert "cdn.jsdelivr" not in blob.lower()
    assert "unpkg.com" not in blob
    assert "@import" not in css
    r = _result()
    r.state["call"] = {**CALL, "headline": "Raise <b>now</b>"}
    from trade_researcher.desk.schemas import derive
    r.derived = derive(r.state["call"], r.dossier.coverage, 7.3)
    marked = render([r], "2026-10-06")
    assert "Raise &lt;b&gt;now&lt;/b&gt;" in marked
    assert "<b>now</b>" not in marked


def test_ticker_page_chapter_nav_scroll_highlight():
    """Dashboard embed path: per-ticker page shares chapterSpy / is-active marking."""
    from trade_researcher.desk.html_report import render_ticker

    page = render_ticker(_result(), "2026-10-06", 1)
    assert "IntersectionObserver" in page
    assert "function chapterSpy" in page
    assert "markChapter" in page
    assert page.count('class="related"') == 1
