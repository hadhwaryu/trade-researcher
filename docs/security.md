# Security

_Last reviewed: 2026-11-21_

Single-operator tool. Local desk has no accounts. The remote Cloudflare Worker is a private, shared-secret board over published `state` artifacts. The things worth protecting are API keys, reports on disk / on `state`, the dashboard access secret, and the narrative the model writes from untrusted vendor text.

## Assets

- API keys in `.env` (LLM, Massive, Reddit, YouTube, X).
- Saved reports, caches, `watchlist.txt`, and `track/calls.jsonl` under `~/.catalyst-desk` (or `CATALYST_RESULTS_DIR` / `CATALYST_CACHE_DIR` / `CATALYST_WATCHLIST_FILE`).
- The research write-up. Vendor text is untrusted and is shown to the model and, after escaping, in `report.html` and `{TICKER}.html`.
- Saved reports, caches, `watchlist.txt`, and `track/calls.jsonl` under `~/.trade-researcher` (or an existing `~/.catalyst-desk` when the new folder is absent). New runs sit directly under `reports/`. Settings prefer `TRADE_RESEARCHER_RESULTS_DIR`, `TRADE_RESEARCHER_CACHE_DIR`, and `TRADE_RESEARCHER_WATCHLIST_FILE`, and still read the `CATALYST_` names when the new name is unset.
- The research write-up. Vendor text is untrusted and is shown to the model and, after escaping, in `report.html`.

## Secrets inventory

| Secret (env var name) | Used by | Where it's stored | Scope / least privilege | Rotation |
|---|---|---|---|---|
| `DEEPSEEK_API_KEY` | Default analyst and judge models | local `.env` (gitignored) | That provider's account | In the provider console. There is no production environment. |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `AZURE_OPENAI_API_KEY`, `XAI_API_KEY`, `DASHSCOPE_API_KEY`, `DASHSCOPE_CN_API_KEY`, `ZHIPU_API_KEY`, `ZHIPU_CN_API_KEY`, `MINIMAX_API_KEY`, `MINIMAX_CN_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, `MOONSHOT_API_KEY`, `GROQ_API_KEY`, `NVIDIA_API_KEY`, `OPENAI_COMPATIBLE_API_KEY` | Optional LLM providers | local `.env` | That provider | Same |
| `AWS_BEARER_TOKEN_BEDROCK`, `AWS_REGION` | Bedrock, when selected | local `.env` or the AWS credential chain | That AWS account | Same |
| `MASSIVE_API_KEY` or `POLYGON_API_KEY` | Massive news, peers, short data | local `.env` | Market-data plan | Same |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET` | Reddit search | local `.env` | Script app | Same |
| `YOUTUBE_API_KEY` | YouTube search | local `.env` | Data API key | Same |
| `X_BEARER_TOKEN` | X recent search and followed accounts | local `.env` | That X app | Same |
| `SEC_EDGAR_USER_AGENT` | SEC client identification | local `.env` | A name and email, not a credential | Update the string if the contact changes |
| `TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET` or `CATALYST_DASHBOARD_ACCESS_SECRET` | Cloudflare Worker login / Bearer | Cloudflare Worker secrets (and optional local `.env` for docs only) | Operator-only shared secret | The new name wins when both are set. Rotate in Cloudflare; never publish to `state` |
| `TRADE_RESEARCHER_GITHUB_STATE_TOKEN` or `CATALYST_GITHUB_STATE_TOKEN` | Worker Contents API read of `state` | Cloudflare Worker secrets | Contents: Read on this private repo | The new name wins when both are set. Rotate the PAT; never log or render |
| `TELEGRAM_BOT_TOKEN` | Telegram `sendMessage` for desk brief | local `.env` | That bot only | Rotate in BotFather; never log or render |
| `TELEGRAM_CHAT_ID` | Destination chat for desk brief | local `.env` | One private chat / group | Treat as config secret; never render in HTML |

Keys are read from the environment. The CLI does not prompt for them. Actions vendor keys live in GitHub Actions secrets; the Worker holds only the access secret and a read token for `state`.

## Trust boundaries

**Untrusted inputs**

- CLI ticker strings, `--date`, and `--top` / `--deep` (integer ≥ 1 deep-run cap).
- Watchlist file lines (`CATALYST_WATCHLIST_FILE` / `~/.trade-researcher/watchlist.txt`).
- Dashboard query `run`, `day` (`YYYY-MM-DD`), `slot` (`YYYY-MM-DDTHH:MM`), and `/run/<id>/...` paths.
- Vendor payloads: Yahoo, Massive, SEC, Reddit, StockTwits, X, Wikipedia, App Store, Polymarket, ApeWisdom, YouTube, Truth Social archive.
- Model output (scenarios, analyst prose) written into the report.

**Output channels**

- Terminal (Rich tables and errors).
- `report.html`, `{TICKER}.html`, `desk.json`, per-ticker markdown, `summary.md`, `run.json`, `track/calls.jsonl`.
- The localhost dashboard (`127.0.0.1:8787` by default).
- The remote Worker HTML/JSON board (authenticated).
- Outbound HTTP to vendors and LLM providers; Worker outbound only to `api.github.com` Contents.
- Optional Telegram `sendMessage` when the operator sends a desk brief (bot token + chat ID).

## Threats and mitigations

| Threat | Where | Mitigation | Test |
|---|---|---|---|
| A key lands in an error or a URL | `dataflows/net.py` `get_scrubbed`; Massive client | Massive sends the key in a header. `get_scrubbed` replaces a query-string secret with `***` and drops the request object from the exception. X failure text is written without the bearer token. | `tests/test_catalyst_massive.py::test_requests_send_the_key_in_a_header_not_the_url`, `tests/test_catalyst_keyed_sources.py::test_x_failures_say_what_they_mean_without_the_token`. Category 1 still needs a dashboard/report sweep (E7). |
| A ticker escapes the cache or results directory | `symbols.safe_ticker_component` | Letters, digits, and `. _ - ^ = +` only. `..` and over-long values raise. Used for the OHLCV cache path, the per-ticker markdown filename, and `{TICKER}.html`. The HTML names are checked before those files are written. | `tests/test_safe_ticker_component.py`, `tests/test_multi_stock_report.py::test_unsafe_ticker_does_not_escape_the_run_folder` |
| Watchlist lines invent tickers or path escapes | `desk/watchlist.py` `load` | Invalid lines skipped; valid names through `safe_ticker_component`. Missing/empty file → no names. | `tests/test_watchlist.py::test_watchlist_skips_invalid_lines` |
| Remote publish leaks API keys into `state` | `desk/remote_publish.py` | Scrubs known secret env values from desk/schedule JSON before write; Actions publish step mirrors scrub env names. | `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets` |
| Unauthenticated remote board read | `worker/src/dashboard.ts` | Shared-secret Bearer or HMAC cookie; fail closed if access secret unset; 401 without board bodies. | `worker/test/dashboard-auth.test.ts` |
| XSS on remote board | `worker/src/dashboard-render.ts` | Escape ticker/cue/schedule text; CSP blocks unexpected scripts. | `worker/test/dashboard-render.test.ts`, `worker/test/dashboard-auth.test.ts` |
| Worker calls vendors | `worker/src/dashboard-fetch.ts` | Contents API `ref=state` for `schedule/` + `boards/` only. | `worker/test/dashboard-fetch.test.ts` |
| Remote publish leaks API keys into `state` | `desk/remote_publish.py` | Scrubs known secret env values from desk/schedule JSON before write; Actions maps vendor/LLM keys (and `GITHUB_TOKEN` on publish) via `secrets.*` — dashboard access secret is not used on the produce path. | `tests/test_remote_publish.py::test_publish_writes_board_and_day_schedule_without_secrets`, `tests/security/test_github_security_gates.py::test_remote_desk_maps_secrets_without_echo` |
| Secrets or vulnerable deps land in git / CI without a gate | `.github/workflows/ci.yml`, Dependabot, pre-commit gitleaks | CI security job fails on gitleaks, bandit medium+, pip-audit; weekly Dependabot; hygiene tests. Native GitHub secret scanning is **not** available on this private personal-repo plan — CI gitleaks is the gate. Vulnerability alerts should stay enabled (see `docs/operations.md`). | `tests/security/test_github_security_gates.py`, `tests/security/test_repo_hygiene.py` |
| A dashboard path reads outside the reports folder | `desk/dashboard.py` `_serve_run`, `desk/report.py` `parse_run_stamp` | A run id is either `YYYY-MM-DD_HHMMSS` or `November 21, 2026 NVDA 7.23.36 PM` (a real calendar date, safe ticker tokens, a 12-hour clock with seconds). Tickers in a new folder name go through `safe_ticker_component`. `..` segments are dropped. Resolved paths must stay under the reports root. File segments must match the Full detail allowlist (one safe basename + allowed suffix). Links percent-encode the id. | `tests/security/test_boundaries.py::test_dashboard_path_cannot_leave_the_reports_root`, `test_dashboard_run_serve_matches_full_detail_allowlist` |
| `?embed=1` injects attacker CSS/markup into a served HTML file | `desk/html_report.py` `apply_embed_layout`; `dashboard._serve_run` | Path allowlist still runs first. Rewrite only adds a fixed `EMBED_LAYOUT_CSS` block and `class="embed"` on `<html>` (no query text interpolated). | `tests/security/test_boundaries.py::test_embed_query_does_not_bypass_run_path_boundaries`, `tests/test_dashboard.py::test_serve_run_embed_query_widens_stamped_html`, `test_apply_embed_layout_does_not_rewrite_data_class_attr` |
| Vendor text is rendered as HTML | `desk/html_report.py` `escape`, `desk/dashboard.py` `_escape`, `desk/desk_home.py` `_escape` | Headlines, names, Massive titles, gap strings, scenario labels, the scenario line, the general-news gap note, failure text, suggestion/kill text, Watch items, blip/near prose, Bull/Bear debate, code-signal fields, and Radar / `state.radar_report` go through `html.escape` on the report card, on `{TICKER}.html`, and on the desk board/workspace. Iframe `src`/`title` for ticker cards are escaped after `safe_ticker_component`. | `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`, `tests/test_outlook.py::test_full_card_lists_watch_blip_signals_debate_and_radar`, `tests/test_multi_stock_report.py::test_ticker_page_escapes_headline_name_and_failure`, `tests/test_desk_home.py::test_board_and_detail_escape_markup`, `tests/test_desk_home.py::test_workspace_escapes_scenario_and_suggestion_markup`, `tests/test_honest_brief.py::test_decision_box_escapes_vendor_text`, `tests/test_honest_brief.py::test_news_gap_is_in_the_brief`, `tests/test_dashboard.py::test_ticker_click_embeds_full_card_when_ticker_html_exists` |
| Report-ask question / answer | `desk/report_ask.py`, `dashboard` `POST /api/report-ask` | Question length-capped; run/ticker via existing path rules; context from allowlisted files only; answer escaped (`answer_html`) and shown with `textContent` in the panel; no report write-back; quick LLM only; keys never in the response | `tests/test_report_ask.py`, `tests/test_dashboard.py::test_report_ask_post_returns_answer_json`, `test_report_ask_post_rejects_bad_ticker` |
| Provenance / Sources / `run_settings` leak secrets or XSS | `desk/provenance.py`, `html_report` strip and Sources | Vendor and model **names** only in `run_settings`; provenance strip and Sources escape markup; Follow/Unfollow mutates only via POST | `tests/test_honest_card.py::test_provenance_and_sources_escape_markup`, `test_run_settings_has_no_secret_values` |
| A dashboard `day` or `slot` query is used as a path or as HTML | `desk/dashboard.py` `_shell` | Both must match a date or `YYYY-MM-DDTHH:MM`, or they are ignored. Missed and failed text are those fixed words. Labels go through `_escape`. | `tests/test_dashboard.py::test_a_missed_slot_says_missed_and_has_no_report` |
| Followed marks escape the track folder or inject HTML | `desk/track.py` `parse_call_key` / `set_followed`; Track tab HTML | Keys must be `YYYY-MM-DD\|TICKER` via `safe_ticker_component`; writes only `track/followed.json`; href keys are percent-encoded; scorecard cells use `html.escape`. | `tests/security/test_boundaries.py::test_followed_write_stays_under_track`, `tests/test_dashboard.py::test_followed_mark_persists_and_filters` |
| Dashboard `tab` / Follow / Telegram POST abuse | `desk/dashboard.py` `_normalize_tab` / `do_POST` | Only `runs`, `track`, `detail`, and `telegram` tabs; Follow/Unfollow and Telegram send mutate/send only via POST; Telegram status never renders token/chat values; run ids validated before send. Full detail / `/detail` lists only safe filenames under each run folder. Home path is `/dashboard` (legacy `/trade-researcher` still served). | `tests/test_dashboard.py::test_shell_has_runs_and_track_tabs`, `test_telegram_tab_shows_status_and_escaped_preview`, `test_telegram_send_action_posts_brief`, `test_full_detail_tab_shows_date_run_file_tree`, `test_list_run_files_skips_path_escape_and_unknown_suffixes`, `test_home_url_is_slash_dashboard`, `test_followed_mark_persists_and_filters`, `tests/security/test_boundaries.py::test_followed_write_stays_under_track` |
| Telegram brief outbound | `desk/telegram.py` | Fail closed if token/chat unset; HTTP timeout; scrub token from error strings; board text stripped of tags before send; HTML preview escaped | `tests/test_telegram_brief.py` |
| Today’s schedule strip injects slot/status HTML | `desk/dashboard.py` `today_slot_statuses` / `_schedule_strip_html` | Slot labels come from fixed `SLOTS`; status only `ran`/`missed`/`failed`/`pending`; unknown statuses become `pending`; values go through `html.escape`. | `tests/test_dashboard.py::test_schedule_strip_ignores_unknown_status_as_pending`, `test_today_schedule_strip_shows_three_denver_slots` |
| A vendor URL is `javascript:` or `data:` | `html_report._link` | The URL is escaped, so it cannot break out of the attribute. The scheme is not allowlisted. | Gap. Backlog. |
| News or posts steer the model | `desk/agents.py` | Fetched text is pasted into the analyst prompt. The model has no tools. Chance, bias, and action are computed in code from structured fields. The prose can still be steered. | Gap. Category 8 test in E7. |
| The judge's essay sets the act-on line in Markdown | `desk/report.py` `disagreement_line` | The sentence uses the structured near-term direction and percent plus the code usable chance. The judge's why text is not copied into that sentence. | `tests/test_report_decision.py::test_disagreement_line_does_not_copy_the_judge_essay` |
| A hung vendor stalls a run | vendor `timeout=` arguments; `CATALYST_LLM_TIMEOUT` (default 180s) | HTTP calls pass a timeout. One ticker's exception is stored on the result and does not stop the batch. | `tests/test_llm_timeout.py` |
| Temporal workflow history leaks dossiers/keys | `trade_researcher/temporal/` | Workflow args are ticker/as-of/results_dir only; dossiers staged under results `.temporal/`; worker holds env secrets; dashboard LaunchAgent plist has no keys. | `tests/temporal/test_desk_run_workflow.py`, `tests/temporal/test_ops_docs.py` |
| Temporal stage pickle path escapes results dir | `temporal/activities._load_local_stage` / `_safe_as_of` | `as_of` must be `YYYY-MM-DD`; resolved stage paths must stay under `results_dir` before unpickle. | `tests/temporal/test_stage_path_boundary.py` |
| XML from Reddit, SEC, or the Truth Social archive | `defusedxml` in the Reddit, social, and watch parsers | Feeds are parsed with `defusedxml`, not the stdlib parser. The Reddit fetch still uses `urlopen` on a fixed `https://www.reddit.com` URL. | Bandit is clean at medium and above after that change. |

## Required security test categories

1. **No secrets in output.** Applies. Header auth and the X-failure test cover two paths. A broader "fake key never appears in the report or dashboard" test is still to be written (E7).
2. **Secrets from environment only.** Applies. `.env` is gitignored and was never committed. Missing keys are named, not printed, by `trade-researcher --check` (`desk/health.py`). Hygiene test: `tests/security/test_repo_hygiene.py`.
3. **Input validation.** Applies to tickers, report paths, `--date`, and `--top` / `--deep` (min 1; covered by `tests/test_auto_scan_top_n.py`). Ticker paths are tested. The CLI date checks and the dashboard path checks are not tested yet (backlog).
4. **Authentication and authorization.** Localhost dashboard remains loopback-only with no login. Remote Worker requires `TRADE_RESEARCHER_DASHBOARD_ACCESS_SECRET` or `CATALYST_DASHBOARD_ACCESS_SECRET` (Bearer or session cookie) and fails closed if both are unset.
5. **Injection.** Applies. No shell or SQL is built from input. HTML is escaped. Path traversal on tickers is rejected. Dashboard run paths are constrained. `javascript:` links are the open gap.
6. **Safe failure.** Applies. Vendor and model calls set timeouts. User-facing ticker errors are `ExceptionType: message`, not a raw traceback, in `desk/runner.py` `analyze`.
7. **Dependencies and supply chain.** Applies. `pyproject.toml` uses minimum versions (`>=`), not a lockfile. `pip-audit` runs in the CI security job; Dependabot opens weekly PRs. GitHub vulnerability alerts should be on (see ops checklist). Findings go on the backlog.
8. **Prompt injection.** Applies. External articles and posts are in the prompt. The model cannot call tools. Numbers on the card are not taken from free text. Residual risk: the written story can follow instructions hidden in a headline.
9. **Web hardening.** Localhost dashboard: GET for reads; POST only for Follow/Unfollow; `Cache-Control: no-store`, no CSP (accepted on loopback). Remote Worker: CSP, `X-Frame-Options: DENY`, no wide-open CORS, `Cache-Control: no-store`, HttpOnly Secure cookie after login.

## Accepted risks

- The model’s prose can be influenced by text in news and social posts. The act-on numbers cannot. Revisit if an agent is given tools.
- The localhost dashboard has no login and no CSP. Safe while it stays on `127.0.0.1`. Do not pass `--host 0.0.0.0`. The remote Worker uses a shared secret, not per-user accounts.
- Report links do not yet reject non-http(s) URLs. Tracked on the backlog.
