# Plan: source-resilience

Status: done


## Goal

Stop wasting retries on Reddit’s permanent public-RSS 404, surface a clear “set free Reddit API keys” gap, and harden Yahoo Street with the same `yf_retry` path prices/news already use so crumb/rate flakes do not blank the Street row.

## Done when

- A mocked Reddit hot RSS **404** does not sleep/retry; the Feed / `--check` detail says public RSS is retired and points at `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` (free script app).
- A mocked Reddit hot RSS **429** still backs off once (existing behavior preserved).
- `street.fetch` goes through `yf_retry`; a transient Yahoo failure becomes `available: False` with a short note, not an uncaught raise; existing Street happy-path tests still pass.
- `trade-researcher --check` includes a **Street / analyst (Yahoo)** row.
- `pytest` green for the touched tests; no new deps; secrets never appear in notes.

## Design

None: single-component change per task (social RSS, street wrapper, health probe). No new data shapes. Reddit OAuth path already works when free script-app keys are set — this plan does not change token exchange; it only stops treating dead keyless RSS as retryable.

```mermaid
flowchart TD
  fetch[fetch_reddit] --> api{REDDIT_* keys?}
  api -->|yes| oauth[OAuth search / hot]
  api -->|no| rss[_hot_via_rss]
  rss -->|404| gap[gap: RSS retired set keys]
  rss -->|429| once[one Retry-After then fail]
  rss -->|200| hot[filter hot posts]
  street[street.fetch] --> yf[yf_retry around Ticker.info / upgrades]
```

## Security

| Item | Threat | Mitigation | docs/security.md |
|---|---|---|---|
| Gap / check detail strings that mention Reddit or Yahoo errors | Secret or URL leak in logs/HTML | Keep using status-only / short notes; never echo tokens; keys stay env-only | Secrets table already lists `REDDIT_*`; no new secrets |
| Street still uses yfinance vendor text in reports | XSS if notes hit HTML | Existing escape on gap/note paths; do not add raw vendor HTML | Injection / vendor text |

## Tasks

- [x] **1. Failing tests: Reddit hot RSS 404 is dead, not retried**  
  Add tests (extend `tests/test_catalyst_keyed_sources.py` or a focused social test) that mock `requests.get` returning 404 for `_HOT_RSS` and assert: no second call / no sleep, `reddit_hot_posts()` / `_hot_via_rss` returns `None`, and `fetch_reddit` note (or check detail) mentions retired public RSS and the free API key env names. Keep a 429-once-retry characterization so we do not regress.  
  **Check:** `pytest tests/test_catalyst_keyed_sources.py -q` (or the new focused file) — fails on missing behavior.

- [x] **2. Implement Reddit 404 dead-path**  
  In `trade_researcher/dataflows/sources/social.py` `_hot_via_rss`: on 404, log once and return `None` without Retry-After sleep; update the Feed / check wording so keyless failure is not only “rate-limited”. Optionally align `vendors/reddit.py` search RSS the same way for 404 (no retry on 404; keep 429 once). Do not invent Reddit posts from ApeWisdom.  
  **Check:** same pytest as task 1 — passes.

- [x] **3. Failing tests: Street uses `yf_retry`**  
  Extend `tests/test_street.py`: assert `street.fetch` calls through `yf_retry` (or that a raised `VendorUnavailableError` / empty Yahoo answer becomes `available: False` with a note, without raising). Happy path remains green.  
  **Check:** `pytest tests/test_street.py -q` — fails until implement.

- [x] **4. Implement Street `yf_retry`** ⚠-adjacent (Yahoo vendor)  
  Wrap Yahoo reads in `street.fetch` with `yf_retry` from `vendors/yahoo/common.py` (fresh Ticker per attempt as that helper expects). Map failure / empty to the existing `available: False` dict shape.  
  **Check:** `pytest tests/test_street.py -q` — passes.

- [x] **5. Failing tests + health Street row** [parallel with docs if files disjoint]  
  Add a unit test around `desk/health.py` (mock `street.fetch`) that `run_checks` includes a Street source ok/failed from `available`. Improve Reddit keyless check detail when the failure is the dead-RSS path (reuse the clearer note from task 2).  
  **Check:** focused health/street check test — fails then passes after implement in `desk/health.py`.

- [x] **6. Docs**  
  Short note in `docs/operations.md` (Health / When it breaks): Reddit public RSS is retired; free script app keys restore Reddit. Mention Street is part of `--check`. No architecture rewrite.  
  **Check:** docs mention RSS retired + `REDDIT_CLIENT_*`; `ruff check` on touched Python files.
## Docs to update

- `docs/operations.md` — Reddit RSS dead; free keys; Street in `--check`
- `docs/architecture.md` — only if External services row needs “keyless Reddit RSS” corrected (yes: keyless Reddit is no longer viable)
- `docs/security.md` — None unless wording implies RSS still works without keys
- `AGENTS.md` — None
- Feature spec — None (Update, not Feature)

## Notes

Empty.
