# Readable run folder names

## Goal

A saved run’s folder should read as a date and the stock, so the reports directory is understandable in a file listing. Example: `November 21, 2026 NVDA 7.23.36 PM` instead of `2026-11-21_192336`.

## Done when

- `run_folder_name` builds `November 21, 2026 NVDA 7.23.36 PM` (date, then tickers in rank order, then the Denver clock with seconds).
- `write_reports` creates that folder, and a same-minute collision adds seconds.
- An unsafe ticker is left out of the name.
- The dashboard still lists legacy `YYYY-MM-DD_HHMMSS` folders and the new names, newest by the real clock, and URL-encodes the new id.
- A `/run/` path that leaves the reports root is still rejected, including a human-named run.
- Newest-desk lookup orders by the parsed clock, so a December name is not treated as newer than a later `2026-12-15_…` folder.

## Design

None: the folder name is the run id. Legacy ids stay valid. The new id is a fixed month name, a calendar date, safe ticker tokens, and a 12-hour clock — not free text.

## Security

The run id is a path segment and a query value (`docs/security.md` category 5). Threat: a looser id lets `/run/…` escape the reports root, or a ticker in the name becomes `..`. Mitigation: generate tickers only through `safe_ticker_component`; accept a folder only when it matches the legacy pattern or the human pattern (month, real calendar date, ticker tokens, clock). `..` segments are still dropped, and the resolved path must stay under the reports root. Query and `/run/` links percent-encode the id.

## Tasks

- [x] Write failing tests for the folder name, listing, path rejection, and newest-run order. Check: `pytest tests/test_run_folder_name.py tests/test_dashboard.py tests/security/test_boundaries.py -q` fails on the new assertions.
- [x] Implement the name, teach the dashboard and newest-run lookup to parse both forms, and encode links. Check: the same pytest command passes, then `pytest` and `ruff check .`.

## Docs to update

`docs/features/report.md` (folder name), `docs/security.md` (run-id allowlist).

## Notes

The clock includes seconds. Two runs in the same minute with different stocks would otherwise share a stamp and sort by folder name.
