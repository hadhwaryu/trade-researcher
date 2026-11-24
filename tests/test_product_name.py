"""Trade Researcher: the command name, the dashboard URL, and the data folder."""

from __future__ import annotations

import os
from pathlib import Path

import trade_researcher.default_config as default_config
from trade_researcher.cli import app
from trade_researcher.desk import dashboard


def test_cli_is_named_trade_researcher():
    assert app.info.name == "trade-researcher"


def test_installable_command_is_trade_researcher():
    text = Path("pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "trade-researcher"' in text
    assert 'trade-researcher = "trade_researcher.cli:app"' in text


def test_package_import_is_trade_researcher():
    import trade_researcher

    assert trade_researcher.__version__


def test_installable_command_points_at_trade_researcher():
    text = Path("pyproject.toml").read_text(encoding="utf-8")
    assert 'catalyst = "trade_researcher.cli:app"' in text
    assert 'datalish = "trade_researcher.desk.dashboard:main"' in text
    assert "catalyst_desk" not in text


def test_dashboard_home_is_slash_dashboard():
    assert dashboard.DASHBOARD_PATH == "/dashboard"
    assert dashboard.home_url() == "http://127.0.0.1:8787/dashboard"
    assert "/trade-researcher" in dashboard._SHELL_PATHS


def test_fresh_home_is_trade_researcher(monkeypatch, tmp_path):
    monkeypatch.setattr(default_config.os.path, "expanduser", lambda _path: str(tmp_path))
    monkeypatch.setattr(default_config.os.path, "isdir", lambda _path: False)
    assert default_config.data_home() == str(tmp_path / ".trade-researcher")


def test_existing_trade_researcher_folder_is_kept(monkeypatch, tmp_path):
    old = str(tmp_path / ".catalyst-desk")
    monkeypatch.setattr(default_config.os.path, "expanduser", lambda _path: str(tmp_path))
    monkeypatch.setattr(default_config.os.path, "isdir", lambda path: path == old)
    assert default_config.data_home() == old


def test_new_home_wins_when_both_folders_exist(monkeypatch, tmp_path):
    monkeypatch.setattr(default_config.os.path, "expanduser", lambda _path: str(tmp_path))
    monkeypatch.setattr(default_config.os.path, "isdir", lambda _path: True)
    assert default_config.data_home() == str(tmp_path / ".trade-researcher")


def test_config_paths_follow_the_data_home(monkeypatch, tmp_path):
    monkeypatch.setattr(default_config.os.path, "expanduser", lambda _path: str(tmp_path))
    monkeypatch.setattr(default_config.os.path, "isdir", lambda _path: False)
    for key in (*default_config._ENV_OVERRIDES, "CATALYST_RESULTS_DIR", "CATALYST_CACHE_DIR",
                "CATALYST_BRANDS_FILE", "CATALYST_WATCHLIST_FILE"):
        monkeypatch.delenv(key, raising=False)
    config = default_config.build_default_config()
    home = str(tmp_path / ".trade-researcher")
    assert config["results_dir"] == os.path.join(home, "reports")
    assert config["data_cache_dir"] == os.path.join(home, "cache")
    assert config["brands_file"] == os.path.join(home, "brands.json")
    assert config["watchlist_file"] == os.path.join(home, "watchlist.txt")
