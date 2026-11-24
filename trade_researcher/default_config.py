import os

_NEW_HOME_NAME = ".trade-researcher"
_OLD_HOME_NAME = ".catalyst-desk"


def data_home() -> str:
    """Folder for reports, cache, and the watchlist.

    A new install uses ~/.trade-researcher. An existing ~/.catalyst-desk is kept
    when the new folder is not there yet, so saved reports stay where they are.
    """
    root = os.path.expanduser("~")
    new = os.path.join(root, _NEW_HOME_NAME)
    old = os.path.join(root, _OLD_HOME_NAME)
    if os.path.isdir(new) or not os.path.isdir(old):
        return new
    return old

# Environment variable -> config key. Values are coerced to the type of the
# default, so a .env file can hold plain strings.
_ENV_OVERRIDES = {
    "CATALYST_LLM_PROVIDER":            "llm_provider",
    "CATALYST_DEEP_THINK_LLM":          "deep_think_llm",
    "CATALYST_QUICK_THINK_LLM":         "quick_think_llm",
    "CATALYST_DEEP_THINK_PROVIDER":     "deep_think_provider",
    "CATALYST_QUICK_THINK_PROVIDER":    "quick_think_provider",
    "CATALYST_DEEP_THINK_BACKEND_URL":  "deep_think_backend_url",
    "CATALYST_QUICK_THINK_BACKEND_URL": "quick_think_backend_url",
    "CATALYST_LLM_BACKEND_URL":         "backend_url",
    "CATALYST_OUTPUT_LANGUAGE":         "output_language",
    "CATALYST_BENCHMARK_TICKER":        "benchmark_ticker",
    "CATALYST_TEMPERATURE":             "temperature",
    "CATALYST_LLM_MAX_RETRIES":         "llm_max_retries",
    "CATALYST_MAX_TOKENS":              "max_tokens",
    "CATALYST_LLM_TIMEOUT":             "llm_timeout",
    "CATALYST_GOOGLE_THINKING_LEVEL":   "google_thinking_level",
    "CATALYST_OPENAI_REASONING_EFFORT": "openai_reasoning_effort",
    "CATALYST_ANTHROPIC_EFFORT":        "anthropic_effort",
    "CATALYST_JUDGE_SAMPLES":           "judge_samples",
}

_BOOL_TRUE = ("true", "1", "yes", "on")
_BOOL_FALSE = ("false", "0", "no", "off")


def setting(suffix: str) -> str | None:
    """Non-empty ``TRADE_RESEARCHER_<suffix>``, else non-empty ``CATALYST_<suffix>``.

    An empty string counts as unset. The value is returned, never logged.
    """
    name = _setting_name(suffix)
    if name is None:
        return None
    return os.environ.get(name)


def _setting_name(suffix: str) -> str | None:
    for prefix in ("TRADE_RESEARCHER_", "CATALYST_"):
        name = prefix + suffix
        if os.environ.get(name):
            return name
    return None


def _coerce(value: str, reference):
    """Coerce an env-var string to the type of the default; a bad value fails loudly."""
    if isinstance(reference, bool):
        normalized = value.strip().lower()
        if normalized in _BOOL_TRUE:
            return True
        if normalized in _BOOL_FALSE:
            return False
        raise ValueError(f"expected a boolean ({'/'.join(_BOOL_TRUE + _BOOL_FALSE)}), got {value!r}")
    if isinstance(reference, int) and not isinstance(reference, bool):
        return int(value)
    if isinstance(reference, float):
        return float(value)
    return value


def _apply_env_overrides(config: dict) -> dict:
    for env_var, key in _ENV_OVERRIDES.items():
        suffix = env_var.removeprefix("CATALYST_")
        raw = setting(suffix)
        if raw is None:
            continue
        try:
            config[key] = _coerce(raw, config.get(key))
        except ValueError as exc:
            raise ValueError(f"Invalid value for {_setting_name(suffix)}: {exc}") from exc
    return config


def build_default_config() -> dict:
    """The built-in defaults with the CATALYST_* environment folded in."""
    home = data_home()
    return _apply_env_overrides({
        "results_dir": setting("RESULTS_DIR") or os.path.join(home, "reports"),
        "data_cache_dir": setting("CACHE_DIR") or os.path.join(home, "cache"),
        # {"TICKER": ["Wikipedia title", ...]}: the brand pages to read, in place of the Wikidata lookup.
        "brands_file": setting("BRANDS_FILE") or os.path.join(home, "brands.json"),
        # One ticker per line; always included in analyze/scan batches when the file exists.
        "watchlist_file": setting("WATCHLIST_FILE") or os.path.join(home, "watchlist.txt"),
        # Models: the quick tier serves the analysts and debaters, the deep tier the judge.
        "llm_provider": "deepseek",
        "quick_think_llm": "deepseek-flash",
        "deep_think_llm": "deepseek-v4-pro",
        # None: the tier uses llm_provider and backend_url (each provider's default endpoint).
        "backend_url": None,
        "quick_think_provider": None,
        "deep_think_provider": None,
        "quick_think_backend_url": None,
        "deep_think_backend_url": None,
        # Provider-specific thinking settings; None keeps each provider's default.
        "google_thinking_level": None,
        "openai_reasoning_effort": None,
        "anthropic_effort": None,
        "temperature": None,
        # Judge runs per ticker, averaged in code: the odds steady out, at one more deep-model call each.
        "judge_samples": 2,
        "llm_max_retries": None,
        "max_tokens": None,
        # Seconds before a model call is abandoned, so a stalled provider cannot hang a run.
        "llm_timeout": 180,
        "output_language": "English",
        # The market the reports measure a stock against; None means SPY.
        "benchmark_ticker": None,
        # Yahoo news fetching.
        "news_article_limit": 20,
        "global_news_article_limit": 10,
        "global_news_lookback_days": 7,
        "global_news_queries": [
            "Federal Reserve interest rates inflation",
            "S&P 500 earnings GDP economic outlook",
        ],
    })


DEFAULT_CONFIG = build_default_config()
