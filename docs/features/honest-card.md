# Feature: Honest card

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/provenance.py`, `html_report.py`, `report.py`, `dashboard.py`, `outlook.py`, `schemas.py`, `signals.py`

## Problem and goal

A Trade Researcher card already shows a call, chance, and evidence, but a reader cannot tell what produced the run, which fetch backs a figure, or whether a blank block means “looked and empty” versus “not read for this as-of.” Upstream TradingAgents made citations and run provenance first-class; this feature brings that accountability onto our full card and Markdown without changing chance, bias, or action math.

## Requirements

- R1. When a run is written, `run.json` shall include a `run_settings` object with at least: `as_of`, package version, LLM provider, quick model, deep model, `judge_samples`, `debate_rounds`, and the data vendors that actually answered on any ticker in the batch (names only, never keys).
- R2. When `report.html` or `{TICKER}.html` is rendered for a successful ticker, the page shall show a short provenance strip (as-of, models, vendors, version) near the top of that ticker’s card, escaped as plain text.
- R3. When a dossier source is collected, the app shall attach a stable source id (e.g. `s1`) plus provenance fields: tool/source name, as-of date, and whether the fetch was `ok`, `empty`, `unavailable`, or `not_read` (today-only fields skipped on a past-dated run).
- R4. When the full HTML card (and that ticker’s Markdown) is written, the app shall append a Sources section listing each source id with name, as-of, and status; figure callouts on the card that already quote source metrics shall be able to cite those ids (e.g. `[s3]`), escaped.
- R5. When a block or feed is `unavailable` or `not_read`, the card and gaps list shall say so in those words (or an equivalent fixed phrase), and shall not present that block as a quiet “nothing found.”
- R6. When a block or feed is `empty` after a successful fetch, the card shall present it as looked-and-empty, distinct from `unavailable` / `not_read`.
- R7. When the judge returns scenarios, each scenario shall include a short `drivers` string (what must differ for that case) in addition to the existing `trigger`; `watch` and `invalidation` on the call remain required.
- R8. When scenarios are shown on the full card and in ticker Markdown, each scenario line shall show name, probability, move, drivers, and trigger; the call’s watch list and invalidation shall remain visible (existing kill / watch surfaces may be reused, not duplicated verbatim if already shown).
- R9. When `schemas.derive`, `schemas.consensus`, or `decision.decide` run after this change, chance, bias, action, usable chance, and gate math shall match the pre-change formulas for the same inputs (characterization tests lock the numbers).
- R10. When an older run folder has no `run_settings` or source ids, the dashboard and card shall still open; provenance and Sources are omitted rather than invented.

## Out of scope

- Changing chance, bias, action, usable-chance haircuts, or board weights.
- Thesis-review / pre-mortem agent, settlement lessons into the next judge, social relevance filter, mode playbooks, checkpoints, Macro/Quant specialists, Tauric data, or a TypeScript rewrite (PR2 / later).
- Numbered citations on the command board or ticker workspace (full card + ticker Markdown only).
- Allowlisting `javascript:` link schemes (stays on the backlog).

## Experience

After a run, open the full card. Near the top: as-of, models, vendors, version. Scenario rows name drivers and triggers. Blanks say not read / unavailable / empty clearly. A Sources list at the end maps `[sN]` to what was fetched. Chance · bias · action look the same as before for the same dossier and judge call.

## Data and interfaces

- `run.json`: add top-level or sibling `run_settings` (batch-level); keep today’s per-ticker array.
- Dossier / feeds / blocks: provenance + source id on collect (or a parallel map written into the result); gaps distinguish `not_read` / `unavailable` / `empty`.
- `schemas.Scenario`: add `drivers: str`; existing `trigger`, call-level `watch`, `invalidation` stay.
- HTML: provenance strip + Sources appendix on `report.html` / `{TICKER}.html`; ticker `.md` mirrors Sources and scenario drivers.
- No new env vars or secrets.

## Security

| New / changed | Threat | Mitigation | Category |
|---|---|---|---|
| Provenance / vendor names in HTML and Markdown | XSS via vendor or model text | Escape all provenance strings, source notes, drivers, triggers, watch, invalidation | Injection |
| `run_settings` on disk | Secret leakage | Vendor and model **names** only; never API keys, tokens, or raw `.env` values | No secrets in output |
| Source ids cited on the card | Model invents ids | Citations only for ids allocated at collect time; unknown ids are not rendered as real sources | Input validation (LLM output) |
| Status labels (`not_read`, etc.) | Confused quiet vs failure | Fixed status vocabulary from code, not free model prose | Safe failure |

No new secrets. Dashboard remains loopback-only.

## Verification

- Unit: `run_settings` shape on write; Sources section lists allocated ids; `not_read` vs `empty` vs `unavailable` labels; Scenario accepts `drivers`; HTML/Markdown escape drivers and source notes.
- Characterization: existing decision / outlook tests still pass with unchanged chance/bias/action for fixtures (R9).
- Security: provenance and Sources escape markup; `run_settings` fixture has no key-shaped values.
- Manual: `trade-researcher NVDA` (or a fixture-backed render), open `{TICKER}.html`, confirm provenance strip, scenario drivers, Sources list, and that Setup/chance match a pre-change mental check on the same inputs.

## Open questions

---
<!-- Filled by /ship once built. -->

## How it works

`provenance.attach` runs at collect (and again before write) and stamps each feed/block with `s1…`, as-of, and status. `run.json` is `{run_settings, tickers}`; the dashboard accepts that shape or a legacy list. Full HTML cards show a provenance strip, data-gaps with status words, scenario drivers, and a Sources section. Ticker Markdown mirrors Sources (escaped) and scenario drivers in the brief appendix.

## Tests

- R1 → `tests/test_honest_card.py::test_run_json_includes_run_settings`
- R2 → `tests/test_honest_card.py::test_card_shows_provenance_strip` (via `test_provenance_and_sources_escape_markup` / write path)
- R3 → `tests/test_honest_card.py::test_attach_provenance_assigns_ids_and_status`
- R4 → `tests/test_honest_card.py::test_run_json_includes_run_settings` (Sources in HTML/MD)
- R5 → `tests/test_honest_card.py::test_gaps_say_unavailable_or_not_read`, `test_card_shows_data_gaps_with_status_words`
- R6 → `tests/test_honest_card.py::test_gaps_say_empty_when_looked`
- R7 → `tests/test_honest_card.py::test_scenario_requires_drivers_field`
- R8 → `tests/test_honest_card.py::test_scenario_list_shows_drivers_and_trigger`, `test_brief_scenarios_include_drivers`
- R9 → `tests/test_honest_card.py::test_derive_unchanged_without_drivers` (+ outlook/street fixtures)
- R10 → `tests/test_honest_card.py::test_legacy_run_json_list_still_loads`, `test_list_runs_reads_wrapped_run_json`, `test_card_omits_provenance_without_settings`
- Security → `test_provenance_and_sources_escape_markup`, `test_run_settings_has_no_secret_values`, `test_sources_markdown_escapes_markup`

## History

- 2026-11-24 · built · `.cursor/plans/archive/honest-card.md`
