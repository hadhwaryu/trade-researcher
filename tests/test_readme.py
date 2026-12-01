"""Structure checks for the product README (docs/features/readme.md)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
README = REPO_ROOT / "README.md"
SCREENSHOT = REPO_ROOT / "docs" / "images" / "desk-board.png"


@pytest.fixture(scope="module")
def readme_text() -> str:
    return README.read_text(encoding="utf-8")


def _mermaid_bodies(readme_text: str) -> list[str]:
    return re.findall(
        r"```mermaid\s*\n(.*?)```",
        readme_text,
        flags=re.DOTALL | re.IGNORECASE,
    )


@pytest.mark.unit
def test_required_sections(readme_text: str) -> None:
    """R6: required headings for portfolio front door."""
    for heading in (
        "## Who it's for",
        "## Why this design",
        "## How a run works",
        "## Quick start",
        "## What you get",
        "## Sources and keys",
        "## Security and privacy",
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
    fences = _mermaid_bodies(readme_text)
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
    """R5/R13: curated links into architecture, operations, security, and features."""
    assert "docs/architecture.md" in readme_text
    assert "docs/operations.md" in readme_text
    assert "docs/security.md" in readme_text
    assert "docs/features/" in readme_text


@pytest.mark.unit
def test_license_and_notice(readme_text: str) -> None:
    """R7: Apache 2.0 and TradingAgents / NOTICE pointer."""
    assert "Apache 2.0" in readme_text
    assert "NOTICE" in readme_text
    assert "TradingAgents" in readme_text


@pytest.mark.unit
def test_audience_and_not_for(readme_text: str) -> None:
    """R8: who it is for and who it is not for."""
    assert "## Who it's for" in readme_text
    lower = readme_text.lower()
    assert "for" in lower
    assert "not for" in lower or "not a" in lower
    assert "broker" in lower or "financial advice" in lower or "saas" in lower


@pytest.mark.unit
def test_why_design_and_decision_mermaid(readme_text: str) -> None:
    """R9: why-this-design section and a Mermaid that separates agents from code math."""
    assert "## Why this design" in readme_text
    fences = _mermaid_bodies(readme_text)
    assert fences, "expected a Mermaid diagram"
    body = "\n".join(fences).lower()
    assert "agents" in body or "model" in body
    assert "code" in body
    assert "judge" in body or "scenario" in body or "analyst" in body
    assert "chance" in body or "bias" in body or "decision" in body


@pytest.mark.unit
def test_call_before_quick_start(readme_text: str) -> None:
    """R15: Call artifact (screenshot) appears before Quick start — call-first hierarchy."""
    shot = readme_text.lower().find("docs/images/desk-board.png")
    quick = readme_text.find("## Quick start")
    assert shot != -1 and quick != -1
    assert shot < quick, "desk screenshot should appear before Quick start"


@pytest.mark.unit
def test_what_you_get(readme_text: str) -> None:
    """R10: artifacts named and localhost dashboard URL with /dashboard."""
    assert "## What you get" in readme_text
    lower = readme_text.lower()
    assert "report.html" in lower
    assert "desk.json" in lower
    assert "http://127.0.0.1:8787/dashboard" in readme_text
    assert "0.0.0.0" not in readme_text


@pytest.mark.unit
def test_sources_and_keys(readme_text: str) -> None:
    """R11: compact sources/keys table — required vs optional, names only."""
    assert "## Sources and keys" in readme_text
    assert "DEEPSEEK_API_KEY" in readme_text
    assert "MASSIVE_API_KEY" in readme_text or "POLYGON_API_KEY" in readme_text
    lower = readme_text.lower()
    assert "required" in lower
    assert "optional" in lower
    # No secret-shaped values (names only).
    assert not re.search(r"\bsk-[A-Za-z0-9]{10,}\b", readme_text)
    assert "DEEPSEEK_API_KEY=" not in readme_text or readme_text.count(
        "DEEPSEEK_API_KEY="
    ) == 0


@pytest.mark.unit
def test_security_stance(readme_text: str) -> None:
    """R12: short security/privacy stance linking docs/security.md."""
    assert "## Security and privacy" in readme_text
    assert "docs/security.md" in readme_text
    lower = readme_text.lower()
    assert "127.0.0.1" in readme_text or "localhost" in lower
    assert "secret" in lower or "api key" in lower or ".env" in lower


@pytest.mark.unit
def test_badges(readme_text: str) -> None:
    """Portfolio badges: Python, license, CI — at most three image badges."""
    badge_imgs = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", readme_text)
    # Count shield-style / badge URLs near the top; allow exactly the portfolio set.
    badge_urls = [
        url
        for _alt, url in badge_imgs
        if "badge" in url.lower()
        or "shields.io" in url.lower()
        or "workflows" in url.lower()
    ]
    assert 1 <= len(badge_urls) <= 3, f"expected 1–3 badges, got {len(badge_urls)}"
    joined = " ".join(badge_urls).lower()
    assert "python" in joined or "3.11" in joined or "python" in readme_text.lower()
    assert "license" in joined or "apache" in joined
    assert "ci" in joined or "workflow" in joined or "actions" in joined


@pytest.mark.unit
def test_screenshot_asset(readme_text: str) -> None:
    """R14: sanitized screenshot under docs/images/ referenced from README."""
    assert "docs/images/desk-board.png" in readme_text
    assert SCREENSHOT.is_file(), f"missing screenshot asset: {SCREENSHOT}"
    assert SCREENSHOT.stat().st_size > 100, "screenshot asset looks empty"
    # Alt / caption must mark the asset synthetic (not a live operator run).
    lower = readme_text.lower()
    assert "synthetic" in lower or "demo" in lower
