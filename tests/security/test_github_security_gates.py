"""Contract gates for GitHub CI security, Dependabot, and remote-desk secret handling.

Spec: docs/features/github-security-check.md (R1, R2, R6).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI_YML = ROOT / ".github" / "workflows" / "ci.yml"
DEPENDABOT = ROOT / ".github" / "dependabot.yml"
REMOTE_DESK = ROOT / ".github" / "workflows" / "remote-desk.yml"

# Vendor / LLM keys that remote-desk must inject only via secrets.* (R6).
REMOTE_SECRET_ENVS = (
    "MASSIVE_API_KEY",
    "POLYGON_API_KEY",
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "REDDIT_CLIENT_SECRET",
    "X_BEARER_TOKEN",
    "YOUTUBE_API_KEY",
)


def test_ci_security_job_runs_gitleaks_bandit_pip_audit():
    """R1: CI security job must keep failing on gitleaks, bandit medium+, and pip-audit."""
    assert CI_YML.is_file(), "CI workflow missing"
    raw = CI_YML.read_text(encoding="utf-8")
    assert re.search(r"(?m)^on:", raw)
    assert "pull_request" in raw
    assert re.search(r"(?m)^\s+branches:\s*\[main\]", raw) or "branches: [main]" in raw
    assert re.search(r"(?m)^  security:", raw), "ci.yml must define a security job"
    # Isolate the security job body (until the next top-level job or EOF).
    sec = re.search(r"(?ms)^  security:.*?(?=^  [a-z].*:|\Z)", raw)
    assert sec, "security job body missing"
    body = sec.group(0)
    assert "continue-on-error" not in body
    assert "|| true" not in body
    assert "gitleaks" in body.lower(), "CI must run gitleaks"
    assert "gitleaks-action" in body or "GITLEAKS_ENABLE_COMMENTS" in body
    assert "bandit" in body.lower(), "CI must run bandit"
    assert re.search(r"bandit\s+-r\b", body)
    assert re.search(r"bandit[^\n]*-ll\b", body), "bandit must use -ll (medium+)"
    assert "pip-audit" in body.lower(), "CI must run pip-audit"


def test_dependabot_covers_pip_and_actions_weekly():
    """R2: Dependabot must keep weekly pip + github-actions update PRs."""
    assert DEPENDABOT.is_file(), "dependabot.yml missing"
    raw = DEPENDABOT.read_text(encoding="utf-8")
    assert "package-ecosystem: pip" in raw
    assert "package-ecosystem: github-actions" in raw
    assert raw.count("interval: weekly") >= 2


def test_remote_desk_maps_secrets_without_echo():
    """R6: remote-desk passes keys only via secrets.*; never echoes/prints their values."""
    assert REMOTE_DESK.is_file(), "remote-desk workflow missing"
    raw = REMOTE_DESK.read_text(encoding="utf-8")
    for name in REMOTE_SECRET_ENVS:
        assert f"{name}: ${{{{ secrets.{name} }}}}" in raw, (
            f"{name} must be mapped from secrets.{name}"
        )
    for name in REMOTE_SECRET_ENVS:
        escaped = re.escape(name)
        for pat in (
            re.compile(rf"echo\s+[\"']?\${escaped}\b"),
            re.compile(rf"echo\s+[\"']?\$\{{{escaped}\}}"),
            re.compile(rf"printf\s+.*\$\{{{escaped}\}}"),
            re.compile(rf"print\s*\(.*\$\{{{escaped}\}}"),
            re.compile(rf"print\s*\(.*\${escaped}\b"),
            # Actions expression form: echo "${{ secrets.NAME }}"
            re.compile(rf"(?:echo|printf)\s+[^\n]*\$\{{\{{\s*secrets\.{escaped}\s*\}}\}}"),
        ):
            assert not pat.search(raw), f"remote-desk must not echo/print {name}"
    # High-confidence token shapes must not be committed in the workflow file.
    assert not re.search(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}\b", raw)
    assert not re.search(r"\bAKIA[0-9A-Z]{16}\b", raw)


def test_remote_state_uses_a_separate_private_repository():
    """Public source must never be the destination for live board data."""
    raw = REMOTE_DESK.read_text(encoding="utf-8")
    assert "permissions:\n  contents: read" in raw
    assert "Validate private state destination before contacting data providers" in raw
    assert raw.index("Validate private state destination") < raw.index("Run weekday slot")
    assert 'gh api "repos/$STATE_REPOSITORY" --jq .private' in raw
    assert '"${STATE_REPOSITORY,,}" == "${GITHUB_REPOSITORY,,}"' in raw
    assert "repository: ${{ vars.STATE_REPOSITORY }}" in raw
    assert "token: ${{ secrets.STATE_REPOSITORY_TOKEN }}" in raw
    assert "ref: state" in raw
    assert "git -C .private-state push origin HEAD:refs/heads/state" in raw
    assert "git push origin HEAD:state" not in raw
    assert "git checkout --orphan state" not in raw
