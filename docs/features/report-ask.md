# Feature: Report ask

- Status: built
- Risk: high
- Key files: `trade_researcher/desk/report_ask.py`, `trade_researcher/desk/dashboard.py`

## Problem and goal

A saved run’s full card is dense. The operator wants a small chat on the localhost desk to ask questions about **this run / this ticker** and get answers grounded in the files already on disk — without scrolling the whole card and without the model inventing a new chance, bias, or action. Day one uses the existing DeepSeek (or configured) quick LLM; no free-web search and no live Massive refetch from the ask path.

## Requirements

- R1. When a Runs-tab ticker is open in the main pane (full-card iframe or detail fallback), the desk shall show an **Ask about this run** panel with a text field and submit control for that run and ticker.
- R2. When the operator submits a non-empty question via that panel, the desk shall `POST` to a localhost ask endpoint (not GET) with the selected run id, ticker, and question, and shall show the answer (or an error) in the panel without navigating away.
- R3. When the ask endpoint runs, the app shall build context only from allowlisted files under that run folder for that ticker (at least: `{TICKER}.md` when present, else `summary.md` excerpts; plus structured decision fields from `run.json` / `desk.json` when present) and shall not fetch Massive, Reddit, or other vendors for the answer.
- R4. When the ask endpoint answers, the app shall call the configured **quick** LLM through the existing `llm_clients` / config path (default DeepSeek) with a timeout, and shall not use the judge/deep model for this path unless the plan later says so.
- R5. When the model returns text, the desk shall escape it before inserting it into the HTML panel (injection-safe). The question string shall be length-capped and treated as untrusted.
- R6. When the answer is produced, the app shall not change stored chance, bias, action, gates, or report files. The system prompt shall instruct the model to explain the dossier only and not invent new decision numbers; if the dossier lacks an answer, the reply shall say so.
- R7. When run id or ticker is missing, unknown, path-escaping, or the question is empty/overlong, the endpoint shall return a clear client error (4xx) and shall not call the LLM.
- R8. When the LLM key is missing or the provider errors, the endpoint shall return a clear error payload and shall not crash the dashboard process.
- R9. When no ticker is selected (board-only view), the Ask panel shall be absent.
- R10. When the dashboard remains loopback-only; the ask endpoint shall bind only with the existing desk server (127.0.0.1) and shall not open a public host.

## Out of scope

Multi-turn memory across reloads; free-web search; live vendor refetch; Track-record ask; changing chance/bias/action math; React/SPA; streaming tokens; a second LLM provider stack beyond existing config; binding on `0.0.0.0`.

## Experience

Open `trade-researcher --dashboard`, pick a run, open a ticker. Under (or beside) the card, type e.g. “Which gate failed?” → submit → see an answer grounded in that ticker’s brief. Empty question does nothing useful (client or 4xx). Missing API key shows a short error in the panel. Refresh clears the thread (no persisted chat).

## Data and interfaces

- New module: `trade_researcher/desk/report_ask.py` (context gather + prompt + LLM call).
- New endpoint on the stdlib dashboard: e.g. `POST /api/report-ask` with form/JSON fields `run`, `ticker`, `question`.
- Reuses existing LLM env/config (`DEEPSEEK_API_KEY`, `CATALYST_LLM_PROVIDER`, `CATALYST_QUICK_THINK_LLM`, `CATALYST_LLM_TIMEOUT`, and `TRADE_RESEARCHER_*` equivalents). No new secret names required.
- Reads only under the reports root via existing run-folder resolution + `safe_ticker_component`.

## Security

| New / changed | Threat | Mitigation | Category |
|---|---|---|---|
| `question` POST body | Prompt injection / oversized payload | Cap length; never shell; timeout on LLM | 5, 8 |
| Answer HTML | XSS from model text | `html.escape` before panel insert | 5 |
| `run` / `ticker` | Path escape | Existing run stamp + `safe_ticker_component`; allowlisted filenames only | 3 |
| LLM call from dashboard | Unexpected egress / key leak | Existing clients; no key in response; loopback only | 1, 4, 9 |
| Model steers decision | Operator acts on invented chance | Prompt + R6; numbers stay code-owned; no write-back | 8 |

This feature **narrowly amends** desk-home / desk-researcher-ux “dashboard never calls LLMs”: the only LLM call from the dashboard process is this ask endpoint, report-context only.

## Verification

- Unit tests for context allowlist, validation 4xx, escape of answer markup, and mocked LLM success/error (suite still refuses real network).
- Dashboard/shell test: Ask panel present with ticker, absent without.
- Manual: dashboard → ticker → ask “What is the action?” with a real key; confirm answer cites the run and decision line unchanged on disk.

## Open questions

---

## How it works

Opening a ticker on the Runs desk appends `_ask_panel_html` under the full-card iframe or detail fallback. Submit posts JSON to `POST /api/report-ask`. `report_ask.ask` resolves the run folder, builds allowlisted context (`{TICKER}.md` or `summary.md`, plus ticker slices of `run.json` / `desk.json`), calls the configured quick LLM, and returns `{answer, answer_html}`. The panel uses `textContent` for the answer. Validation failures are 4xx; provider failures are 502. Report files are never written.

## Tests

- R1, R9 → `tests/test_dashboard.py::test_report_ask_panel_present_with_ticker_absent_on_board`
- R2, R5 → `tests/test_dashboard.py::test_report_ask_post_returns_answer_json`
- R3, R4, R6 → `tests/test_report_ask.py::test_gather_context_allowlists_ticker_files_only`, `test_ask_returns_model_answer_and_does_not_write_files`
- R7 → `tests/test_report_ask.py::test_ask_rejects_empty_and_overlong_question`, `test_ask_rejects_bad_ticker_without_calling_llm`, `tests/test_dashboard.py::test_report_ask_post_rejects_bad_ticker`
- R8 → `tests/test_report_ask.py::test_ask_provider_error_is_clear`
- R5 (escape helper) → `tests/test_report_ask.py::test_escape_answer_for_html`
- R10 → endpoint lives on existing loopback `DashboardHandler` (covered by dashboard POST tests + DEFAULT_HOST)

## History

- 2026-11-24 · approved · report-ask chat on desk
- 2026-11-25 · built · `.cursor/plans/archive/report-ask.md`
