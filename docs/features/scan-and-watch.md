# Feature: Scan and watch

- Status: built
- Risk: medium
- Key files: `trade_researcher/cli.py`, `trade_researcher/watch/loop.py`, `trade_researcher/watch/triggers.py`, `trade_researcher/watch/verify.py`, `trade_researcher/watch/consumer.py`

## Problem and goal

Naming tickers by hand misses what just started moving. A scan, and the continuous watch loop, fetch what is in play, cross-check it, and send only the names that still look early through the full desk.

## Requirements

As-built.

- R1. When a company publishes its own release, the app shall treat that as a trigger. Someone else's release merely tagged with the ticker shall not.
- R2. When a notice is from a law firm or is a calendar item, the app shall skip it.
- R3. When two publishers cover a story, the app shall keep it. A roundup shall not count as that story.
- R4. When the SEC live feed has a market-moving item from a listed filer, the app shall keep it. SPACs are skipped.
- R5. When a Truth Social post names tickers, the app shall emit triggers for those tickers. A political post with none shall emit nothing.
- R6. When cross-checking a find, the app shall label it `EARLY`, `CONFIRMED`, `PRICED_IN`, `UNEXPLAINED_MOVE`, `RUMOR`, `NO_PRICE`, or `NOISE`.
- R7. When a find is a real setup, or a rumor with unusual options premium, the app shall be willing to start a full desk run.
- R8. When triaging a scan, the app shall send the best real setups deep and shall say why the rest were not, including names under $5 a share.
- R9. When a consumer find has nothing in the news or the price yet, the app shall still allow a deep run.
- R10. When the clock is inside US market hours, the watch interval shall be 5 minutes; outside, 30. `--every` overrides both.
- R11. When several detectors name the same ticker, the app shall check that ticker before a busy single-source feed, shall cap how many it checks, and shall honour the cooldown.
- R12. When judging volume, the app shall compare it with what normally trades by that time of day.

Watch mode writes every verdict to `~/.trade-researcher/reports/watch/<date>/alerts.md` and `alerts.jsonl`. `EARLY`, `CONFIRMED`, `UNEXPLAINED_MOVE`, and a `RUMOR` with whale options start a background desk run, at most `--max-runs` (default 10) an hour. A ticker is checked at most once every 3 hours. Those rate limits are not covered by a test yet.

## Out of scope

- The contents of the full desk run. That is `docs/features/desk-run.md`.
- Hosting the loop on a server. It runs in the terminal that started it.

## Experience

`trade-researcher` with no tickers is one scan. `trade-researcher --watch` repeats until stopped. `trade-researcher --watch --once` does one pass and waits for its desk runs. The triage table lists ticker, price, today's move, what it is, who flagged it, the evidence, and whether it goes deep. Names that do not qualify show under Also checked.

Detectors: StockTwits trending, Reddit hot posts, Massive movers and news, the SEC 8-K feed, Trump posts via the trumpstruth.org archive, followed X accounts (`~/.trade-researcher/x_accounts.json` when `X_BEARER_TOKEN` is set), App Store climbers, and Wikipedia pages read about 3× their usual.

## Data and interfaces

`Watch.scan` returns triaged verifications plus a count of sub-$5 names left out. `--top` (alias `--deep`, default 5) caps how many full analyses a scan starts. See `docs/features/auto-scan-top-n.md`.

## Security

Posts and headlines are untrusted text. The quick model reads Trump posts only to extract tickers. X credentials stay in the bearer header.

## Verification

`tests/test_watch.py` and `tests/test_consumer_triggers.py`.

## Open questions

## How it works

`detect` gathers triggers. `pick` orders new tickers, applies the cooldown, and caps the batch. `verify` checks social, news, filings, price, options, and float. `triage` marks who gets a deep run. Qualifying names call the same `run_batch` as a manual desk run.

## Tests

- R1 → `tests/test_watch.py::test_a_company_press_release_is_a_trigger`, `tests/test_watch.py::test_someone_elses_release_tagged_to_a_ticker_is_not`
- R2 → `tests/test_watch.py::test_law_firm_notices_and_calendar_notices_are_skipped`
- R3 → `tests/test_watch.py::test_two_publishers_make_a_story_and_a_roundup_does_not`
- R4 → `tests/test_watch.py::test_sec_feed_keeps_market_moving_items_of_listed_filers`
- R5 → `tests/test_watch.py::test_a_post_becomes_triggers_for_the_tickers_it_concerns`, `tests/test_watch.py::test_a_political_post_gives_nothing`
- R6 → `tests/test_watch.py::test_verdicts`
- R7 → `tests/test_watch.py::test_desk_runs_go_to_real_setups_and_whale_backed_rumors`
- R8 → `tests/test_watch.py::test_triage_sends_the_best_real_setups_deep_and_says_why_the_rest_are_not`
- R9 → `tests/test_consumer_triggers.py::test_a_consumer_find_with_nothing_hard_behind_it_is_worth_a_deep_run`
- R10 → `tests/test_watch.py::test_market_hours_set_the_interval`
- R11 → `tests/test_watch.py::test_pick_puts_multi_source_first_caps_a_busy_feed_and_honours_cooldown`
- R12 → `tests/test_watch.py::test_volume_is_judged_against_the_time_of_day`

## History

- 2026-10-08 · onboarding · as-built
