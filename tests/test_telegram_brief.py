"""Telegram desk brief: format, config status, and send (mocked HTTP)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from trade_researcher.desk import telegram as tg


def _desk(*rows: dict) -> dict:
    return {"as_of": "2026-11-24", "tickers": list(rows), "overview": {}}


def test_format_brief_from_board_rows():
    desk = _desk(
        {
            "ticker": "NVDA",
            "decision": "Up / Setup",
            "usable": "62% usable",
            "why": "Earnings gap hold",
            "price": "480.10",
            "today": "+2.1%",
        },
        {
            "ticker": "AAPL",
            "decision": "Wait",
            "usable": "48% usable",
            "why": "",
            "price": "—",
            "today": "—",
        },
    )
    text = tg.format_brief(desk)
    assert "NVDA" in text and "Up / Setup" in text and "62% usable" in text
    assert "Earnings gap hold" in text
    assert "AAPL" in text and "Wait" in text
    assert "PLTR" not in text


def test_format_brief_empty_board_invents_nothing():
    assert "NVDA" not in tg.format_brief(_desk())
    assert tg.format_brief({}) in ("", "No board rows.")
    assert "NVDA" not in tg.format_brief({"tickers": "bad"})


def test_format_brief_strips_markup_from_why():
    desk = _desk(
        {
            "ticker": "NVDA",
            "decision": "Setup",
            "usable": "50%",
            "why": "Gap <b>hold</b> <script>x</script>",
        }
    )
    text = tg.format_brief(desk)
    assert "<b>" not in text and "<script>" not in text
    assert "hold" in text


def test_config_status_never_exposes_secrets(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:AA-secret-token-value")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100999888777")
    status = tg.config_status()
    assert status["token_set"] is True
    assert status["chat_id_set"] is True
    blob = str(status)
    assert "AA-secret" not in blob
    assert "-100999888777" not in blob
    assert "123456" not in blob


def test_config_status_false_when_unset(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    status = tg.config_status()
    assert status == {"token_set": False, "chat_id_set": False}


def test_send_refuses_without_secrets(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    with patch("trade_researcher.desk.telegram.requests.post") as post:
        result = tg.send_brief("hello")
        post.assert_not_called()
    assert result["ok"] is False
    assert "not set" in result["detail"].lower()


def test_send_posts_with_timeout(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "999:TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"ok": True, "result": {"message_id": 1}}
    resp.raise_for_status = MagicMock()
    with patch("trade_researcher.desk.telegram.requests.post", return_value=resp) as post:
        result = tg.send_brief("NVDA brief")
    assert result["ok"] is True
    args, kwargs = post.call_args
    assert args[0].startswith("https://api.telegram.org/bot")
    assert "999:TOKEN" not in str(result)
    assert kwargs["timeout"] == pytest.approx(tg.SEND_TIMEOUT)
    assert kwargs["data"]["chat_id"] == "42"
    assert kwargs["data"]["text"] == "NVDA brief"


def test_send_scrubs_token_from_errors(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "999:LEAKME")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    with patch(
        "trade_researcher.desk.telegram.requests.post",
        side_effect=Exception("POST https://api.telegram.org/bot999:LEAKME/sendMessage failed"),
    ):
        result = tg.send_brief("x")
    assert result["ok"] is False
    assert "LEAKME" not in result["detail"]
    assert "***" in result["detail"]


def test_send_scrubs_url_encoded_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "999:LEAK/ME")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    with patch(
        "trade_researcher.desk.telegram.requests.post",
        side_effect=Exception("bot999%3ALEAK%2FME/sendMessage"),
    ):
        result = tg.send_brief("x")
    assert "LEAK" not in result["detail"]
    assert "***" in result["detail"]


def test_send_truncates_overlong_brief(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "1:TOK")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"ok": True, "result": {"message_id": 1}}
    resp.raise_for_status = MagicMock()
    huge = "x" * (tg.MAX_MESSAGE_LEN + 500)
    with patch("trade_researcher.desk.telegram.requests.post", return_value=resp) as post:
        assert tg.send_brief(huge)["ok"] is True
    sent = post.call_args.kwargs["data"]["text"]
    assert len(sent) <= tg.MAX_MESSAGE_LEN
    assert sent.endswith("…(truncated)")


def test_notice_code_maps_safe_reasons():
    assert tg.notice_code({"ok": True, "detail": "sent"}) == "ok"
    assert tg.notice_code({"ok": False, "detail": "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not set"}) == "unset"
    assert tg.notice_code({"ok": False, "detail": "Unknown or invalid run"}) == "bad_run"
    assert tg.notice_code({"ok": False, "detail": "No desk.json for this run"}) == "no_desk"
    assert tg.notice_text("no_desk") and "desk.json" in tg.notice_text("no_desk")
