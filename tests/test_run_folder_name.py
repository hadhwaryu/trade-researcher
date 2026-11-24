"""Report folders are named so a file listing reads as a date, then the stock."""

from datetime import datetime
from zoneinfo import ZoneInfo

from trade_researcher.desk import remote_publish, report
from trade_researcher.desk.desk_home import find_prior_desk
from trade_researcher.desk.runner import CatalystResult

_MT = ZoneInfo("America/Denver")
_WHEN = datetime(2026, 11, 21, 19, 23, 36, tzinfo=_MT)


def test_folder_name_is_the_month_the_date_then_the_stock():
    assert report.run_folder_name("2026-11-21", _WHEN, ["NVDA"]) == "November 21, 2026 NVDA 7.23.36 PM"


def test_folder_name_lists_strongest_first_and_caps_the_rest():
    tickers = ["NVDA", "META", "AMZN", "GOOGL", "TSLA", "AAPL", "MSFT", "AMD"]
    assert report.run_folder_name("2026-11-21", _WHEN, tickers) == (
        "November 21, 2026 NVDA META AMZN GOOGL TSLA AAPL and 2 more 7.23.36 PM"
    )


def test_folder_name_drops_a_ticker_that_is_not_safe_in_a_path():
    assert report.run_folder_name("2026-11-21", _WHEN, ["NVDA", "../etc", "META"]) == (
        "November 21, 2026 NVDA META 7.23.36 PM"
    )


def test_midnight_and_noon_stay_twelve_hour():
    midnight = datetime(2026, 11, 21, 0, 5, 0, tzinfo=_MT)
    noon = datetime(2026, 11, 21, 12, 0, 0, tzinfo=_MT)
    assert report.run_folder_name("2026-11-21", midnight, ["NVDA"]) == "November 21, 2026 NVDA 12.05.00 AM"
    assert report.run_folder_name("2026-11-21", noon, ["NVDA"]) == "November 21, 2026 NVDA 12.00.00 PM"


def test_parse_run_stamp_reads_human_and_legacy_names():
    assert report.parse_run_stamp("November 21, 2026 NVDA 7.23 PM") == ("2026-11-21", "192300")
    assert report.parse_run_stamp("November 21, 2026 NVDA 7.23.36 PM") == ("2026-11-21", "192336")
    assert report.parse_run_stamp("November 21, 2026 NVDA 7.23 PM 2") == ("2026-11-21", "192300")
    assert report.parse_run_stamp("2026-11-21_192336") == ("2026-11-21", "192336")
    assert report.parse_run_stamp("November 21, 2026 NVDA 12.05 AM") == ("2026-11-21", "000500")
    assert report.parse_run_stamp("November 21, 2026 NVDA 12.00 PM") == ("2026-11-21", "120000")
    assert report.parse_run_stamp("November 21, 2026 BRK.B ^GSPC BRK+B GC=F 7.23 PM") == (
        "2026-11-21", "192300"
    )


def test_parse_run_stamp_rejects_traversal_and_impossible_dates():
    for bad in (
        "November 21, 2026 ../etc 7.23 PM",
        "November 21, 2026 .. 7.23 PM",
        "November 21, 2026 NVDA .. META 7.23 PM",
        "November 31, 2026 NVDA 7.23 PM",
        "November 21, 2026 NVDA 13.23 PM",
        "not-a-date",
        "2026-11-21_192336/../../secret",
        "November 21, 2026 NVDA 7.23 PM/report.html",
    ):
        assert report.parse_run_stamp(bad) is None, bad


def test_write_reports_creates_the_readable_folder(tmp_path, monkeypatch):
    class _Html:
        def html(self):
            return ""

        def decision_record(self):
            return "No calls saved yet."

    monkeypatch.setattr("trade_researcher.desk.track.lookback", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.track.review", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.html_report.render", lambda *a, **k: "<html></html>")

    folder = report.write_reports(
        [CatalystResult("NVDA"), CatalystResult("META")],
        "2026-11-21",
        str(tmp_path),
        saved_at=_WHEN,
    )
    assert folder.name == "November 21, 2026 NVDA META 7.23.36 PM"
    assert folder.parent == tmp_path
    assert not (tmp_path / "catalyst").exists()
    assert (folder / "summary.md").is_file()
    assert (folder / "NVDA.md").is_file()
    assert (folder / "META.md").is_file()
    assert (folder / "report.html").is_file()


def test_write_reports_adds_seconds_when_the_name_is_taken(tmp_path, monkeypatch):
    class _Html:
        def html(self):
            return ""

        def decision_record(self):
            return "No calls saved yet."

    monkeypatch.setattr("trade_researcher.desk.track.lookback", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.track.review", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.html_report.render", lambda *a, **k: "<html></html>")
    taken = tmp_path / "November 21, 2026 NVDA 7.23.36 PM"
    taken.mkdir(parents=True)

    folder = report.write_reports(
        [CatalystResult("NVDA")],
        "2026-11-21",
        str(tmp_path),
        saved_at=_WHEN,
    )
    assert folder.name == "November 21, 2026 NVDA 7.23.36 PM 2"
    assert folder != taken


def test_same_minute_runs_sort_by_seconds_not_the_ticker(tmp_path):
    root = tmp_path / "catalyst"
    older = root / "November 21, 2026 ZZZ 7.23.10 PM"
    newer = root / "November 21, 2026 AAA 7.23.40 PM"
    older.mkdir(parents=True)
    newer.mkdir()
    assert [p.name for p in report.iter_run_dirs(root)] == [newer.name, older.name]


def test_run_dirs_order_by_the_clock_not_the_month_name(tmp_path):
    root = tmp_path / "catalyst"
    early = root / "December 1, 2026 NVDA 9.00 AM"
    later = root / "2026-12-15_120000"
    early.mkdir(parents=True)
    later.mkdir(parents=True)
    (early / "desk.json").write_text('{"as_of":"2026-12-01","tickers":[]}', encoding="utf-8")
    (later / "desk.json").write_text('{"as_of":"2026-12-15","tickers":[]}', encoding="utf-8")

    assert [p.name for p in report.iter_run_dirs(root)] == [
        "2026-12-15_120000",
        "December 1, 2026 NVDA 9.00 AM",
    ]
    assert find_prior_desk(tmp_path, later)["as_of"] == "2026-12-01"
    run_id, desk = remote_publish._newest_desk_json(tmp_path)
    assert run_id == "2026-12-15_120000"
    assert desk == later / "desk.json"


def test_write_reports_sits_directly_under_the_reports_dir(tmp_path, monkeypatch):
    class _Html:
        def html(self):
            return ""

        def decision_record(self):
            return "No calls saved yet."

    monkeypatch.setattr("trade_researcher.desk.track.lookback", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.track.review", lambda *a, **k: _Html())
    monkeypatch.setattr("trade_researcher.desk.html_report.render", lambda *a, **k: "<html></html>")

    folder = report.write_reports(
        [CatalystResult("NVDA")],
        "2026-11-21",
        str(tmp_path),
        saved_at=_WHEN,
    )
    assert folder == tmp_path / "November 21, 2026 NVDA 7.23.36 PM"
    assert not (tmp_path / "catalyst").exists()


def test_saved_runs_include_new_and_legacy_folders(tmp_path):
    new = tmp_path / "November 21, 2026 NVDA 8.00.00 PM"
    old = tmp_path / "catalyst" / "November 20, 2026 META 8.00.00 PM"
    new.mkdir()
    old.mkdir(parents=True)
    (new / "desk.json").write_text('{"as_of":"2026-11-21","tickers":[]}', encoding="utf-8")
    (old / "desk.json").write_text('{"as_of":"2026-11-20","tickers":[]}', encoding="utf-8")

    assert find_prior_desk(tmp_path, old)["as_of"] == "2026-11-21"
    assert find_prior_desk(tmp_path, new)["as_of"] == "2026-11-20"
    run_id, desk = remote_publish._newest_desk_json(tmp_path)
    assert run_id == new.name
    assert desk == new / "desk.json"
    assert report.parse_run_stamp("catalyst") is None

    (tmp_path / "catalyst" / new.name).mkdir()
    matches = [path for path in report.iter_saved_runs(tmp_path) if path.name == new.name]
    assert matches == [new]


def test_market_event_is_still_called_a_catalyst():
    from trade_researcher.desk.outlook import Brief, Item

    headings = [
        heading for heading, _lines in Brief(
            ticker="NVDA", as_of="2026-11-21", level="REPORTED", catalyst_type="news",
            verification=[Item("Filing", 10, 40, "none")],
            odds="Up 60%",
        ).sections()
    ]
    evidence = next(heading for heading in headings if heading.startswith("EVIDENCE:"))
    assert "news story" in evidence
    assert any(heading.startswith("INTO THE CATALYST") for heading in headings)
