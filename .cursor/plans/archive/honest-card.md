# Plan: Honest card

## Goal
Make each full card accountable: run provenance, source ids with clear fetch status, and scenario drivers — without changing chance/bias/action. Spec: `docs/features/honest-card.md` (R1–R10).

## Done when
- R1 → `tests/test_honest_card.py::test_run_json_includes_run_settings`
- R2 → `tests/test_honest_card.py::test_card_shows_provenance_strip`
- R3 → `tests/test_honest_card.py::test_attach_provenance_assigns_ids_and_status`
- R4 → `tests/test_honest_card.py::test_sources_section_lists_ids` (+ markdown)
- R5 → `tests/test_honest_card.py::test_gaps_say_unavailable_or_not_read`
- R6 → `tests/test_honest_card.py::test_gaps_say_empty_when_looked`
- R7 → `tests/test_honest_card.py::test_scenario_requires_drivers_field`
- R8 → `tests/test_honest_card.py::test_scenario_list_shows_drivers_and_trigger`
- R9 → existing `tests/test_outlook.py` / `tests/test_street.py` decision fixtures still pass (no formula edits)
- R10 → `tests/test_honest_card.py::test_legacy_run_json_list_still_loads` (+ card without provenance omits strip)
- Security → `tests/test_honest_card.py::test_provenance_and_sources_escape_markup`, `test_run_settings_has_no_secret_values`

## Design
- New `desk/provenance.py`: classify status (`ok`/`empty`/`unavailable`/`not_read`), `attach(dossier)` assigns `s1…`, `sources_list(dossier)`, `run_settings(config, as_of, results)`.
- Optional `status` + `source_id` on `Feed` / `Block`; `Dossier.gaps()` uses status words.
- `run.json` becomes `{"run_settings": …, "tickers": […]}`; dashboard accepts list **or** wrapped dict (R10).
- `Scenario.drivers: str` (default `""` so old fixtures load); HTML/MD show drivers when non-empty.
- Recommendation: do not invent citations the model did not allocate — only list attached ids.

```mermaid
flowchart LR
  Collect[collect] --> Attach[provenance.attach]
  Attach --> Decide[decision unchanged]
  Decide --> Write[write_reports]
  Write --> RunJSON[run.json + settings]
  Write --> Card[HTML Sources + strip]
```

## Security
Covered by spec table. Dashboard `_setups_from_payload` must not execute vendor text. Escape provenance/source/driver strings in HTML.

## Tasks
- [x] T1. Write failing tests for Scenario `drivers` + derive/decide unchanged on fixtures (R7, R9). **Check:** `pytest tests/test_honest_card.py::test_scenario_requires_drivers_field tests/test_outlook.py::test_usable_chance_haircuts_match_the_recipe -q` (second may be renamed — use existing chance test that fails only if formulas change)
- [x] T2. Add `drivers` to `schemas.Scenario` + judge prompt note. **Check:** T1 green for schema tests
- [x] T3. Write failing tests for classify/attach/gaps statuses (R3, R5, R6). **Check:** `pytest tests/test_honest_card.py -k provenance -q` red for right reason
- [x] T4. Implement `desk/provenance.py`, wire `attach` at end of `collect`, update `gaps()`. **Check:** T3 green
- [x] T5. Write failing tests for `run_settings`, wrapped `run.json`, legacy list, provenance strip + Sources HTML/MD, escaping (R1, R2, R4, R10, security). **Check:** red then
- [x] T6. Implement `run_settings` write, dashboard dual-shape read, HTML/MD strip + Sources + scenario drivers display (R1, R2, R4, R8). ⚠ `html_report.py`. **Check:** `pytest tests/test_honest_card.py tests/test_dashboard.py -q`
- [x] T7. Confirm R9: no edits to chance math; run outlook/street decision tests. **Check:** `pytest tests/test_outlook.py tests/test_street.py tests/test_honest_card.py -q`

## Docs to update
`docs/features/honest-card.md` (built), `docs/architecture.md` (run.json shape + provenance), `docs/security.md` (provenance outputs row if needed). Not AGENTS.md unless high-risk paths list needs provenance.py.

## Notes
