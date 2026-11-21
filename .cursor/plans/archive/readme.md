# Plan: README

## Goal

Ship the approved product front door in `README.md` per [docs/features/readme.md](../../docs/features/readme.md): pitch + code-owns-decision disclaimer, one Mermaid run flowchart, install/commands, doc links, license — locked by an offline structure test.

## Done when

- R1 → `tests/test_readme.py::test_pitch_and_code_decision_disclaimer`
- R2 → `tests/test_readme.py::test_mermaid_run_flowchart`
- R3 → `tests/test_readme.py::test_install_and_required_key`
- R4 → `tests/test_readme.py::test_common_commands`
- R5 → `tests/test_readme.py::test_docs_links`
- R6 → all of the above plus `tests/test_readme.py::test_required_sections`
- R7 → `tests/test_readme.py::test_license_and_notice`

## Design

None: single-component change (README + structure test).

## Security

None beyond the spec: static docs; env var *names* only; no secrets in the README or test.

## Tasks

- [x] 1. Write failing structure tests in `tests/test_readme.py` for R1–R7.
  Check: `pytest tests/test_readme.py` — failures cite missing sections/phrases, not import errors.
- [x] 2. Rewrite `README.md` to satisfy the spec (pitch, Mermaid flowchart, Run, Docs, License).
  Check: `pytest tests/test_readme.py` passes.
- [x] 3. Mark `docs/features/readme.md` status `approved` → leave How it works / Tests / History for `/ship`.
  Check: status line is `approved`; open questions empty.

## Docs to update

- `docs/features/readme.md` — `/ship` fills How it works, Tests, History, status `built`, key files.
- None of architecture / security / operations / AGENTS unless `/ship` finds drift.

## Notes

Worktree: `../catalyst-desk-readme` on `feat/readme`. Primary checkout stays on `feat/interactive-desk`.

## Status

Done — shipped.
