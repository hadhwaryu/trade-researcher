"""Every model call has a time limit, so a provider that never answers cannot hold a run."""

import pytest

from trade_researcher.default_config import DEFAULT_CONFIG
from trade_researcher.llm_clients.factory import build_llm_kwargs, create_llm_client

pytestmark = pytest.mark.unit


def test_the_default_limit_is_forwarded():
    assert DEFAULT_CONFIG["llm_timeout"] == 180
    assert build_llm_kwargs({**DEFAULT_CONFIG, "llm_provider": "deepseek"})["timeout"] == 180.0


@pytest.mark.parametrize("value", [None, "", 0, "0"])
def test_no_limit_leaves_the_sdk_default(value):
    assert "timeout" not in build_llm_kwargs({"llm_provider": "deepseek", "llm_timeout": value})


def test_an_env_string_is_read_as_seconds():
    assert build_llm_kwargs({"llm_provider": "openai", "llm_timeout": "45"})["timeout"] == 45.0


def test_a_negative_limit_is_refused():
    with pytest.raises(ValueError, match="llm_timeout"):
        build_llm_kwargs({"llm_provider": "deepseek", "llm_timeout": -5})


def test_the_deepseek_client_gets_the_limit(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test")
    kwargs = build_llm_kwargs({"llm_provider": "deepseek", "llm_timeout": 120})
    llm = create_llm_client("deepseek", "deepseek-flash", **kwargs).get_llm()
    assert llm.request_timeout == 120.0
