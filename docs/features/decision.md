# Feature: Decision

- Status: built
- Risk: high
- Key files: `trade_researcher/desk/decision.py`, `trade_researcher/desk/schemas.py`, `trade_researcher/desk/hype.py`, `trade_researcher/dataflows/sources/flow.py`

The weights and haircuts below are the as-built rules. An older copy is kept at `docs/archive/DESK_SPEC.md`.

## Problem and goal

The judge can write a story. The number a person might act on has to be reproducible. This feature turns scenarios, the sentiment board, and the stock's own history into a raw chance, a usable chance, a bias, and an action.

## Requirements

As-built.

- R1. When a two-week chance is computed, the app shall start from how often this stock rose over the next 10 sessions after similar weeks, then move that prior for the board and the judge's near-term read, and hold the result between 25% and 80%.
- R2. When bias is directional, the app shall score three equal gates: chance at least 60 up or at most 40 down, evidence at least 50, and at least two sources agreeing. 3/3 is Setup, 2/3 is Wait, 0–1/3 is No edge.
- R3. When quality is weak, the app shall pull the raw chance toward 50%, stopping at 50%, to produce the usable chance. Pump-risk hype and a Massive tape that fights the lean increase that haircut. Tape support can shave at most 2 points off it.
- R4. When hype is pump risk, the app shall mark the action Crowded and shall not flip the bias or change the raw chance.
- R5. When the ~2 week, ~2 month, and ~6 month chances are shown, the app shall use the same board-plus-judge blend, and the 10-session row shall equal the decision's raw chance.
- R6. When a chance is shown, the app shall include a plain recipe: history, then the sources nudge, then the desk's near-term read, then the final percent.
- R7. When Reddit has hot-post hits and no `posts` count, the board shall still count those hits as loudness, not as a direction.
- R8. When Street data is present, the app shall copy the consensus, the target, and related links onto the decision.
- R9. When scenarios do not sum to 100, the app shall scale them before deriving the expected move.
- R10. When there are no scenarios, the derived figures shall be empty.
- R11. When Massive provides a story list and a move is on (the 5-day return is at least 3% in absolute value, or a last big move is set), the News row shall vote only from titles that name the company, fall within 7 days, and whose tone matches that move. If none qualify, the row shall stay at strength 0 and shall not vote. The stored net tone stays on the wire metrics. When there is no story list, the News row shall use the stored net tone. When Massive has no articles and Yahoo has headlines, the News row shall stay on the board at strength 0 and shall not invent a direction.

Board weights, renormalized over sources that have data: News 0.18, option bets 0.18, insiders 0.14, price trend 0.14, statements 0.12, short sellers 0.09, StockTwits 0.09, consumers 0.08, Street 0.08. Reddit, X, ApeWisdom, and YouTube weigh 0 (loudness only). A source with data and strength 0 still dilutes the average. Yahoo headlines are that case: looked, no scored tone.

Usable-chance haircuts: gates 2/3 −6, 1/3 −10, 0/3 −14, flat or no gates −8; evidence under 30 −12, under 50 −8, under 70 −3; Pump −10; Peaking −4; tape fight −8. Cap the applied haircut at the distance from 50%. Clip 25–80.

Horizons: ~2 weeks = 10 sessions, ~2 months = 42, ~6 months = 126. If this stock has no similar-week history, the prior falls back to 54%.

## Out of scope

- Letting hype, evidence, or the Massive tape change the raw chance. They change the usable chance and the action only.
- A separate product surface for Trump posts. Those are Statements on the board, weight 0.12.

## Experience

The report card leads with setup `(n/3)`, the gate checklist, usable chance, raw chance, conviction, and both recipes. Ranking uses usable extremity plus conviction.

## Data and interfaces

`decide()` reads the dossier, the judge call, derived scenario figures, an evidence score, and the optional watch verification. It returns a `Decision`. Base rates come from `flow.similar_weeks` for horizons `(2, 5, 10, 21, 42, 126)`.

## Security

No new secrets. The decision is derived from data already collected.

## Verification

Unit tests in `tests/test_outlook.py`, `tests/test_hype.py`, `tests/test_street.py`, and `tests/test_catalyst.py`.

## Open questions

## How it works

`two_week_chance` is `logit(prior) + sentiment/100 + 0.5 * (logit(judge_up) - logit(50))`, clipped. `classify_bias` compares the ~2 week and ~2 month leans. `classify_action` scores the gates, forces Wait when the horizons fight, forces No edge when both are a coin flip, and appends Crowded for pump-risk hype. `usable_chance` applies the haircuts.

## Tests

- R1 → `tests/test_outlook.py::test_the_two_week_chance_starts_at_the_base_rate_and_moves_with_evidence`
- R2 → `tests/test_outlook.py::test_setups_need_odds_evidence_and_agreeing_sources`
- R3 → `tests/test_outlook.py::test_usable_chance_haircuts_raw_toward_a_coin_flip`, `tests/test_outlook.py::test_usable_chance_stops_at_neutral_from_both_directions`, `tests/test_outlook.py::test_oversized_haircuts_do_not_inflate_board_rank`
- R4 → `tests/test_hype.py::test_decide_keeps_catalyst_setup_and_adds_hype_plus_horizons`, `tests/test_hype.py::test_hype_phases_and_verdicts`
- R5 → `tests/test_hype.py::test_horizon_chance_matches_two_week_blend`
- R6 → `tests/test_street.py::test_chance_recipe_shows_prior_board_judge`
- R7 → `tests/test_street.py::test_reddit_board_uses_hot_posts_when_posts_missing`
- R8 → `tests/test_street.py::test_decide_copies_street_related_threads`
- R9 → `tests/test_catalyst.py::test_derive_scales_probabilities_that_do_not_sum_to_100`
- R10 → `tests/test_catalyst.py::test_derive_without_scenarios_is_empty`
- R11 → `tests/test_outlook.py::test_yahoo_headlines_hold_the_news_row_when_massive_has_no_tone`, `tests/test_outlook.py::test_the_board_reads_each_source_in_words`, `tests/test_honest_brief.py::test_mismatched_articles_do_not_explain_or_vote`, `tests/test_honest_brief.py::test_matching_article_or_filing_can_explain`, `tests/test_honest_brief.py::test_missing_story_list_keeps_the_stored_tone`

## History

- 2026-11-21 · honest brief · When a story list is present, News votes only from titles about this company that match the move. A missing or empty list still uses the stored net tone, and Yahoo still holds the row when Massive has no articles.
- 2026-10-08 · onboarding · as-built. News row uses Massive tone when present, and Yahoo headlines at strength 0 when Massive has no articles.
