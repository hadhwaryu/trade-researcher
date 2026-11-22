# Stop a feature at the spec

## Goal

A mid-chat "feature that" writes `docs/features/<feature>.md` at `proposed` and stops. The plan, the build, and the pull request wait for a later approval.

## Done when

- `AGENTS.md` and `.cursor/rules/workflow.mdc` say the spec stops the turn.
- `.cursor/rules/plan-format.mdc` says a plan is not written in the same turn as a new spec.
- `pytest tests/test_run_folder_name.py` passes. The review stub used by those tests includes `decision_record`.

## Design

None: single-component change. Rule text and one test stub.

## Security

None: no new input, output, secret, or external write.

## Tasks

- [x] Write the stop rule into `AGENTS.md`, `.cursor/rules/workflow.mdc`, and `.cursor/rules/plan-format.mdc`. Check: those files contain the later-approval sentence.
- [x] Give the folder-name review stub a `decision_record` method. Check: `pytest tests/test_run_folder_name.py -q`.

## Docs to update

`AGENTS.md`. No feature spec, architecture, security, or operations change.

## Notes
