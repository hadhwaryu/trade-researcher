# Backlog

What's left to do. Start an item with Plan mode; /ship removes it when its PR is ready.
Tags: bug · gap · debt · security · refactor · ops. Priority: P1 (next) → P3 (someday).

| Pri | Tag | Item | Where | Notes |
|---|---|---|---|---|
| P3 | verify | Legacy desk.json without chance_usable/chance_raw may show usable and raw as the same % from usable text | desk_home._chance_pair | Re-run desk or migrate payloads if old runs matter. |
| P2 | gap | Telegram auto-send after scan / Actions; inbound bot commands | `desk/telegram.py`, remote-desk | Day-one is on-demand Send from the Telegram tab only. Spec out of scope. |
| P3 | gap | Full-card scroll-spy only watches Decision, Evidence, Chatter, and Price, so Street and the Massive rail keep the previous chapter lit | `desk/html_report.py` `chapterSpy` | Accepted at ship of report-story-visual. Clicks still jump. |
| P3 | ops | Cloudflare Worker **board** parked — do not extend UI; do not delete `worker/` or Actions produce unless explicitly asked | `worker/`, `docs/features/remote-desk-board.md` | Local desk is primary. See `docs/features/local-desk-first.md`. |
| P3 | gap | Desk detail Massive block is compact cues, not the full wire-and-tape rail HTML | `desk/desk_home.py` `render_detail` | Spec R5 says “wire-and-tape block”; v1 ships tone/shorts/peers + story/deal lists. Full card still has the rail. |
| P2 | gap | Characterization test: `trade-researcher --date` rejects a future date and a non-date | `cli.py` | CLI checks exist. No test calls them. |
| P2 | gap | Characterization test: `--every` overrides the 5-minute and 30-minute watch intervals | `cli.py`, `watch/loop.py` | `docs/features/scan-and-watch.md` R10 states the override. `test_market_hours_set_the_interval` checks 5 and 30 only. |
| P2 | refactor | Characterization tests, then split `html_report.py` into card, Massive rail, and page shell | `desk/html_report.py` | Same HTML. Locked by `tests/test_outlook.py` and `tests/test_catalyst_massive.py`. |
| P3 | refactor | Split `decision.py` into the sentiment board and the chance/gates math | `desk/decision.py` | Numbers stay put. Locked by `tests/test_outlook.py` and `tests/test_street.py`. |
| P3 | refactor | Fetch Reddit RSS with `requests` instead of `urlopen` | `dataflows/vendors/reddit.py` | URL stays `https://www.reddit.com`. Tests patch `urlopen` today. |
| P3 | debt | `docs/architecture.md` still has the older step 5 paragraph above the current one | `docs/architecture.md` | Left in place when the package was renamed. Delete the older paragraph in a docs cleanup. |
| P2 | security | pip-audit: upgrade `certifi`, `filelock`, `soupsieve` (known CVEs in current resolve) | deps | Separate dependency PR; do not mix into feature ships. |
| P3 | gap | Overlapping `--slot` while a long scan is still running can append `missed` before `ran` (no file lock) | `desk/schedule.py` `run_due` | Idempotency only after a row exists. Atomic check+scan or prefer-`ran` if that race shows up in practice. |

## Tool notes
How the AI tools behaved (surprised, failed, impressed). /ship asks once per change. Becomes rules, habits, and product opinions.

| Date | Plan | What happened | Takeaway |
|---|---|---|---|
| 2026-11-22 | multi-stock-report | Bugbot caught that the per-ticker page reused the chart and its "hover" legend without the chart script. | A standalone page that reuses a card also has to reuse the script that card's copy promises. |
| 2026-10-08 | onboarding | README odds wording and leftover key-prompt comments were aligned to the code. The News row now keeps Yahoo headlines at strength 0 when Massive has no articles, so that weight still dilutes. | Yahoo has no sentiment score, so it must not invent a direction. |
