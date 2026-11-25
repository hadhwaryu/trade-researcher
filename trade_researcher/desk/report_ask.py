"""Answer questions about a saved run from allowlisted local files only."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from trade_researcher.dataflows.symbols import safe_ticker_component
from trade_researcher.desk.report import parse_run_stamp

MAX_QUESTION_CHARS = 2000
MAX_CONTEXT_CHARS = 24_000
MAX_FILE_CHARS = 12_000

_SYSTEM = (
    "You answer questions about one Trade Researcher run for one ticker. "
    "Use only the dossier context below. "
    "Do not invent chance, bias, action, or gates — quote those only if present in the context. "
    "If the context does not contain the answer, say you cannot tell from this run. "
    "Be concise."
)


class AskError(Exception):
    """Client or provider failure for the ask endpoint."""

    def __init__(self, status: int, message: str, *, code: str = "ask_error"):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def escape_answer(text: str) -> str:
    return html.escape(text or "", quote=False)


def gather_context(folder: Path, ticker: str) -> str:
    """Build a plain-text dossier slice from allowlisted files under ``folder``."""
    safe = safe_ticker_component(ticker)
    parts: list[str] = [f"Ticker: {safe}"]

    run_path = folder / "run.json"
    if run_path.is_file():
        parts.append(_section("run.json", _ticker_run_slice(run_path, safe)))

    desk_path = folder / "desk.json"
    if desk_path.is_file():
        parts.append(_section("desk.json", _ticker_desk_slice(desk_path, safe)))

    ticker_md = folder / f"{safe}.md"
    if ticker_md.is_file():
        parts.append(_section(f"{safe}.md", _read_capped(ticker_md)))
    else:
        summary = folder / "summary.md"
        if summary.is_file():
            parts.append(_section("summary.md", _read_capped(summary)))

    body = "\n\n".join(p for p in parts if p.strip())
    if len(body) > MAX_CONTEXT_CHARS:
        body = body[:MAX_CONTEXT_CHARS] + "\n…[truncated]"
    return body


def ask(
    *,
    root: Path,
    run_id: str,
    ticker: str,
    question: str,
    llm: Any | None = None,
    config: dict | None = None,
) -> dict[str, str]:
    """Return ``{"answer": "..."}`` or raise ``AskError``."""
    q = (question or "").strip()
    if not q:
        raise AskError(400, "Question is empty.", code="empty_question")
    if len(q) > MAX_QUESTION_CHARS:
        raise AskError(400, "Question is too long.", code="question_too_long")
    if parse_run_stamp(run_id) is None:
        raise AskError(400, "Unknown run.", code="bad_run")
    try:
        safe = safe_ticker_component(ticker)
    except ValueError as exc:
        raise AskError(400, "Invalid ticker.", code="bad_ticker") from exc

    from trade_researcher.desk.dashboard import run_folder

    folder = run_folder(Path(root), run_id)
    if folder is None:
        raise AskError(404, "Run not found.", code="run_not_found")

    try:
        context = gather_context(folder, safe)
    except ValueError as exc:
        raise AskError(400, "Invalid ticker.", code="bad_ticker") from exc
    if not context.strip():
        raise AskError(404, "No report context for this ticker.", code="no_context")

    prompt = (
        f"{_SYSTEM}\n\n--- dossier ---\n{context}\n--- end dossier ---\n\n"
        f"Question: {q}\n"
    )
    try:
        client = llm if llm is not None else _default_llm(config)
        raw = client.invoke(prompt)
    except AskError:
        raise
    except Exception as exc:  # noqa: BLE001 — surface any provider failure as 502
        raise AskError(502, f"LLM provider error: {exc}", code="llm_error") from exc

    answer = _content(raw).strip()
    if not answer:
        raise AskError(502, "LLM returned an empty answer.", code="empty_answer")
    return {"answer": answer}


def _default_llm(config: dict | None):
    from trade_researcher.dataflows.config import get_config
    from trade_researcher.default_config import DEFAULT_CONFIG
    from trade_researcher.llm_clients import create_tier_client

    cfg = dict(config or get_config() or DEFAULT_CONFIG)
    return create_tier_client(cfg, "quick").get_llm()


def _content(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    content = getattr(raw, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        bits = []
        for part in content:
            if isinstance(part, str):
                bits.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                bits.append(str(part.get("text") or ""))
            else:
                bits.append(str(getattr(part, "text", part)))
        return "".join(bits)
    return str(raw)


def _read_capped(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > MAX_FILE_CHARS:
        return text[:MAX_FILE_CHARS] + "\n…[truncated]"
    return text


def _section(name: str, body: str) -> str:
    body = (body or "").strip()
    if not body:
        return ""
    return f"## {name}\n{body}"


def _ticker_run_slice(path: Path, ticker: str) -> str:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    rows = payload if isinstance(payload, list) else (payload.get("tickers") if isinstance(payload, dict) else None)
    if not isinstance(rows, list):
        return ""
    for row in rows:
        if isinstance(row, dict) and str(row.get("ticker") or "").upper() == ticker.upper():
            return json.dumps(row, indent=2, ensure_ascii=False)[:MAX_FILE_CHARS]
    return ""


def _ticker_desk_slice(path: Path, ticker: str) -> str:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    if not isinstance(payload, dict):
        return ""
    out: dict = {}
    for key in ("board", "tickers", "detail", "details"):
        block = payload.get(key)
        if isinstance(block, list):
            for row in block:
                if isinstance(row, dict) and str(row.get("ticker") or "").upper() == ticker.upper():
                    out[key] = row
                    break
        elif isinstance(block, dict):
            row = block.get(ticker) or block.get(ticker.upper())
            if isinstance(row, dict):
                out[key] = row
    if not out:
        return ""
    return json.dumps(out, indent=2, ensure_ascii=False)[:MAX_FILE_CHARS]
