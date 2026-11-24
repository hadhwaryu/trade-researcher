# Feature: Desk run

- Status: built
- Risk: high
- Key files: `trade_researcher/cli.py`, `trade_researcher/desk/signals.py`, `trade_researcher/desk/runner.py`, `trade_researcher/desk/agents.py`, `trade_researcher/dataflows/sources/`

## Problem and goal

A person names one or more tickers and wants a dossier plus a call, without hand-collecting filings, chatter, and the price. The desk fetches every source in code, scores flags in code, then lets analysts debate what the numbers mean.

## Requirements

As-built.

- R1. When a ticker is analysed, the app shall run the five analysts, then the bull and the bear, then the judge.
- R2. When the judge returns scenarios, the app shall compute the expected move and the probabilities in code, not by asking the model for the final percent.
- R3. When the judge is sampled more than once, the app shall average those samples in code.
- R4. When a model cannot fill the call schema, the app shall keep the free-text answer instead of failing the ticker.
- R5. When a source is unavailable, the app shall raise no flags from it.
- R6. When consumer interest is rising, the finance crowd is quiet, and the stock has not moved, the app shall raise `AWARENESS_GAP`.
- R7. When that same trend is already in the price or the crowd, the app shall mark it priced, not a gap.
- R8. When brand pageviews spike for a single day, the app shall raise a one-day spike and shall not treat it as a multi-day surge.
- R9. When a consumer trend is fading and a report is due, the app shall raise the fading-into-earnings flag.
- R10. When pageviews are too thin to read, the app shall not invent a trend.
- R11. When a named brand's Wikipedia article does not name the company, the app shall drop that brand.
- R12. When `brands.json` names pages for a ticker, the app shall read those pages instead of the Wikidata lookup.
- R13. When Reddit or X keys are missing, the app shall say how to turn those sources on, not report silence.
- R14. When an X request fails, the app shall describe the failure without including the bearer token.
- R15. When Massive is called, the app shall send the API key in a header, not in the URL.

## Out of scope

- Choosing the final chance, bias, or action. That is `docs/features/decision.md`.
- Discovering which tickers to run. That is `docs/features/scan-and-watch.md`.
- Prompting the user for API keys.

## Experience

`trade-researcher NVDA,PLTR` prints the date, the models, which sources are on, a stage line per ticker, then a ranked table and a short blip. `--discover N` adds the N names with the most social momentum right now, and skips discovery on a past `--date`. `--rounds` lengthens the bull/bear debate. One ticker's failure is recorded on that result and does not stop the batch.

## Data and interfaces

`collect()` builds a `Dossier`: social feeds, consumer feeds, and blocks for price, options, short interest, news, earnings, SEC, insiders, Polymarket, profile, revenue, Massive news, short flow, peers, and Street. Brand overrides live in `~/.trade-researcher/brands.json` or `CATALYST_BRANDS_FILE`.

Wikipedia pageviews stand in for search interest. They miss TikTok and in-store demand, and the company's own article also draws investors. The App Store chart is live only; week-over-week rank appears after the desk has saved about a week of charts. Without Reddit keys the desk reads today's hot posts in the trading subreddits, not a week of search. For busy tickers, 120 StockTwits messages may cover only hours, so the day-over-day chatter measure can be blank. Options, short-interest snapshots, discovery, and the peer list are live; a past-dated run leaves them out or says they are today's. A missing source is a gap.

## Security

Ticker strings and vendor payloads are untrusted. Massive and X credentials stay in headers and out of error text (R14, R15). See `docs/security.md` once that doc is filled.

## Verification

Offline tests. Network calls are refused.

## Open questions

## How it works

`cli.run` builds config, optionally discovers tickers, then `run_batch` calls `analyze`. `analyze` calls `collect`, then streams the LangGraph. Five analysts start together. Bull and bear alternate for the configured rounds. The judge writes a structured call. `schemas.consensus` averages samples. `schemas.derive` turns scenarios into the figures the report shows.

## Tests

- R1 → `tests/test_catalyst_graph.py::test_the_graph_runs_analysts_debate_and_judge_in_order`
- R2 → `tests/test_catalyst_graph.py::test_the_code_not_the_model_does_the_arithmetic`, `tests/test_catalyst.py::test_derive_weights_moves_and_discounts_confidence`
- R3 → `tests/test_catalyst_graph.py::test_the_judge_can_answer_more_than_once`, `tests/test_outlook.py::test_consensus_averages_the_runs_and_keeps_the_closest_text`
- R4 → `tests/test_catalyst_graph.py::test_a_model_that_cannot_fill_the_schema_falls_back_to_text`
- R5 → `tests/test_catalyst.py::test_no_flags_on_unavailable_sources`
- R6 → `tests/test_catalyst_consumer.py::test_awareness_gap_when_consumers_turn_and_traders_do_not`
- R7 → `tests/test_catalyst_consumer.py::test_a_trend_already_in_the_price_is_priced_not_a_gap`
- R8 → `tests/test_catalyst_consumer.py::test_a_one_day_spike_is_not_a_surge`
- R9 → `tests/test_catalyst_consumer.py::test_a_fading_trend_into_earnings`
- R10 → `tests/test_catalyst_consumer.py::test_thin_pages_are_not_read_as_a_trend`
- R11 → `tests/test_catalyst_consumer.py::test_a_named_brand_counts_only_when_its_article_names_the_company`
- R12 → `tests/test_catalyst_consumer.py::test_brands_file_overrides_the_lookup`
- R13 → `tests/test_catalyst_keyed_sources.py::test_without_keys_both_sources_say_how_to_turn_them_on`
- R14 → `tests/test_catalyst_keyed_sources.py::test_x_failures_say_what_they_mean_without_the_token`
- R15 → `tests/test_catalyst_massive.py::test_requests_send_the_key_in_a_header_not_the_url`

## History

- 2026-10-08 · onboarding · as-built from the code and tests
