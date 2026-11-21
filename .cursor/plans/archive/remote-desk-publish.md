# Plan: Remote desk publish (slice 1 of 2)

## Goal

Implement the **produce + store** half of [docs/features/remote-desk-board.md](../../docs/features/remote-desk-board.md): publish schedule slot status and `desk.json` board artifacts to a private `state` branch shape, driven by GitHub Actions weekday slots. Worker UI (R4–R11) is a **follow-up plan/PR**.

## Done when

- R1 → `tests/test_remote_publish.py::test_actions_workflow_declares_denver_slots` (workflow runs scan path, not watch)
- R2 → `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets`
- R3 → `tests/test_remote_publish.py::test_missed_and_failed_slots_recorded_without_board`
- (R4–R11 deferred to `remote-desk-worker` plan)

## Design

1. **Python publish module + Actions workflow** — `catalyst_desk/desk/remote_publish.py` builds `state/schedule/YYYY-MM-DD.json` and `state/boards/<run_id>/desk.json` (or latest pointer); workflow checks out, runs `--slot` / scan, then commits to `state`. Matches He-Man. No new runtime deps.
2. **Worker in this PR** — Too many tasks + new npm stack; defer.

**Recommend 1.** Slice 1 ships always-on produce; slice 2 serves the board.

```mermaid
flowchart LR
  Cron[GHA cron Denver slots] --> Slot[catalyst --slot / scan]
  Slot --> Pub[remote_publish]
  Pub --> State[state branch JSON]
```

## Security

- Actions secrets only (Massive/LLM + `GITHUB_TOKEN` contents write). Threat: secrets in published JSON. Mitigation: publish scrub + test that common env key names never appear in artifact (categories 1–2).
- New workflow file ⚠ CI — ask already answered by approved spec; keep `permissions: contents: write` scoped to the publish job only.
- No Worker auth yet (slice 2).

## Tasks

- [x] 1. Write failing tests for publish artifact shape: board copy, day schedule slots, no secret leakage (R2, R3 data)
  - Check: `pytest tests/test_remote_publish.py -q` fails on missing module
- [x] 2. Implement `remote_publish` helpers (build day schedule JSON; copy/scrub desk.json; write under a staging dir)
  - Check: publish tests pass
- [x] 3. Write failing test that the Actions workflow file declares the three Denver weekday crons and invokes publish (not `--watch`) (R1)
  - Check: workflow assertion test fails until YAML exists
- [x] 4. ⚠ Add `.github/workflows/remote-desk.yml` (schedule + workflow_dispatch; install; run slot/scan; publish to `state`) + document secret names in `.env.example` / operations note
  - Check: R1 test passes; `pytest tests/test_remote_publish.py -q`
- [x] 5. Tick plan Notes with pointer to follow-up `remote-desk-worker` for R4–R11; no Worker code in this PR
  - Check: plan Notes filled; `pytest tests/test_remote_publish.py -q`

## Docs to update

`docs/features/remote-desk-board.md` (partial How it works for publish), `docs/operations.md`, `.env.example` (Actions secret *names* only). Architecture decision: produce on Actions / store on `state`. Worker docs in slice 2.

## Notes

- Split from full remote-desk-board: Worker auth/UI is out of this PR — next plan `remote-desk-worker` (R4–R11).
- Base branch: `feat/massive-board-enrichment` (desk.json board enrichment).
- Denver→UTC crons assume standard time (UTC-7); DST may need a follow-up or `workflow_dispatch` catch-up.
