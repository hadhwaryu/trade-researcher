"""One HTML catalyst card per ticker in a saved run."""

from datetime import datetime
from zoneinfo import ZoneInfo

from tests.test_outlook import CALL, _result
from trade_researcher.desk.runner import CatalystResult
from trade_researcher.desk.schemas import derive

_WHEN = datetime(2026, 11, 21, 19, 23, 36, tzinfo=ZoneInfo("America/Denver"))


def _named(ticker: str, headline: str | None = None, name: str | None = None):
    r = _result()
    r.ticker = ticker
    r.dossier.ticker = ticker
    if name is not None:
        r.dossier.name = name
    if headline is not None:
        call = {**CALL, "headline": headline}
        r.state = {"call": call}
        r.derived = derive(call, r.dossier.coverage, 7.3)
    return r


def _write(tmp_path, results, monkeypatch):
    from trade_researcher.dataflows.sources import flow
    from trade_researcher.desk.report import write_reports

    monkeypatch.setattr(flow, "prices", lambda *_a, **_k: None)
    return write_reports(results, "2026-11-21", str(tmp_path), saved_at=_WHEN)


def _body(page: str) -> str:
    """HTML after the stylesheet, so CSS tokens are not mistaken for a decision."""
    return page.split("</style>", 1)[-1]


def test_each_ticker_gets_the_catalyst_card(tmp_path, monkeypatch):
    folder = _write(tmp_path, [
        _named("NVDA", headline="NVDA only headline"),
        _named("PLTR", headline="PLTR only headline"),
    ], monkeypatch)
    nvda = (folder / "NVDA.html").read_text(encoding="utf-8")
    pltr = (folder / "PLTR.html").read_text(encoding="utf-8")
    for marker in ('id="NVDA-decision"', 'id="NVDA-evidence"', 'id="NVDA-chatter"', 'id="NVDA-price"'):
        assert marker in nvda
    assert "NVDA only headline" in nvda
    assert "PLTR only headline" not in nvda
    assert 'id="board-view"' not in nvda
    assert 'class="show-detail"' in nvda or 'class="show-detail ' in nvda
    assert "show-full" in nvda
    assert 'href="report.html"' in nvda
    assert 'href="PLTR.html"' in nvda
    assert 'href="NVDA.html"' not in nvda
    assert 'href="NVDA.html"' in pltr
    assert 'href="PLTR.html"' not in pltr
    dec = _named("NVDA").outlook.decision
    body = _body(nvda)
    assert dec.display_setup in body
    assert dec.usable_text() in body
    assert "comparison score" not in body.lower()


def test_ticker_page_chart_hover_uses_the_batch_handler(tmp_path, monkeypatch):
    """The card says to hover a marked day. That handler has to be on the ticker page too."""
    result = _named("NVDA")
    result.dossier.history = [(f"2026-09-{i + 1:02d}", 60.0 + i, 1e6) for i in range(10)]
    folder = _write(tmp_path, [result], monkeypatch)
    page = (folder / "NVDA.html").read_text(encoding="utf-8")
    assert "hover for what" in page
    assert "querySelectorAll('.chart[data-points]')" in page
    assert "pointermove" in page
    assert "showBoard" not in page


def test_one_ticker_page_links_back_to_the_board(tmp_path, monkeypatch):
    folder = _write(tmp_path, [_named("PCVX")], monkeypatch)
    page = (folder / "PCVX.html").read_text(encoding="utf-8")
    assert 'href="report.html"' in page
    assert "data-prev" not in page
    assert "data-next" not in page
    assert (folder / "PCVX.md").is_file()
    assert (folder / "summary.md").is_file()
    assert (folder / "report.html").is_file()


def test_empty_run_writes_no_ticker_html(tmp_path, monkeypatch):
    folder = _write(tmp_path, [], monkeypatch)
    assert sorted(p.name for p in folder.glob("*.html")) == ["report.html"]
    assert (folder / "summary.md").is_file()
    assert list(folder.glob("*.md")) == [folder / "summary.md"]


def test_a_ticker_without_a_decision_does_not_invent_one(tmp_path, monkeypatch):
    folder = _write(tmp_path, [
        CatalystResult("ZZZ", error="ValueError: boom"),
        CatalystResult("NONE"),
    ], monkeypatch)
    failed = _body((folder / "ZZZ.html").read_text(encoding="utf-8"))
    blank = _body((folder / "NONE.html").read_text(encoding="utf-8"))
    assert "Run failed" in failed
    assert "ValueError: boom" in failed
    assert "No call" in blank
    for page in (failed, blank):
        assert 'class="verdict"' not in page
        assert "% usable" not in page
        assert "$" not in page


def test_ticker_page_escapes_headline_name_and_failure(tmp_path, monkeypatch):
    folder = _write(tmp_path, [
        _named("NVDA", headline="Raise <script>alert(1)</script>", name="Acme <b>Inc</b>"),
        CatalystResult("ZZZ", error="ValueError: <img src=x onerror=alert(1)>"),
    ], monkeypatch)
    card = (folder / "NVDA.html").read_text(encoding="utf-8")
    failed = (folder / "ZZZ.html").read_text(encoding="utf-8")
    assert "Raise &lt;script&gt;alert(1)&lt;/script&gt;" in card
    assert "<script>alert" not in card
    assert "Acme &lt;b&gt;Inc&lt;/b&gt;" in card
    assert "&lt;img src=x onerror=alert(1)&gt;" in failed
    assert "<img" not in failed


def test_unsafe_ticker_does_not_escape_the_run_folder(tmp_path, monkeypatch):
    import pytest

    with pytest.raises(ValueError):
        _write(tmp_path, [CatalystResult("../evil", error="nope")], monkeypatch)
    assert list(tmp_path.rglob("*evil*")) == []


def test_board_ticker_cell_links_to_the_html_file(tmp_path, monkeypatch):
    result = _named("BRK.B")
    folder = _write(tmp_path, [result], monkeypatch)
    page = (folder / "report.html").read_text(encoding="utf-8")
    head = page[page.index('class="callboard"'):page.index("</thead>")]
    landed = [">#</th>", ">Ticker</th>", ">Price</th>", ">Today</th>",
              ">Decision</th>", ">Usable</th>", ">Why</th>"]
    pos = -1
    for key in landed:
        nxt = head.index(key)
        assert nxt > pos, key
        pos = nxt
    assert head.count("</th>") == 7
    row = page[page.index('class="pick"'):page.index("</tr>", page.index('class="pick"'))]
    dec = result.outlook.decision
    assert 'href="BRK.B.html"' in row
    assert dec.display_setup in row
    assert dec.usable_text() in row
    assert (folder / "BRK.B.html").is_file()
