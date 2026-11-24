"""Tests for the CATALYST_* env-var overlay onto the default config."""

from __future__ import annotations

import os

import pytest

import trade_researcher.default_config as default_config_module


def _config_with_env(monkeypatch, **overrides):
    """The defaults as the environment given here would set them."""
    names = [*default_config_module._ENV_OVERRIDES, "CATALYST_RESULTS_DIR", "CATALYST_CACHE_DIR"]
    names += ["TRADE_RESEARCHER_" + name.removeprefix("CATALYST_") for name in names]
    for key in names:
        monkeypatch.delenv(key, raising=False)
    for key, val in overrides.items():
        monkeypatch.setenv(key, val)
    return default_config_module.build_default_config()


def test_no_env_runs_on_deepseek_with_files_in_the_home_folder(monkeypatch):
    config = _config_with_env(monkeypatch)
    assert config["llm_provider"] == "deepseek"
    assert config["quick_think_llm"] == "deepseek-flash"
    assert config["deep_think_llm"] == "deepseek-v4-pro"
    assert config["backend_url"] is None
    assert config["llm_timeout"] == 180
    home = default_config_module.data_home()
    assert config["results_dir"] == os.path.join(home, "reports")
    assert config["data_cache_dir"] == os.path.join(home, "cache")


def test_string_overrides(monkeypatch):
    config = _config_with_env(
        monkeypatch,
        CATALYST_LLM_PROVIDER="openai",
        CATALYST_DEEP_THINK_LLM="gpt-6-sol",
        CATALYST_QUICK_THINK_LLM="gpt-6-luna",
        CATALYST_LLM_BACKEND_URL="https://example.invalid/v1",
        CATALYST_OUTPUT_LANGUAGE="Hindi",
    )
    assert (config["llm_provider"], config["deep_think_llm"], config["quick_think_llm"]) == \
        ("openai", "gpt-6-sol", "gpt-6-luna")
    assert config["backend_url"] == "https://example.invalid/v1"
    assert config["output_language"] == "Hindi"


def test_paths_come_from_their_variables(monkeypatch, tmp_path):
    config = _config_with_env(monkeypatch, CATALYST_RESULTS_DIR=str(tmp_path / "r"),
                              CATALYST_CACHE_DIR=str(tmp_path / "c"))
    assert config["results_dir"] == str(tmp_path / "r")
    assert config["data_cache_dir"] == str(tmp_path / "c")


def test_an_int_setting_is_coerced(monkeypatch):
    config = _config_with_env(monkeypatch, CATALYST_LLM_TIMEOUT="60")
    assert config["llm_timeout"] == 60 and isinstance(config["llm_timeout"], int)


def test_an_invalid_int_fails_loudly(monkeypatch):
    with pytest.raises(ValueError, match="CATALYST_LLM_TIMEOUT"):
        _config_with_env(monkeypatch, CATALYST_LLM_TIMEOUT="soon")


def test_an_empty_value_keeps_the_default(monkeypatch):
    config = _config_with_env(monkeypatch, CATALYST_LLM_PROVIDER="")
    assert config["llm_provider"] == "deepseek"


def test_trade_researcher_env_wins_over_catalyst_env(monkeypatch, tmp_path):
    for name in (
        "TRADE_RESEARCHER_RESULTS_DIR", "CATALYST_RESULTS_DIR",
        "TRADE_RESEARCHER_LLM_TIMEOUT", "CATALYST_LLM_TIMEOUT",
        "TRADE_RESEARCHER_NO_BROWSER", "CATALYST_NO_BROWSER",
        "TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET", "CATALYST_DASHBOARD_ACCESS_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TRADE_RESEARCHER_RESULTS_DIR", str(tmp_path / "new"))
    monkeypatch.setenv("CATALYST_RESULTS_DIR", str(tmp_path / "old"))
    monkeypatch.setenv("TRADE_RESEARCHER_LLM_TIMEOUT", "30")
    monkeypatch.setenv("CATALYST_LLM_TIMEOUT", "90")
    monkeypatch.setenv("CATALYST_NO_BROWSER", "0")
    monkeypatch.setenv("TRADE_RESEARCHER_NO_BROWSER", "1")
    monkeypatch.setenv("TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET", "new-secret-value")
    monkeypatch.setenv("CATALYST_DASHBOARD_ACCESS_SECRET", "old-secret-value")

    config = default_config_module.build_default_config()
    assert config["results_dir"] == str(tmp_path / "new")
    assert config["llm_timeout"] == 30
    assert default_config_module.setting("NO_BROWSER") == "1"

    from trade_researcher.desk.remote_publish import scrub_text

    scrubbed = scrub_text("saw new-secret-value and old-secret-value")
    assert "new-secret-value" not in scrubbed
    assert "old-secret-value" not in scrubbed


def test_catalyst_env_still_applies_when_the_new_name_is_unset(monkeypatch, tmp_path):
    for name in (
        "TRADE_RESEARCHER_RESULTS_DIR", "TRADE_RESEARCHER_LLM_TIMEOUT",
        "TRADE_RESEARCHER_CACHE_DIR", "CATALYST_CACHE_DIR",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TRADE_RESEARCHER_CACHE_DIR", "")
    monkeypatch.setenv("CATALYST_RESULTS_DIR", str(tmp_path / "old"))
    monkeypatch.setenv("CATALYST_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("CATALYST_LLM_TIMEOUT", "45")

    config = default_config_module.build_default_config()
    assert config["results_dir"] == str(tmp_path / "old")
    assert config["data_cache_dir"] == str(tmp_path / "cache")
    assert config["llm_timeout"] == 45
    assert default_config_module.setting("LLM_TIMEOUT") == "45"


@pytest.mark.parametrize("raw, expected", [("true", True), ("ON", True), ("0", False), ("no", False)])
def test_booleans_coerce(raw, expected):
    assert default_config_module._coerce(raw, False) is expected


@pytest.mark.parametrize("raw", ["treu", "maybe", "2"])
def test_a_misspelled_boolean_fails_loudly(raw):
    with pytest.raises(ValueError):
        default_config_module._coerce(raw, False)
