"""One-way Telegram brief from a saved desk board (format, config status, send)."""

from __future__ import annotations

import os
import re
from typing import Any

import requests

SEND_TIMEOUT = 10.0
_TOKEN_ENV = "TELEGRAM_BOT_TOKEN"
_CHAT_ENV = "TELEGRAM_CHAT_ID"
_TAG = re.compile(r"<[^>]+>")


def _clean(value: Any) -> str:
    text = "" if value is None else str(value)
    text = _TAG.sub("", text)
    return " ".join(text.split()).strip()


def format_brief(desk: dict[str, Any] | None) -> str:
    """Compact monospace-friendly brief from ``desk.json`` board rows."""
    if not isinstance(desk, dict):
        return "No board rows."
    rows = desk.get("tickers")
    if not isinstance(rows, list) or not rows:
        return "No board rows."
    lines: list[str] = []
    as_of = _clean(desk.get("as_of") or "")
    if as_of:
        lines.append(f"Trade Researcher  ·  {as_of}")
        lines.append("")
    for row in rows:
        if not isinstance(row, dict):
            continue
        ticker = _clean(row.get("ticker") or "")
        if not ticker:
            continue
        decision = _clean(row.get("decision") or "—") or "—"
        usable = _clean(row.get("usable") or "—") or "—"
        why = _clean(row.get("why") or "") or "—"
        price = _clean(row.get("price") or "—") or "—"
        today = _clean(row.get("today") or "—") or "—"
        lines.append(f"{ticker}  ·  {decision}  ·  {usable}")
        lines.append(f"Price  {price}  ·  Today  {today}")
        lines.append(f"Why    {why}")
        lines.append("")
    text = "\n".join(lines).rstrip()
    return text if text else "No board rows."


def config_status() -> dict[str, bool]:
    """Whether Telegram secrets are set — values never returned."""
    token = os.getenv(_TOKEN_ENV) or ""
    chat = os.getenv(_CHAT_ENV) or ""
    return {
        "token_set": bool(token.strip()),
        "chat_id_set": bool(chat.strip()),
    }


def _scrub(detail: str, token: str) -> str:
    if token and token in detail:
        return detail.replace(token, "***")
    return detail


def send_brief(text: str) -> dict[str, Any]:
    """POST ``text`` to Telegram ``sendMessage``. Fail closed if secrets missing."""
    token = (os.getenv(_TOKEN_ENV) or "").strip()
    chat_id = (os.getenv(_CHAT_ENV) or "").strip()
    if not token or not chat_id:
        return {"ok": False, "detail": "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not set"}
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        resp = requests.post(
            url,
            data={"chat_id": chat_id, "text": text},
            timeout=SEND_TIMEOUT,
        )
        resp.raise_for_status()
        payload = resp.json()
        if not payload.get("ok"):
            desc = _scrub(str(payload.get("description") or "Telegram rejected send"), token)
            return {"ok": False, "detail": desc}
        return {"ok": True, "detail": "sent"}
    except Exception as exc:  # noqa: BLE001 - returned to operator, never raised with secrets
        return {"ok": False, "detail": _scrub(str(exc), token)}
