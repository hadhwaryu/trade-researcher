"""Stage pickle loads must stay under results_dir."""

from __future__ import annotations

import pytest


def test_load_local_stage_rejects_path_escape(tmp_path):
    from trade_researcher.temporal.activities import _load_local_stage

    outside = tmp_path / "outside.pkl"
    outside.write_bytes(b"not-a-pickle")
    results = tmp_path / "reports"
    results.mkdir()
    with pytest.raises(ValueError, match="escapes results_dir"):
        _load_local_stage(str(outside), str(results))


def test_stage_dir_rejects_bad_as_of(tmp_path):
    from trade_researcher.temporal.activities import _stage_dir

    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        _stage_dir(str(tmp_path), "NVDA", "../../../tmp/evil")
