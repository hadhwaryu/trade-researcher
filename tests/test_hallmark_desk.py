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
    metrics = re.search(r'class="call-metrics"[^>]*>(.*?)</li>', html, re.S)
    assert metrics, "call-metrics missing"
    blob = metrics.group(1)
    assert " · " not in blob
    assert 'class="m"' in blob
    assert "chance" in blob.lower()
    assert "bias" in blob.lower()
    assert "action" in blob.lower()


def test_board_overview_avoids_middle_dot_meta():
    desk = desk_home.build([_result()])
    board = desk_home.render_board(desk)
    overview = board[board.index("desk-overview"):board.index("</div>", board.index("desk-overview")) + 6]
    assert " · " not in overview
