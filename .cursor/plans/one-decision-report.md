# One decision on the report

## Goal

Make `summary.md` and each ticker Markdown file lead with the decision the code already computed, and show how often that label was right. Spec: `docs/features/one-decision-report.md`.

## Done when

- R1 → `tests/test_report_decision.py::test_summary_is_the_table_and_one_line_per_ticker`
- R2 → `tests/test_report_decision.py::test_ticker_file_leads_with_the_decision_and_appends_the_essays`
- R3 → `tests/test_report_decision.py::test_disagreement_line_names_the_usable_chance`
- R4 → `tests/test_report_decision.py::test_summary_includes_how_often_each_label_was_right`
- R5 → `tests/test_report_decision.py::test_markdown_does_not_rank_by_edge`
- R6 → `tests/test_report_decision.py::test_disagreement_line_does_not_copy_the_judge_essay`
- R7 → `tests/test_report_decision.py::test_a_failed_run_does_not_invent_a_decision`

## Design

None: the numbers stay in `decision.py`. This change only chooses which of those numbers the Markdown prints, and adds a text scorecard next to the HTML one `track.Review` already builds.

## Security

New output: one disagreement sentence in the ticker Markdown. Threat: model prose steering the act-on number (category 8). Mitigation: the sentence uses the structured near-term direction and percent plus `usable_text()`, and a test rejects the judge's why text. No new secret or external write.

## Tasks

- [x] Write failing tests for the summary line, the ticker lead, the disagreement sentence, the past-calls section, and a failed run. Check: `pytest tests/test_report_decision.py -q` fails because the Markdown still ranks by edge and still pastes the full brief.
- [x] Implement the summary and ticker Markdown, and the past-calls lines on `Review`. Check: `pytest tests/test_report_decision.py tests/test_outlook.py tests/test_track.py -q` passes.
- [x] Update `docs/features/one-decision-report.md`, `docs/features/report.md`, `docs/architecture.md`, and `docs/security.md`. Check: the spec status is `built` and names the tests.

## Docs to update

`docs/features/one-decision-report.md`, `docs/features/report.md`, `docs/architecture.md`, `docs/security.md`.

## Notes
