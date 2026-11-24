# Feature: One decision on the report

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/report.py`, `trade_researcher/desk/track.py`

## Problem and goal

A run already decides bias, action, and the usable chance in code. `summary.md` and the per-ticker Markdown then print a second rank (`0.4 × verified + 0.6 × edge`) and paste the full brief twice. A person opening the folder cannot tell which number counts, or how often that decision label was right before.

## Requirements

- R1. When `summary.md` is written, the app shall keep the ranked table and, under it, one line per ticker with the bias · action label, the usable chance, any gate that failed when the action is not Setup, and the two-week target. The file shall not repeat the full catalyst brief.
- R2. When a ticker Markdown file is written, the app shall lead with that same line, then the chance recipe, the usable-chance recipe, whether the catalyst is real (the verified checklist), and what would prove the call wrong. Analyst notes, the debate, and the raw feeds shall sit under an Appendix heading after that lead.
- R3. When the judge's near-term direction and the usable chance point opposite ways (up versus down, using the same 55 / 45 bands as a horizon lean), the ticker file shall say so in one sentence and name the usable chance as the number that counts. When either side is flat, or they agree, that sentence shall be absent.
- R4. When `summary.md` is written, the app shall include how often each saved decision label went its way on calls old enough to score. When none are old enough, the section shall say so. The app shall not recompute chance, bias, or action to produce that section.
- R5. When `summary.md` or a ticker Markdown file is written, the app shall not present edge, or `0.4 × verified + 0.6 × edge`, as a rank.
- R6. When the judge's near-term essay is present, the disagreement sentence shall use the structured direction and percent, and shall not copy that essay.
- R7. When a ticker run failed, the summary line and the ticker file shall say the run failed and shall not invent a decision.

## Out of scope

- Changing board weights, gates, the raw chance, or the usable-chance haircut.
- Changing `report.html`, the judgment screen, or `desk.json`.
- Removing the verified checklist. Verified stays as "is the catalyst real?"
- Changing batch ordering inside the runner. The written summary ranks by the decision.
- Allowlisting link schemes.

## Experience

Open the run folder. `summary.md` is the table, one line per name, and a short past-calls scorecard. `NVDA.md` opens on the decision, the recipe, the evidence checklist, and what would prove it wrong. The essays are under Appendix.

## Data and interfaces

No new files, fields, or environment variables. `summary.md` and `{ticker}.md` change their section order. `track/calls.jsonl` is unchanged. The past-calls section reads the review the report already computes.

## Security

The disagreement sentence is built from the structured near-term direction and percent and from the code usable chance. Threat: model prose in that sentence would let a headline steer the number a person acts on. Mitigation: do not copy the judge's why text into that sentence (`docs/security.md` category 8). Vendor and model text that already lands in the Appendix stays text in the Markdown file. No new secret, input, or external write.

## Verification

`tests/test_report_decision.py` for the Markdown. Existing decision tests still cover the unchanged math.

## Open questions

---

## How it works

`report.judgment_sentence` is the one line on `summary.md` and at the top of each ticker file: bias · action, usable chance, gates that failed when the action is not Setup, and the two-week target. `report.disagreement_line` adds a sentence only when the judge's near-term direction and the usable chance are opposite up/down leans (the same 55 / 45 bands as `_horizon_lean`). The ticker file then prints the chance recipe, the usable recipe, the verified checklist, and what would prove the call wrong. Analyst notes, the debate, the scenario arithmetic, and the raw feeds sit under `## Appendix`. `summary.md` no longer repeats the full brief. `Review.decision_record` prints the hit rate by saved action (or the older setup string when action is absent) from calls `review` already scored. `report.html` is unchanged.

## Tests

- R1 → `tests/test_report_decision.py::test_summary_is_the_table_and_one_line_per_ticker`
- R2 → `tests/test_report_decision.py::test_ticker_file_leads_with_the_decision_and_appends_the_essays`
- R3 → `tests/test_report_decision.py::test_disagreement_line_names_the_usable_chance`
- R4 → `tests/test_report_decision.py::test_summary_includes_how_often_each_label_was_right`, `tests/test_report_decision.py::test_written_summary_includes_a_scored_label`
- R5 → `tests/test_report_decision.py::test_markdown_does_not_rank_by_edge`
- R6 → `tests/test_report_decision.py::test_disagreement_line_does_not_copy_the_judge_essay`
- R7 → `tests/test_report_decision.py::test_a_failed_run_does_not_invent_a_decision`

## History

- 2026-11-21 · `.cursor/plans/one-decision-report.md` · one-decision-report
