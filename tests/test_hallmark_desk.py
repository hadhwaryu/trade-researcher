"""Hallmark desk audit: focus, overflow-x clip, tip token, no dotted call-metrics."""

from __future__ import annotations

import re

from tests.test_desk_visual import _result, _shell_css
from trade_researcher.desk import desk_home, html_report


def test_shell_and_report_have_focus_visible_and_overflow_x_clip():
    shell = _shell_css()
    report = html_report._CSS
    for css in (shell, report):
        assert ":focus-visible" in css
        assert "overflow-x: clip" in css or "overflow-x:clip" in css.replace(" ", "")
        assert "overflow-x: hidden" not in css
        assert "overflow-x:hidden" not in css.replace(" ", "")


def test_tip_shadow_uses_token():
    from trade_researcher.desk.desk_css import SHARED_ROOT

    assert "--shadow-tip" in SHARED_ROOT
    assert "rgba(0,0,0,.12)" not in html_report._CSS
    assert "var(--shadow-tip)" in html_report._CSS


def test_call_metrics_are_not_middle_dot_joined():
    html = html_report.card_html(_result(), 1)
    metrics = re.search(r'class="call-metrics(?:\s[^"]*)?"[^>]*>(.*?)</li>', html, re.S)
    assert metrics, "call-metrics missing"
    blob = metrics.group(1)
    assert " · " not in blob
    assert 'class="m"' in blob
    assert "usable" in blob.lower() and "raw" in blob.lower()
    assert "chance " not in blob.lower()
    assert "bias" in blob.lower()
    assert "action" in blob.lower()


def test_board_overview_avoids_middle_dot_meta():
    desk = desk_home.build([_result()])
    board = desk_home.render_board(desk)
    overview = board[board.index("desk-overview"):board.index("</div>", board.index("desk-overview")) + 6]
    assert " · " not in overview


def test_decision_label_uses_slash_not_middle_dot():
    from trade_researcher.desk.decision import label_setup

    assert label_setup("Up", "Setup") == "Up / Setup"
    assert " · " not in label_setup("Down", "Wait")
    desk = desk_home.build([_result()])
    decision = desk["tickers"][0]["decision"]
    assert " / " in decision
    assert " · " not in decision


def test_decision_box_meta_avoids_middle_dot_joins():
    html = html_report.decision_box(_result().outlook.decision, _result().outlook)
    for chunk in (
        re.search(r'class="call-metrics"[^>]*>(.*?)</li>', html, re.S),
        re.search(r'class="s">(raw .*?)</div>', html),
        re.search(r'class="s">([^<]*hype[^<]*)</div>', html, re.I),
    ):
        if not chunk:
            continue
        assert " · " not in chunk.group(1)


def test_report_legend_and_meta_description():
    page = html_report.render([_result()], "2026-11-24")
    assert "Bias / Action" in page
    assert "Bias · Action" not in page
    assert 'name="description"' in page
    assert "text-wrap:balance" in page.replace(" ", "") or "text-wrap: balance" in page
    assert "color:var(--ink)" in page.replace(" ", "") or "color: var(--ink)" in page


def test_cli_setup_style_covers_slash_labels():
    from trade_researcher.cli import _SETUP_STYLE
    from trade_researcher.desk.decision import label_setup

    for bias, action in (("Up", "Setup"), ("Down", "Wait"), ("Mixed", "Wait"),
                         ("Up", "Crowded"), ("Flat", "No edge")):
        assert label_setup(bias, action) in _SETUP_STYLE


def test_reference_scenarios_follow_the_call_on_both_ticker_surfaces():
    result = _result()
    desk = desk_home.build([result])
    row = desk["tickers"][0]
    for page, evidence in (
        (desk_home.render_detail(desk, result.ticker), 'class="workspace-why"'),
        (html_report.render_ticker(result, "2026-11-24", 1), 'data-sec="why"'),
    ):
        start = page.index('class="workspace-scenarios"')
        metrics = page.index('class="call-metrics call-highlight"')
        kill = re.search(r'class="[^"]*\bkill-line\b[^"]*"', page)
        assert kill and metrics < kill.start() < start
        assert start < page.index(evidence)
        for scenario in row["scenarios"]:
            pct = scenario["probability_pct"]
            assert f'width:{pct}%' in page[start:]
            assert f'class="scenario-percent">{pct}%</span>' in page[start:]
