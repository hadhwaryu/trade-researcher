# Feature: Dashboard layout

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`

## Problem and goal

The dashboard is a run list plus the report. The report opens on a 12-column board, then a long ticker card with no way to jump. This feature rearranges that page so a run is scannable first and the card is navigable, in the dashboard and in the standalone file. Chance, bias, and action stay the numbers the run already computed.

## Requirements

- R1. When a report page is rendered, the landing list shall be one row per analysed ticker, in the existing strongest-first rank, with only these columns in order: rank, ticker, price, today's session move, decision (`display_setup`), usable chance (`usable_text`, the act-on percent), and why.
- R2. When price or today's move is missing, that landing cell shall be an em dash, and shall not show a zero.
- R3. When a ticker has a headline, the landing why shall be that headline. When it has none, the why shall be an em dash.
- R4. When the headline contains markup, the landing why shall escape it.
- R5. When a report page is rendered, the landing list shall not include the analyst read, hype, evidence, the ~2 week / ~2 month / ~6 month targets, or the kill condition.
- R6. When a ticker card is rendered, it shall show the analyst read (the existing Street block), the three horizon dollar targets, and the kill condition (the existing invalidated-if line). Hype and evidence stay on the card.
- R7. When a ticker card is rendered, it shall show one sticky bar with Board, Previous, Next, and jumps to Decision, Evidence, Chatter, and Price on that same card. Section ids shall include the ticker so two cards do not share one. A landing-row pick shall open that card in full-card mode (not judgment-first).
- R8. When a sentiment-board source has no data, the card shall show that source with no direction.
- R9. When the dashboard has at least one report, it shall show the newest run in the main pane and list the other runs newest first. (Signal board when `desk.json` exists; iframe fallback otherwise — `docs/features/desk-home.md`.)
- R10. When the dashboard has no report, the page shall tell the user to run `trade-researcher` and refresh, and shall not embed a report.

## Out of scope

- A dark theme, editing a call in the browser, a public host, or a login.
- Recomputing chance, bias, or action, or adding a score, a source, or new prose. The why is the existing headline.
- Dropping Street, the Massive rail, statements, why and against, the timeline, the chart, paths, the track record, or the screened appendix.
- Allowlisting link schemes (`javascript:` stays on the backlog).
- Splitting `html_report.py`.

## Experience

Open `trade-researcher --dashboard`. The run list is unchanged. The newest report's landing list is the seven columns in R1, with the why clamped to one line so the table fits the width. Click a row for that ticker — the full card opens immediately (desk embeds `{TICKER}.html?embed=1` when that file exists). The sticky bar jumps to the decision, the evidence, where it is talked about, and the price. Board, Previous, and Next still leave the card and move between tickers; in embed mode they update the parent `/dashboard` URL so refresh matches what’s on screen. Opening `report.html` as a file is the same page. An empty results folder still says to run `trade-researcher` and refresh.

## Data and interfaces

No new stored fields, files, or env vars for this layout change. `html_report.render` changes the landing table and the card nav. The dashboard shell later gained a `desk.json` board home (`docs/features/desk-home.md`); older runs without that file still iframe `/run/<id>/report.html`.

## Security

The landing why is model text (the headline). Threat: markup in that cell becomes HTML. Mitigation: escape it, same as the rest of the page (R4). `docs/security.md` category 5 (injection). No new input, secret, or external write. The dashboard stays on `127.0.0.1` and still only reads report files (category 9, unchanged). Chance, bias, and action still come from code (category 8, unchanged).

## Verification

- R1, R2, R5 → `tests/test_outlook.py` landing columns (update the current 12-column assertions in `test_the_report_page_tells_the_story_card_by_card`; do not delete that test).
- R3, R4 → a headline case and an empty-headline case in `tests/test_outlook.py`, including a `<b>` that is escaped.
- R6, R7, R8 → the same page test: Street, the three targets, and invalidated-if are on the card; the sticky bar has the four jumps with per-ticker ids; a source with no data has no direction.
- R9 → `tests/test_dashboard.py::test_dashboard_page_embeds_latest_and_lists_others`.
- R10 → a new dashboard test for the empty results folder.
- Manual: `trade-researcher --dashboard`, confirm the newest run's list does not scroll sideways, open a ticker, and use each jump.

## Open questions

---

## How it works

`html_report.render` still writes one `report.html`. The landing table is seven columns from `summary_rows` order. The why cell is `card.headline`, escaped, and clamped with CSS. The card's sticky bar scrolls to `{ticker}-decision`, `{ticker}-evidence`, `{ticker}-chatter`, and `{ticker}-price` without changing the location hash, because a hash that is not a ticker id returns to the board. The three horizon dollar targets use `_horizon_target` and sit under the price heading. The dashboard shell is unchanged and iframes that file.

## Tests

- R1, R5 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R2 → `tests/test_outlook.py::test_landing_price_and_today_are_em_dashes_when_missing`
- R3, R4 → `tests/test_outlook.py::test_landing_why_is_the_headline_and_escapes_markup`, `tests/test_outlook.py::test_landing_why_is_an_em_dash_when_the_headline_is_empty`
- R6, R7 → `tests/test_outlook.py::test_card_shows_horizon_targets_and_unique_jumps`
- R8 → `tests/test_outlook.py::test_a_source_with_no_data_has_no_direction`
- R9 → `tests/test_dashboard.py::test_dashboard_page_embeds_latest_and_lists_others`
- R10 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`

## History

- 2026-10-08 · `.cursor/plans/archive/dashboard-layout.md` · dashboard-layout
- 2026-11-24 · Landing row / board pick opens full card (not judgment-first); Judgment sticky removed; embed Board/Prev/Next route to parent desk · Plan: `.cursor/plans/archive/full-brief-card.md`
