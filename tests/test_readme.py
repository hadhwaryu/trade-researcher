"""Structure checks for the product README (docs/features/readme.md)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
README = REPO_ROOT / "README.md"


@pytest.fixture(scope="module")
def readme_text() -> str:
    return README.read_text(encoding="utf-8")


@pytest.mark.unit
def test_required_sections(readme_text: str) -> None:
    """R6: required headings for what / how / run / docs / license."""
    for heading in (
        "## How a run works",
        "## Run",
        "## Docs",
        "## License",
    ):
        assert heading in readme_text, f"missing heading: {heading}"


@pytest.mark.unit
def test_pitch_and_code_decision_disclaimer(readme_text: str) -> None:
    """R1: local research desk, research signal not advice, chance/bias/action in code."""
    lower = readme_text.lower()
    assert "local research" in lower
    assert "research signal" in lower
    assert "not advice" in lower
    assert "chance" in lower and "bias" in lower and "action" in lower
    assert "in code" in lower
    assert "not chosen by the model" in lower


@pytest.mark.unit
def test_mermaid_run_flowchart(readme_text: str) -> None:
    """R2: at least one Mermaid flowchart covering the happy-path stages."""
    fences = re.findall(
        r"```mermaid\s*\n(.*?)```",
        readme_text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    assert fences, "missing mermaid fence"
    body = "\n".join(fences).lower()
    assert "flowchart" in body
    for token in (
        "collect",
        "langgraph",
        "debate",
        "judge",
        "decision",
        "dashboard",
    ):
        assert token in body, f"flowchart missing stage cue: {token}"


@pytest.mark.unit
def test_install_and_required_key(readme_text: str) -> None:
    """R3: venv install path, --check, Python 3.11+, DEEPSEEK_API_KEY, .env.example."""
    assert "python3 -m venv" in readme_text or "python -m venv" in readme_text
    assert 'pip install -e .' in readme_text or 'pip install -e ".[dev]"' in readme_text
    assert ".env.example" in readme_text
    assert "trade-researcher --check" in readme_text
    assert "3.11" in readme_text
    assert "DEEPSEEK_API_KEY" in readme_text


@pytest.mark.unit
def test_common_commands(readme_text: str) -> None:
    """R4: named tickers, bare scan, --watch, --dashboard, --review, pytest via dev extra."""
    assert re.search(r"(?m)^trade-researcher\s", readme_text) or re.search(
        r"(?m)^trade-researcher\s*$", readme_text
    ), "missing bare trade-researcher (scan) command line"
    assert "trade-researcher NVDA" in readme_text or re.search(
        r"trade-researcher\s+[A-Z]", readme_text
    )
    assert "--watch" in readme_text
    assert "--dashboard" in readme_text
    assert "--review" in readme_text
    assert "pytest" in readme_text
    assert '.[dev]' in readme_text or ".[dev]" in readme_text
    lower = readme_text.lower()
    assert "scan" in lower and "analyse" in lower


@pytest.mark.unit
def test_docs_links(readme_text: str) -> None:
    """R5: links into architecture, operations, and features — not full encyclopedias."""
    assert "docs/architecture.md" in readme_text
    assert "docs/operations.md" in readme_text
    assert "docs/features/" in readme_text


@pytest.mark.unit
def test_license_and_notice(readme_text: str) -> None:
    """R7: Apache 2.0 and TradingAgents / NOTICE pointer."""
    assert "Apache 2.0" in readme_text
    assert "NOTICE" in readme_text
    assert "TradingAgents" in readme_text
