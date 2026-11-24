# Feature: Track record

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/track.py`, `trade_researcher/cli.py`

## Problem and goal

A call is only useful if someone can see, later, whether price went the way it leaned. Every run appends the call. `trade-researcher --review` scores those calls against later sessions.

## Requirements

As-built.

- R1. When a call is saved and later prices exist, the app shall score it about two weeks later (10 sessions).
- R2. When several calls for the same ticker share a day, the app shall score the last one only.
- R3. When nothing has been saved, the review shall say so.
- R4. When metrics contain numpy numbers, the app shall still write the call as JSON.
- R5. When a new report is built, the app shall score up to three prior days of calls for those tickers.
- R6. When price history covers them, the review shall score the 2-session, 10-session, and 42-session horizons.

`trade-researcher --review` prints hit rate by decision, hype verdict, and phase, plus calibration per horizon. The report page and each scan show a short summary of the same record. Calls live in `<results_dir>/track/calls.jsonl`.

## Out of scope

- Automatic trading or order routing.
- Changing a past call after the fact.

## Experience

`trade-researcher --review` reads the JSONL file and the price history, then prints the scorecard. A scan prints one summary line and points at `--review` for the detail.

## Data and interfaces

`track.record` appends. `track.review` takes a price function so tests can pass a frame instead of the network. `track.lookback` is what a new report uses for the same tickers.

## Security

The file is local. It stores tickers, dates, and the decision. It does not store API keys.

## Verification

`tests/test_track.py`.

## Open questions

## How it works

Each saved row keeps the decision, the hype verdict and phase, and the chance at each horizon. Review walks later bars at 2, 10, and 42 sessions and marks whether the lean matched the move.

## Tests

- R1 → `tests/test_track.py::test_calls_are_scored_two_weeks_later`
- R2 → `tests/test_track.py::test_the_last_call_of_the_day_counts_once`
- R3 → `tests/test_track.py::test_nothing_saved_says_so`
- R4 → `tests/test_track.py::test_numpy_numbers_from_the_metrics_are_saved`
- R5 → `tests/test_track.py::test_lookback_scores_recent_prior_calls`, `tests/test_track.py::test_lookback_caps_at_three_prior_days`
- R6 → `tests/test_track.py::test_review_scores_each_horizon_when_bars_exist`

## History

- 2026-10-08 · onboarding · as-built
