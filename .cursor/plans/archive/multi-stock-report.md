# Multi-stock catalyst reports

## Goal

Write one HTML catalyst card per ticker in the run folder, the same card `report.html` already builds. Spec: `docs/features/multi-stock-report.md` (approved).

## Done when

- R1 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`
- R2 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`, `test_one_ticker_page_links_back_to_the_board`
- R3 → `tests/test_multi_stock_report.py::test_a_ticker_without_a_decision_does_not_invent_one`
- R4 → `tests/test_multi_stock_report.py::test_ticker_page_escapes_headline_name_and_failure`
- R5 → `tests/test_multi_stock_report.py::test_unsafe_ticker_does_not_escape_the_run_folder`
- R6 → `tests/test_multi_stock_report.py::test_board_ticker_cell_links_to_the_html_file`
- R7 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`, `test_board_ticker_cell_links_to_the_html_file`
- R8 → `tests/test_multi_stock_report.py::test_empty_run_writes_no_ticker_html`

## Design

The batch page and the per-ticker file must show the same card.

1. **Render the existing card into `{TICKER}.html` at write time.** `html_report.render_ticker` reuses `card_html` and the report CSS. `write_reports` writes the file after `safe_ticker_component`. The board ticker cell links to that file. Failed names get a short page, not a card.
2. **Split `report.html` after it is written.** A second pass would cut each `<article>` out of the batch page. The batch script hides the card until a hash is set, so the extracted file would still need a shell. Parsing our own HTML is brittle when the card markup changes.

Recommend 1. One renderer, the path check happens before the write, and a failed ticker never goes through `card_html`.

```mermaid
flowchart LR
  Batch[write_reports] --> Safe[safe_ticker_component]
  Safe --> Card[render_ticker]
  Card --> File["{TICKER}.html"]
  Batch --> Board[report.html ticker link]
```

## Security

- New output `{TICKER}.html` includes headline, company name, and failure text. Threat: markup becomes HTML. Mitigation: `html.escape` on those strings. Category 5. Spec security section.
- New path from the ticker. Threat: `../evil` leaves the run folder. Mitigation: `safe_ticker_component` before any ticker HTML write; rejection writes nothing outside the folder. Category 3.
- Chance, bias, and action stay the run's decision. No comparison prose. Category 8.
- No new secret or external write. Categories 1 and 2.

## Tasks

- [x] 1. Write failing tests for R1, R2, R7, R8 in `tests/test_multi_stock_report.py`. Check: `pytest tests/test_multi_stock_report.py -q` fails because the HTML files are missing.
- [x] 2. Implement `render_ticker` and the per-ticker write for a card, including prev/next in rank order and the link back to `report.html`. Check: the R1, R2, R7, R8 tests pass.
- [x] 3. Write failing tests for R3, R4, R5. Check: `pytest tests/test_multi_stock_report.py -q` fails on the failure page, the escape, and the path.
- [x] 4. Implement the failure page, escaping, and the pre-write path rejection. Check: R3, R4, R5 pass.
- [x] 5. Write the failing R6 board-link test. Check: it fails because the ticker cell is plain text.
- [x] 6. ⚠ Add the ticker-cell link in `html_report.py` without a new column, and ignore a click that started on that link. Check: R6 passes and `pytest tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card -q` still passes.
- [x] 7. Record the new file in `docs/security.md`, `docs/architecture.md`, and `docs/operations.md`. Check: those docs name `{TICKER}.html` and the new tests.

## Docs to update

`docs/features/multi-stock-report.md`, `docs/architecture.md`, `docs/security.md`, `docs/operations.md`. Not `AGENTS.md`.

## Notes

Done — shipped 2026-11-22. Merged main's desk-readability board classes into the ticker-cell link.
