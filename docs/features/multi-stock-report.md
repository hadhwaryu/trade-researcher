# Feature: Multi-stock catalyst reports

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`, `trade_researcher/desk/report.py`

## Problem and goal

A run already accepts several tickers (`catalyst NVDA,PLTR`, a scan, or the watchlist merged into that batch). It writes one folder: `summary.md` (ranked table and one decision line per name), `{TICKER}.md`, and a single `report.html` whose board opens one card at a time. The Markdown file is not the catalyst report page. There is no HTML file that is just that stock's card — judgment, decision, evidence, chatter, and price — the way `report.html` shows it. This feature writes that page for every stock in the run, so a multi-stock run produces a catalyst report for each name, not only a combined board.

## Requirements

- R1. When a run is saved with one or more tickers, the app shall write one HTML file per ticker in that run folder, named `{safe_ticker_component(ticker)}.html`. The file shall contain that ticker's full catalyst card: the same decision, evidence, chatter, and price sections `report.html` already renders for that ticker.
- R2. When the standalone page is opened, the full card shall be visible without the batch board. The page shall link back to `report.html`. When the run has another ticker, the page shall link to the previous and next ticker files in the same order as the ranked summary.
- R3. When a ticker has no decision (the run failed, or there is no call), its HTML file shall say the run failed, or that there is no call, and shall not invent a chance, a bias, an action, or a price.
- R4. When a headline, a company name, or a failure message contains markup, the standalone page shall escape it as HTML text.
- R5. When the ticker is not a safe path component, the app shall refuse the file (the same `safe_ticker_component` rejection already used for `{TICKER}.md`) and shall not write outside the run folder.
- R6. When `report.html` lists a ticker on the board, the ticker cell shall link to that ticker's HTML file. The landing list shall stay the existing seven columns, in the existing order.
- R7. Chance, bias, and action on the standalone page and on that board link's row shall be the decision the run already computed. The page shall not recompute them and shall not add a score.
- R8. When a run has no tickers, the app shall write no per-ticker HTML file. `report.html`, `summary.md`, and `{TICKER}.md` shall stay as they are today aside from the board link in R6.

## Out of scope

- A model-written essay that compares the names, picks a winner, or states a new chance for the group.
- Recomputing chance, bias, or action, or changing gates, weights, or rank order.
- A new command, a new env var, PDF export, or a public host.
- Restyling the command board, the ticker workspace, or the full card (the card stays the one `report.html` already builds).
- Changing how many names a scan sends to a deep run.

## Experience

Run `catalyst NVDA,PLTR`. The run folder still has `report.html` and `summary.md`. It also has `NVDA.html` and `PLTR.html`. Open `NVDA.html`: the full card for NVDA, a link back to the board, and a link to `PLTR.html`. A name whose run failed gets a short page that says so and shows no decision. One ticker still gets the file, so every saved name has the same artifact.

## Data and interfaces

New files: `{TICKER}.html` beside `{TICKER}.md` in the existing run folder under `CATALYST_RESULTS_DIR` (default `~/.catalyst-desk/reports/`). No new env var, secret, or `desk.json` field. The dashboard already serves HTML files inside a run folder; this feature adds no server route.

## Security

- New output: `{TICKER}.html` under the run folder, including vendor and model text. Threat: markup in a headline or error becomes HTML. Mitigation: escape those strings (`docs/security.md` category 5).
- New path: the ticker becomes a filename. Threat: a ticker such as `../evil` writes outside the run folder. Mitigation: `safe_ticker_component`, and no write on rejection (category 3).
- The page shows the run's chance, bias, and action. Threat: a new paragraph lets model prose set the number a person acts on. Mitigation: do not add comparison prose; render the decision already on the result (category 8).
- No new secret and no new external write (categories 1 and 2).

## Verification

Unit tests for R1–R8, including a markup escape case and a ticker that must not escape the run folder. One manual check: `catalyst NVDA,PLTR` with `CATALYST_NO_BROWSER=1`, then open `NVDA.html` and the board link on `report.html`.

## Open questions

---

## How it works

`write_reports` sorts the run with the same key as `summary_rows`, checks every ticker with `safe_ticker_component`, then writes `{TICKER}.html` and `{TICKER}.md`. `render_ticker` reuses `card_html` and opens the full card (`show-detail`, `is-open`, `show-full`). The price-chart hover script is the same one `report.html` uses. The page links to `report.html` and to the previous and next files in that rank order. A result with no decision gets a short page: "Run failed." plus the error, or "No call." The batch board's ticker cell links to the file and stays seven columns. A click on that link does not also open the in-page card.

## Tests

- R1 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`, `test_ticker_page_chart_hover_uses_the_batch_handler`
- R2 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`, `test_one_ticker_page_links_back_to_the_board`
- R3 → `tests/test_multi_stock_report.py::test_a_ticker_without_a_decision_does_not_invent_one`
- R4 → `tests/test_multi_stock_report.py::test_ticker_page_escapes_headline_name_and_failure`
- R5 → `tests/test_multi_stock_report.py::test_unsafe_ticker_does_not_escape_the_run_folder`
- R6 → `tests/test_multi_stock_report.py::test_board_ticker_cell_links_to_the_html_file`
- R7 → `tests/test_multi_stock_report.py::test_each_ticker_gets_the_catalyst_card`, `test_board_ticker_cell_links_to_the_html_file`
- R8 → `tests/test_multi_stock_report.py::test_empty_run_writes_no_ticker_html`

## History

- 2026-11-22 · `.cursor/plans/archive/multi-stock-report.md` · https://github.com/hadhwaryu/catalyst-desk/pull/33

