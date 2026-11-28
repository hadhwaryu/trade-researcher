# Feature: Telegram desk brief

- Status: built
- Risk: high
- Key files: `trade_researcher/desk/telegram.py`, `trade_researcher/desk/dashboard.py`, `tests/test_telegram_brief.py`, `tests/test_dashboard.py`

## Problem and goal

The operator wants a glanceable stock brief on Telegram (compact table-like text) and a desk tab that explains the message, shows config health, and can send on demand. Day one is one-way: format from a saved run’s board, preview on the desk, send with bot token + chat ID. Auto-push after scans and inbound bot commands wait for later.

## Requirements

- R1. When a run has a `desk.json` with board rows, the app shall format a compact plain-text Telegram brief (at least ticker, decision, usable chance, and one-line why per row, monospace-friendly) and shall not invent rows that are not on the board.
- R2. When `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` is read for status, the app shall report only whether each is set (true/false or equivalent) and shall never return, log, or render the secret values.
- R3. When the operator opens the dashboard Telegram tab, the app shall show config status (token set / chat ID set), a preview of the brief for the selected run when `desk.json` exists, and an empty or “no run” state when it does not — without showing secret values.
- R4. When the operator requests a send and both `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set, the app shall POST the brief to Telegram’s `sendMessage` API with a timeout and shall report success or a scrubbed failure; when either secret is missing, the app shall refuse to send and shall not call the network.
- R5. When the Telegram preview is rendered in HTML, board-derived text shall be escaped; Telegram HTML parse mode (if used) shall not embed raw vendor/model markup.
- R6. When an operator sets up the feature, `.env.example` shall list `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` by name only.

## Out of scope

Auto-send after CLI/Actions scans; inbound Telegram commands or webhooks; trade approval taps; multi-chat routing; new third-party Telegram SDKs (stdlib/`requests` only).

## Experience

Open `trade-researcher --dashboard` → Telegram tab. See token/chat ID set or not. Pick a run (same run list as Runs). Preview the brief text. Optional Send posts to your chat. Missing secrets: clear refuse, no network. Wrong chat ID / API error: failure message without leaking the token.

## Data and interfaces

- Env: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (local `.env` / process env only).
- Read-only input: selected run’s `desk.json` board rows.
- Outbound: HTTPS `https://api.telegram.org/bot<token>/sendMessage` (timeout required; text clamped to 4096 chars).
- Dashboard: new tab `telegram` next to Runs / Track / Full detail; send via POST (not GET).

## Security

| New / changed | Threat | Mitigation | Category |
|---|---|---|---|
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Secret leak in HTML, logs, errors | Status booleans only; scrub token (and URL-encoded form) from exceptions; never commit `.env` | 1 Secrets |
| Board text → Telegram / HTML preview | XSS / injection in desk; markup in chat | Escape for HTML preview; strip tags before send | 5 Injection |
| `sendMessage` HTTP | Hang / abuse if secrets stolen | Timeout; fail closed if unset; localhost POST only for send; no new dependency | 6 Network |
| Dashboard `tab=telegram` / send POST | CSRF-ish local mutate | Loopback desk; send only via POST with validated run id | 4 Auth (local) |

## Verification

- Unit: format brief from fixture board; no invented rows; empty board → empty/short message.
- Unit/security: status never includes raw token/chat id; missing secrets → no HTTP; timeout passed to client (mocked).
- Dashboard: Telegram tab renders status + escaped preview; send is POST-only.
- Manual: set fake-then-real env locally, open Telegram tab, preview a run, send one message to your chat.

## Open questions

None — day-one scope locked; auto-send and bot commands deferred.

---

## How it works

`desk/telegram.py` formats a monospace brief from `desk.json` board rows, reports config as booleans only, and POSTs to Telegram `sendMessage` with a timeout (message truncated to 4096). The dashboard Telegram tab previews the escaped brief, lists recent runs, and sends via POST `action=telegram_send`. Redirect uses safe `tg=` notice codes (`ok`, `unset`, `bad_run`, `missing`, `no_desk`, `api`) so failure reasons do not leak secrets.

## Tests

- R1 → `tests/test_telegram_brief.py::test_format_brief_from_board_rows`, `test_format_brief_empty_board_invents_nothing`
- R2 → `tests/test_telegram_brief.py::test_config_status_never_exposes_secrets`
- R3 → `tests/test_dashboard.py::test_telegram_tab_shows_status_and_escaped_preview`, `test_telegram_tab_empty_without_run`
- R4 → `tests/test_telegram_brief.py::test_send_refuses_without_secrets`, `test_send_posts_with_timeout`, `test_send_truncates_overlong_brief`; `tests/test_dashboard.py::test_telegram_send_action_posts_brief`
- R5 → `tests/test_telegram_brief.py::test_format_brief_strips_markup_from_why`; dashboard preview escape assertions
- R6 → `.env.example` lists `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`

## History

- 2026-11-24 · Day-one Telegram brief + desk tab · Plan: `.cursor/plans/archive/telegram-desk-brief.md`
