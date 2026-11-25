# Plan: Report ask

## Goal

Add a localhost desk **Ask about this run** panel that answers questions from allowlisted run files via the configured quick LLM, without changing chance/bias/action. Spec: `docs/features/report-ask.md`.

## Done when

- R1 → Ask panel HTML present when ticker open
- R2 → `POST /api/report-ask` returns answer JSON; panel JS submits without navigation
- R3 → Context builder only reads allowlisted files under the run folder
- R4 → Uses quick-tier client (mocked in tests)
- R5 → Answer escaped in panel / JSON body safe for HTML insert
- R6 → No report file writes; prompt forbids inventing decision numbers
- R7 → Bad run/ticker/empty/overlong → 4xx, no LLM
- R8 → Missing key / provider error → error payload, process lives
- R9 → No Ask panel on board-only view
- R10 → Endpoint only on existing loopback dashboard handler

## Design

Option A: Duplicate brief fields into `desk.json` for ask — stale vs Markdown, more surface.
Option B (recommended): On ask, read allowlisted files from the run folder + call quick LLM once.

```mermaid
flowchart LR
  Panel -->|POST run ticker question| API["/api/report-ask"]
  API --> Ctx[Allowlisted files]
  Ctx --> LLM[Quick LLM]
  LLM --> Panel
```

## Security

Covered by the spec table. Plan adds: POST body size cap; never log the API key; tests mock LLM (no network).

## Tasks

- [x] T1. Failing tests: context allowlist + validation (empty/overlong/bad ticker) and mocked LLM answer; escape. **Check:** `pytest tests/test_report_ask.py -q`
- [x] T2. ⚠ Implement `desk/report_ask.py` (gather + ask) until T1 green. **Check:** same as T1
- [x] T3. Failing tests: dashboard `POST /api/report-ask` + Ask panel present/absent. **Check:** `pytest tests/test_dashboard.py -k report_ask -q`
- [x] T4. ⚠ Wire endpoint + panel in `dashboard.py` until T3 green. **Check:** T3 + `ruff check` on touched files
- [x] T5. Docs notes for ship (`report-ask.md` How it works deferred to ship; architecture/security rows if needed). **Check:** feature doc status stays approved until ship

## Docs to update

`docs/features/report-ask.md` (ship fills How it works / Tests / History). `docs/architecture.md` decision. `docs/security.md` row for ask POST. `docs/operations.md` only if a new operator step appears (optional one-liner).

## Notes

- Worktree: `trade-researcher-report-ask` on `feat/report-ask`. Temporal stays on primary checkout.
- User pre-approved specs and said build.

## Status

Done 2026-11-25. Shipped.
