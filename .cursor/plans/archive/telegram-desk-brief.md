# Plan: Telegram desk brief (day one)

## Goal

One-way Telegram brief from a saved run’s `desk.json` board, plus a dashboard Telegram tab (config status, preview, optional POST send). Spec: `docs/features/telegram-desk-brief.md`.

## Done when

- R1 → `tests/test_telegram_brief.py::test_format_brief_from_board_rows`
- R2 → `tests/test_telegram_brief.py::test_config_status_never_exposes_secrets`
- R3 → `tests/test_dashboard.py` Telegram tab status + preview / empty
- R4 → `tests/test_telegram_brief.py::test_send_refuses_without_secrets` + mocked success/timeout
- R5 → dashboard preview escape test
- R6 → `.env.example` lists both names; hygiene/test asserts names present

## Design

Option A: new `desk/telegram.py` (format + config + send) + dashboard tab wiring — small surface, easy to mock HTTP.
Option B: fold into `dashboard.py` / `health.py` — mixes HTTP server with outbound bot I/O.
Recommend A.

```mermaid
flowchart LR
  DeskJSON[desk.json tickers] --> Format[format_brief]
  Format --> Preview[Telegram tab preview]
  Format --> Send[send_brief]
  Env[TELEGRAM_BOT_TOKEN + CHAT_ID] --> Status[config_status]
  Env --> Send
  Send --> API[api.telegram.org sendMessage]
```

## Security

Covered by spec table. Implementation: scrub token from exceptions; timeout on every call; POST-only send; no new dependency (`requests` already used).

## Tasks

- [x] T1. Failing tests: `format_brief` from board rows; empty → no invented tickers. **Done when:** `pytest tests/test_telegram_brief.py -k format -q` fails for missing module/fn
- [x] T2. Implement `trade_researcher/desk/telegram.py` `format_brief`. **Done when:** format tests green
- [x] T3. Failing tests: `config_status` booleans only; `send_brief` refuses without secrets; mocked POST success; timeout passed. **Done when:** those tests fail red for missing impl
- [x] T4. Implement config + send (mockable session). **Done when:** T3 green
- [x] T5. Failing tests: dashboard `tab=telegram` shows status + escaped preview; send via POST not GET. **Done when:** tests red
- [x] T6. ⚠ Wire Telegram tab + POST send in `dashboard.py`. **Done when:** T5 green + `ruff check` on touched files
- [x] T7. `.env.example` names + feature doc key-files note. **Done when:** example contains both env names

## Docs to update

`docs/features/telegram-desk-brief.md` (ship fills How it works / Tests), `docs/security.md` (secret rows), `docs/operations.md` (optional setup one-liner), `.env.example`.

## Notes

Auto-send after scan and inbound commands are out of scope (later). Do not commit `temporal-desk-orchestration.md` on this branch.

## Status

Done 2026-11-24. Shipped.
