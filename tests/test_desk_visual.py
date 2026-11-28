"""Desk visual: shared tokens, call-first hierarchy, type stacks, semantic color (desk-design 4+)."""

from __future__ import annotations

import re

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk import dashboard, desk_home, html_report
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

# Token names both shell and report must define (R1).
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
    }
    compute_signals(d)
    r = CatalystResult("PCVX", dossier=d, state={"call": CALL})
    r.derived = derive(CALL, d.coverage, 7.3)
    return r


def _shell_css() -> str:
    return dashboard._shell([], None, host="127.0.0.1", port=8787)


def test_shell_and_report_share_token_names():
    """R1: shell and report CSS define the same named tokens."""
    shell = _shell_css()
    report = html_report._CSS
    for name in _SHARED:
        assert name in shell, f"shell missing {name}"
        assert name in report, f"report missing {name}"


def test_workspace_leads_with_call_then_kill():
    """R2: workspace leads Call → Why → Watch/kill before mosaic."""
    desk = desk_home.build([_result()])
    html = desk_home.render_detail(desk, "PCVX")
    call_i = html.index("workspace-call")
    metrics = html.index("call-metrics")
    kill = html.index("kill-line")
    mosaic = html.index("workspace-mosaic")
    assert call_i < metrics < kill < mosaic
    assert "close above $72" in html[kill:mosaic]
    assert "Bias" in html[call_i:kill] or "bias" in html[call_i:kill].lower()
    assert "Action" in html[call_i:kill] or "action" in html[call_i:kill].lower()

    board = desk_home.render_board(desk)
    # Call sheet: no mosaic under ticker; no Bias/Action columns; Chance not Usable.
    assert "mosaic-under" not in board
    assert ">Bias</th>" not in board and ">Action</th>" not in board
    assert 'class="bias"' not in board and 'class="action"' not in board
    assert ">Chance</th>" in board and ">Usable</th>" not in board
    ticker_i = board.index('class="t"')
    setup_i = board.index('class="setup"')
    chance_i = board.index('class="chance"')
    gaps_i = board.index('class="gaps')
    kill_i = board.index("kill-line")
    assert ticker_i < setup_i < chance_i < gaps_i < kill_i
    assert "close above $72" in board
    assert ">Decision</th>" in board


def test_workspace_call_is_ticker_setup_metrics_kill():
    """Call hierarchy: ticker → setup → chance/bias/action → kill; no Verdict/Target dump."""
    desk = desk_home.build([_result()])
    html = desk_home.render_detail(desk, "PCVX")
    call = re.search(r'class="workspace-call[^"]*"[^>]*>(.*?)</section>', html, re.S)
    assert call, "workspace-call missing"
    block = call.group(1)
    ticker_i = block.index("ticker-call")
    setup_i = block.index("decision setup")
    metrics_i = block.index("call-metrics")
    kill_i = block.index("kill-line")
    assert ticker_i < setup_i < metrics_i < kill_i
    assert 'class="m"' in block
    assert "usable" in block.lower() and "raw" in block.lower()
    assert "bias" in block.lower()
    assert "action" in block.lower()
    assert "Verdict:" not in block
    assert "Target:" not in block
    assert "Bias:" not in block
    assert "Action:" not in block
    # Kill also stays under Watch; suggestions must not restate it.
    assert "workspace-watch" in html and "kill-line" in html[html.index("workspace-watch"):]
    sugg = html[html.index("workspace-suggestions"):] if "workspace-suggestions" in html else ""
    assert 'data-kind="kill"' not in sugg


def test_serif_and_mono_type_stacks():
    """R3: local serif for the call, mono/tabular for numbers; no font CDN."""
    shell = _shell_css()
    report = html_report._CSS
    for css in (shell, report):
        assert "Iowan Old Style" in css or "Palatino" in css
        assert "SF Mono" in css or "ui-monospace" in css or "Menlo" in css
        assert "--font-call" in css and "--font-num" in css
        assert "fonts.googleapis" not in css
        assert "cdn." not in css.lower() or "cdn" not in css  # no remote font host


def test_semantic_color_not_brand_red_tickers():
    """R4: up/down/good/gap tokens; ticker cells use ink, not brand/accent red."""
    shell = _shell_css()
    report = html_report._CSS
    for css in (shell, report):
        assert "--up:" in css.replace(" ", "") or "--up:" in css
        assert "--down:" in css.replace(" ", "") or "--down:" in css
        assert "--good:" in css.replace(" ", "") or "--good:" in css
        assert "--gap:" in css.replace(" ", "") or "--gap:" in css
    # Report ticker markers must not paint with accent/brand red.
    assert "table.callboard .t{font-weight:700;color:var(--ink)" in report.replace(" ", "") or (
        "table.callboard .t" in report and "color:var(--ink)" in report
        and "table.callboard .t{font-weight:700;color:var(--accent)" not in report.replace(" ", "")
    )
    assert ".head .t{font-size:26px;font-weight:700;color:var(--ink)" in report.replace(" ", "") or (
        ".head .t" in report and "color:var(--accent)" not in _rule_for(report, ".head .t")
    )
    desk = desk_home.build([_result()])
    board = desk_home.render_board(desk)
    assert 'class="t"' in board
    # Board ticker class should not carry a brand-red inline style.
    assert 'class="t" style="color' not in board


def _rule_for(css: str, selector: str) -> str:
    """Best-effort extract of one CSS rule body for a selector substring."""
    i = css.find(selector)
    if i < 0:
        return ""
    brace = css.find("{", i)
    end = css.find("}", brace)
    return css[brace:end + 1] if brace >= 0 and end >= 0 else ""


def test_type_is_readable_and_labels_are_sentence_case():
    """Readable pass: sentence-case labels, 16px report body, wrapping board why."""
    shell = re.sub(r"\s+", "", _shell_css())
    report = re.sub(r"\s+", "", html_report._CSS)
    for css in (shell, report):
        assert "text-transform:uppercase" not in css
        assert "letter-spacing:.06em" not in css
        assert "letter-spacing:.04em" not in css
        assert "letter-spacing:.05em" not in css
    assert "font-size:16px" in report
    assert "line-height:1.55" in report
    assert "font-size:15px" in shell
    assert "white-space:normal" in shell
    # Landing why stays one line so the seven-column board fits (dashboard-layout).
    assert "text-overflow:ellipsis" in report
    desk = desk_home.build([_result()])
    board = desk_home.render_board(desk)
    assert 'class="num down"' in board
    assert 'class="setup"' in board


def test_scenario_bar_color_follows_direction():
    """A flat path is muted ink. Only up and down take those colors."""
    desk = desk_home.build([_result()])
    desk["tickers"][0]["scenarios"].append({
        "name": "Stall", "direction": "flat", "probability_pct": 20,
        "move_pct": 0, "trigger": "range",
    })
    html = desk_home.render_detail(desk, "PCVX")
    assert 'class="scenario-bar down"' in html
    assert 'class="scenario-bar up"' in html
    stall = html[html.index("Stall"):html.index("Stall") + 240]
    assert 'class="scenario-bar flat"' in stall
    assert "scenario-bar up" not in stall
    shell = re.sub(r"\s+", "", _shell_css())
    assert ".scenario-bar.flat{background:var(--ink3);}" in shell
    assert ".scenario-bar.up{background:var(--up);}" in shell
    assert ".scenario-bar.down{background:var(--down);}" in shell


def test_card_gates_stack_as_rows():
    """Tradability gates are rows, not a cramped inline run of spans."""
    css = re.sub(r"\s+", "", html_report._CSS)
    assert ".gates{display:flex;flex-direction:column" in css
    assert ".gate{display:flex" in css


def test_hairline_low_radius_no_pill_hero():
    """R5: shared --radius ≤2px; data blocks use it; no 999px pill as primary chrome."""
    shell = _shell_css()
    report = html_report._CSS
    for css in (shell, report):
        assert "--radius:" in css
        # Accept 0px or 2px (desk-design).
        assert "--radius: 2px" in css or "--radius:2px" in css or "--radius: 0" in css or "--radius:0" in css
    # Primary card / board blocks must not keep soft radii above --radius (2px).
    compact = report.replace(" ", "")
    shell_c = shell.replace(" ", "")
    for bad in ("border-radius:14px", "border-radius:12px", "border-radius:10px", "border-radius:8px"):
        assert bad not in compact
        assert bad not in shell_c
    # Pills may remain for tiny semantic marks, but hero metric chrome must not be pill-radius 999.
    # Decision setup on the card uses a flat block, not pill-hero tiles.
    assert ".pill{display:inline-block;border-radius:999px" not in report.replace(" ", "") or (
        "border-radius:var(--radius)" in report
    )


def test_call_metrics_are_highlighted():
    """desk-redesign R2: chance/bias/action sit in a highlighted call-metrics row."""
    desk = desk_home.build([_result()])
    html = desk_home.render_detail(desk, "PCVX")
    assert 'class="call-metrics call-highlight"' in html or 'class="call-highlight call-metrics"' in html
    assert "<h2>Call</h2>" not in html
    assert 'class="ticker-call"' in html
    assert "<b>Invalidated if</b>" in html
    assert "close above $72" in html
    shell = re.sub(r"\s+", "", _shell_css())
    report = re.sub(r"\s+", "", html_report._CSS)
    for css in (shell, report):
        assert ".call-highlight{" in css or ".call-metrics.call-highlight{" in css
        assert "border:" in css[css.index("call-highlight"):css.index("call-highlight") + 180]


def test_chart_labels_are_plain_sentence_case():
    """desk-redesign R3: chart caption names closing price, story day, and volume plainly."""
    from datetime import date

    hist = [(date(2026, 9, i).isoformat(), 10.0 + i, 1_000_000 + i * 1000) for i in range(1, 12)]
    chart = html_report.price_chart(hist, [])
    assert "Closing price" in chart
    assert "Story day" in chart or "story day" in chart
    assert "Volume" in chart
    assert "Line: closing price" not in chart
    assert "Welcome" not in chart
    assert "overview" not in chart.lower()


def test_price_chart_has_path_axes_volume_and_gap():
    """desk-redesign R4: path, axes, volume chart, story marks; gap when history is thin."""
    from datetime import date

    assert "chart-gap" in html_report.price_chart([], [])
    assert "No price history" in html_report.price_chart([(date(2026, 9, 1).isoformat(), 10.0, 1)], [])

    hist = [(date(2026, 9, i).isoformat(), 10.0 + i * 0.5, 1_000_000 + i * 10_000) for i in range(1, 20)]
    chart = html_report.price_chart(hist, [])
    assert 'class="price-chart"' in chart or "class='price-chart'" in chart
    assert 'class="volume-chart"' in chart or "class='volume-chart'" in chart
    assert 'class="chart"' in chart and "data-points=" in chart
    assert "<path " in chart and 'stroke="var(--up)"' in chart or 'stroke="var(--blue)"' in chart
    assert "$" in chart  # axis dollar labels
    assert re.search(r"<text[^>]*>\d{2}-\d{2}</text>", chart) or re.search(r"<text[^>]*>\d{2}/\d{2}</text>", chart) or "09-" in chart
    assert 'role="img"' in chart
    assert "aria-label=" in chart


def test_price_chart_tip_events_are_escaped():
    """desk-redesign R8: story text in chart tip data is HTML-escaped."""
    from datetime import date, datetime

    from trade_researcher.desk.outlook import Moment

    hist = [(date(2026, 9, i).isoformat(), 10.0 + i, 1_000_000) for i in range(1, 12)]
    moments = [
        Moment(
            at=datetime(2026, 9, 5, 12, 0),
            timed=False,
            kind="media",
            source="Wire",
            text='<b onclick="x">boom</b>',
        )
    ]
    chart = html_report.price_chart(hist, moments)
    assert "<b onclick" not in chart
    assert "&lt;b" in chart or "\\u003cb" in chart or "&lt;b onclick" in chart
    assert 'class="story-mark"' in chart
