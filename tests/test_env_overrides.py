"""Tests for the CATALYST_* env-var overlay onto the default config."""

from __future__ import annotations

import os

import pytest

import catalyst_desk.default_config as default_config_module


def _config_with_env(monkeypatch, **overrides):
    """The defaults as the environment given here would set them."""
    for key in [*default_config_module._ENV_OVERRIDES, "CATALYST_RESULTS_DIR", "CATALYST_CACHE_DIR"]:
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
    home = os.path.join(os.path.expanduser("~"), ".catalyst-desk")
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


@pytest.mark.parametrize("raw, expected", [("true", True), ("ON", True), ("0", False), ("no", False)])
def test_booleans_coerce(raw, expected):
    assert default_config_module._coerce(raw, False) is expected


@pytest.mark.parametrize("raw", ["treu", "maybe", "2"])
def test_a_misspelled_boolean_fails_loudly(raw):
    with pytest.raises(ValueError):
        default_config_module._coerce(raw, False)
