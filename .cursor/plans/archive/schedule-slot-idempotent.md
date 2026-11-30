# schedule-slot-idempotent

## Goal
Stop a second `--slot` for the same Denver date+slot from re-scanning or flipping an on-time `ran` to `missed` after the grace window.

## Done when
- `run_due` returns the existing `ran`/`missed`/`failed` status when that date+slot is already in `slots.jsonl`
- `test_already_recorded_slot_is_not_rerun_or_remarked_missed` passes
- `test_already_missed_slot_is_not_rescanned` and `test_already_failed_slot_is_not_retried_in_the_same_slot` pass

## Design
None: single-component change in `desk/schedule.py`.

## Security
None: no new inputs, outputs, or secrets. Local jsonl read only.

## Tasks
- [x] Failing tests for idempotent ran / missed / failed
- [x] Early return in `run_due` when date+slot already recorded
- [x] Update `docs/features/scheduled-scans.md`

## Docs to update
`docs/features/scheduled-scans.md`

## Notes
Same-slot retry after `failed` is intentionally disabled; next slot recovers (R3).
