# Feature: Judgment

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`

## Problem and goal

The go or no answer is already computed, and it is buried under the rest of the ticker card. This screen leads with that answer, the three checks that produced it, what to expect, and the about-two-week target, so a person can judge a name without reading every number. The full card stays one click away. Chance, bias, and action stay the numbers the run already computed.

## Requirements

- R1. When a ticker's action is Setup, the judgment screen shall say Go.
- R2. When a ticker's action is Wait, Crowded, or No edge, the judgment screen shall say No.
- R3. When the judgment screen is shown, it shall show the usable chance (`usable_text`) beside Go or No, and shall not compute a new score.
- R4. When tradability gates exist, the judgment screen shall show Chance, Evidence, and Sources, each with its existing pass or fail mark, and shall not add another check.
- R5. When the bias is Flat and there are no gates, the judgment screen shall say No and shall not invent gates.
- R6. When the judgment screen is shown, it shall show the existing headline as what to expect, and the about-two-week target, and shall not show the ~2 month or ~6 month targets on that screen.
- R7. When the headline is empty, the expectation shall be an em dash. When the headline contains markup, the judgment screen shall escape it.
- R8. When the about-two-week target is missing, that cell shall be an em dash.
- R9. When the report opens, the landing list shall stay the seven columns in the existing order: rank, ticker, price, today's move, decision, usable chance, and why.
- R10. When a landing row is chosen, the app shall show that ticker's judgment screen, and shall not open the full card until the reader asks for it.
- R11. When the reader asks for the full card, the app shall show the existing card, including the ~2 month and ~6 month targets.

## Out of scope

- Recomputing chance, bias, or action, or adding a score.
- Showing the ~2 month or ~6 month targets on the judgment screen. They stay on the full card.
- Orders, a theme change, or removing Street, chatter, evidence, the timeline, or the price chart.
- Allowlisting link schemes (`javascript:` stays on the backlog).

## Experience

Open the dashboard. The newest run still opens on the seven-column list. Click a row. The judgment screen says Go or No, the usable chance, the three gates when they exist, the headline, and the about-two-week target. A control on that screen opens the full card. Board, Previous, and Next still move between tickers. A Flat name says No and lists no gates.

## Data and interfaces

No new stored fields, files, or env vars for judgment. `html_report.render` adds the judgment screen in front of the existing card. The dashboard home is the desk board when `desk.json` exists (`docs/features/desk-home.md`); the full card (including judgment) is still in `/run/<id>/report.html`. Go and No are labels for the existing action. The about-two-week target is the decision's existing target.

## Security

The expectation line is model text (the headline). Threat: markup in that line becomes HTML. Mitigation: escape it, same as the landing why (R7). `docs/security.md` category 5 (injection). No new input, secret, or external write. Chance, bias, and action still come from code (category 8). The dashboard stays on `127.0.0.1` (category 9, unchanged).

## Verification

- R1, R2, R3 → a Setup ticker says Go and a Wait ticker says No, each with `usable_text`, in `tests/test_outlook.py`.
- R4, R5 → the three gate names and marks when gates exist; a Flat ticker has no invented gates.
- R6, R7, R8 → the headline and the about-two-week target are on the judgment screen; `~2m` and `~6m` are not; an empty headline and a missing target are em dashes; a `<b>` in the headline is escaped.
- R9 → the existing landing-column assertions in `test_the_report_page_tells_the_story_card_by_card` still pass.
- R10, R11 → choosing a row lands on the judgment screen, and a control still reaches the full card.
- Manual: refresh `http://127.0.0.1:8787/trade-researcher`, open MO (Go) and a Wait name (No), and confirm the two-week target is the only horizon until the full card is opened.

## Open questions

---
<!-- Filled by /ship once built. -->

## How it works

`html_report._judgment_html` writes Go when `Decision.action` is Setup and No otherwise, plus `usable_text()`, the existing gates, the escaped headline, and `target_text()`. The rest of the card is wrapped in `.full`, hidden until the Full card button adds `show-full`. Previous and Next clear that class, so each ticker opens on the judgment. The ticker hash is unchanged. The dashboard still iframes `report.html`.

## Tests

- R1, R2, R3 → `tests/test_outlook.py::test_judgment_says_go_only_for_setup`
- R4, R5 → `tests/test_outlook.py::test_judgment_lists_the_three_gates_or_none`
- R6, R7, R8 → `tests/test_outlook.py::test_judgment_expects_the_headline_and_two_week_target`
- R9 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R10, R11 → `tests/test_outlook.py::test_row_opens_judgment_before_the_full_card`

## History

- 2026-10-09 · `.cursor/plans/archive/judgment-screen.md` · judgment-page
