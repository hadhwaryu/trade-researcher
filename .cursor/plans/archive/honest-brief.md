# Honest brief

## Goal

Make the brief claim only what the dossier supports. An article counts as the explanation of a move, and as a News vote, only when it is about this stock and agrees with the move. The setup line shows the scenario math that is already computed. Insider sales, the hype sentence, and a failed general-news feed are dated in the brief. The chance formula, gate thresholds, and usable haircuts stay as in `docs/features/decision.md`.

## Done when

- A down move whose articles are off-subject or positive scores 0 on "An explanation found" and the News row does not vote up. Test: `tests/test_honest_brief.py::test_mismatched_articles_do_not_explain_or_vote`.
- An on-subject article whose tone matches the 5-day move, or a company filing or own release, still scores the explanation, and a matching article can vote News. Test: `tests/test_honest_brief.py::test_matching_article_or_filing_can_explain`.
- The same prior, the same qualifying board, and the same judge still produce the same raw chance. Test: `tests/test_outlook.py::test_the_two_week_chance_starts_at_the_base_rate_and_moves_with_evidence` plus `tests/test_honest_brief.py::test_chance_formula_unchanged_when_articles_qualify`.
- The HTML decision box and the markdown DECISION section show scenario percent up, percent down, and the expected move next to the setup, and setup / raw chance / bias / action stay put. Test: `tests/test_honest_brief.py::test_decision_line_shows_scenario_math`.
- The insider line includes the sale date window and the price range when the rows have them. Direction and strength stay on the dollar rule. Test: `tests/test_honest_brief.py::test_insider_line_dates_the_sales`.
- A Thin hype or No hype verdict does not say "hype likely still building." Test: `tests/test_honest_brief.py::test_thin_hype_does_not_say_building`.
- When the general news block is unavailable, the brief says that feed is a gap beside the news claim. Test: `tests/test_honest_brief.py::test_news_gap_is_in_the_brief`.
- A markup-bearing headline or gap note in the decision box stays escaped. Test: `tests/test_honest_brief.py::test_decision_box_escapes_vendor_text`.

## Design

Two options.

**A. Filter inside the Massive fetch.** Recompute `net_tone` so the stored metric is already the qualifying subset. The wire rail, hype sample, and flags would lose the raw feed, and a later reader could not see that comparison pieces arrived.

**B. Qualify at the desk. Recommended.** Leave stored `net_tone`, stories, and the wire rail raw. One helper decides which stories count. Evidence and the News reading use it. The call cannot treat a non-qualifying article as the cause or as a For. The raw list stays visible further down the card.

Qualifying fewer articles can change the News direction and the evidence score, and therefore the action, because those are inputs to the existing gates. This plan does not edit `two_week_chance`, the weights, the gate cutoffs, or the usable-haircut table.

```mermaid
flowchart LR
  Feed[Massive stories and Yahoo news stay raw]
  Feed --> Qualify[qualify: subject and move]
  Filing[Filing or own release]
  Qualify --> Evidence[explanation points]
  Qualify --> News[News row direction]
  Filing --> Evidence
  Evidence --> Decide[decide unchanged formula]
  News --> Decide
  Scenarios[derived scenario percents]
  Decide --> Line[setup line plus scenario math]
  Scenarios --> Line
```

Rules for the helper:

- A move exists when `abs(ret_5d_pct) >= 3` or `last_big_move_pct` is set. Its sign is `ret_5d_pct` when that absolute value is at least 3, otherwise `last_big_move_pct`.
- An article qualifies when the title names the company (`names_company`), its date is within 7 calendar days of `as_of`, and its tone is positive or negative in that same sign. Neutral and unrated do not qualify. Off-subject titles never qualify, even when Massive tagged the ticker.
- A company filing or own release (the existing primary-source points) still counts as an explanation without a tone match.
- When a move exists and no article qualifies, the News row stays on the board at strength 0: it dilutes, it does not vote, and the detail says the articles do not match the move. Raw `net_tone` is unchanged on the wire metrics.
- When no move exists, the News row keeps today's tone rule, but only over titles that name the company.

## Security

New rendered strings: the scenario line (numbers and the existing rating phrase), the insider window (dates and parsed prices), and the news-gap sentence (the block note is vendor text). Threat: vendor text in HTML, category 5 in `docs/security.md`. Mitigation: the decision box keeps using `escape`. A failed price parse omits the price. No new secret, input, or network call.

## Tasks

1. [x] Write failing tests for mismatched vs matching articles (`test_mismatched_articles_do_not_explain_or_vote`, `test_matching_article_or_filing_can_explain`, `test_chance_formula_unchanged_when_articles_qualify`).
   Check: `pytest tests/test_honest_brief.py::test_mismatched_articles_do_not_explain_or_vote tests/test_honest_brief.py::test_matching_article_or_filing_can_explain tests/test_honest_brief.py::test_chance_formula_unchanged_when_articles_qualify` fails because any outlet still scores an explanation and raw `net_tone` still votes.

2. [x] Implement the qualifier and use it for the price-move explanation item and the News row. ⚠ `catalyst_desk/desk/decision.py` (News direction and detail only). Also `catalyst_desk/desk/outlook.py`.
   Check: the three tests from task 1 pass, and `pytest tests/test_outlook.py::test_the_two_week_chance_starts_at_the_base_rate_and_moves_with_evidence tests/test_outlook.py::test_yahoo_headlines_hold_the_news_row_when_massive_has_no_tone` passes.

3. [x] Write a failing test that the HTML decision box and the markdown DECISION section include percent up, percent down, and the expected move beside the setup, with setup and raw chance unchanged (`test_decision_line_shows_scenario_math`, `test_decision_box_escapes_vendor_text`).
   Check: `pytest tests/test_honest_brief.py::test_decision_line_shows_scenario_math tests/test_honest_brief.py::test_decision_box_escapes_vendor_text` fails because those figures stay only under the later scenario section.

4. [x] Show `card.odds` and `card.rating` in `decision_box`, and the same sentence in the markdown DECISION section in `outlook.py`. Do not recompute the percents.
   Check: the task 3 tests pass.

5. [x] Write failing tests for the dated facts (`test_insider_line_dates_the_sales`, `test_thin_hype_does_not_say_building`, `test_news_gap_is_in_the_brief`).
   Check: `pytest tests/test_honest_brief.py::test_insider_line_dates_the_sales tests/test_honest_brief.py::test_thin_hype_does_not_say_building tests/test_honest_brief.py::test_news_gap_is_in_the_brief` fails on the current "sales, no buys" line, the building sentence, and a gap that appears only under Data gaps.

6. [x] Add sale start, sale end, and parsed price low/high on the insider block when the rows contain them. Put that window on the insider detail string without changing direction or strength. ⚠ `catalyst_desk/desk/decision.py` (detail string and `_hype_outlook` only). When the verdict is Thin hype or No hype, the horizon sentence does not say the hype is building. When the general news block is unavailable, the brief says so next to the news claim.
   Check: the task 5 tests pass.

## Docs to update

`docs/features/decision.md` (R11: the News vote uses qualifying articles when a move exists; raw `net_tone` stays on the wire). `docs/architecture.md` (one decision-log line). `docs/security.md` (add the new escape test to the vendor-text row).

## Notes

A Massive block with no story list, or an empty one, still uses the stored net tone, so older fixtures keep R11 and a zero-article Massive block still leaves room for Yahoo headlines. Live fetches store `stories`, and those are the ones the qualifier judges. Ship review: do not rebuild that list from timeline tones.
