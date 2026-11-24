# Feature: Desk home

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/desk_home.py`, `trade_researcher/desk/dashboard.py`, `trade_researcher/desk/report.py`

## Problem and goal

The localhost dashboard is a run list plus an iframe of a long report page. You already collect a lot from Massive and the rest of the desk, but the daily workspace does not feel like a personal signal desk — you have to scroll a card to see the call, the tape, and the gaps. This feature makes `trade-researcher --dashboard` open on a multi-ticker signal board for the selected run, with a one-click detail pane, while the full `report.html` stays the printable deep read. Chance, bias, and action stay the numbers the run already computed; the desk does not call Massive live.

**Hosting (locked):** local only on this machine (`127.0.0.1`). A private tunnel (Tailscale / Cloudflare) or a cheap hosted VPS is a later feature, not this one.

## Requirements

- R1. When the dashboard has at least one report, the home view for the selected run shall be a multi-ticker signal board (not the full report card stack as the first screen), ordered strongest-first like today's landing list.
- R2. When a board row is rendered, it shall show at least: rank, ticker, price, today's session move, decision (`display_setup`), usable chance (`usable_text`), and a one-line why (headline, or an em dash when empty). Missing price or move shall be an em dash, not zero.
- R3. When Massive rail data is available on that ticker's dossier, the board row shall show compact Massive cues for news tone, shorts, and vs-peers (the same judgments the wire-and-tape rail already computes). When Massive is unavailable for that ticker, those cue cells shall show an explicit gap mark, not invent a direction.
- R4. When the ticker has a net sentiment reading, the board row shall show that sentiment snapshot (the existing overall board lean). When source gaps exist on the dossier, the row shall indicate that gaps are present (count or mark); when there are none, it shall not invent gaps.
- R5. When the user selects a ticker on the board and `{TICKER}.html` exists for that run, the desk shall embed that full card in the main pane (`?embed=1` so Board/Prev/Next update the parent dashboard URL). When the per-ticker HTML is missing (older runs), the desk shall fall back to the detail workspace (decision, usable chance, gates/headline, Massive cues, sentiment board, gaps) with a link into the batch report.
- R6. When the detail pane is open, the desk shall offer a way to open that ticker's full report card (the existing deep read: Street, evidence, timeline, chart, outlook). The standalone `report.html` file shall still render the full board-plus-cards page for export/print.
- R7. When the dashboard serves the desk, it shall read only the selected saved run under the reports root. It shall not call Massive, LLMs, or other vendors from the dashboard process.
- R8. When the dashboard has no report, the page shall tell the user to run `trade-researcher` and refresh, and shall not invent board rows.
- R9. When model or vendor text (headline, Massive story titles, gap strings, source labels) is shown on the board or detail pane, the page shall escape it as HTML text.
- R10. The desk shall remain on loopback only (`127.0.0.1` by default) via the existing stdlib server; the home URL stays under `/trade-researcher`.

## Out of scope

- Live Massive quotes, streaming, or any vendor fetch from the dashboard.
- Always-on remote access (private tunnel) or a hosted/public VPS deploy.
- A React/SPA framework, a public host, accounts, or login.
- Editing a call in the browser; recomputing chance, bias, or action; adding a new score or source.
- A dark theme as a product goal; splitting `html_report.py` (separate refactor on the backlog).
- Allowlisting link schemes (`javascript:` stays on the backlog).

## Experience

Open `trade-researcher --dashboard` on this Mac. The left run list is unchanged. The main pane opens on the signal board for the newest (or selected) run: many tickers visible at once with decision, chance, Massive cues, sentiment, and gap marks. Click a row → detail pane for that name. From there, open the full card when you want the deep read. Empty results folder still says to run `trade-researcher` and refresh. After a new CLI run, refresh to see it. The desk is only available while this machine is on.

## Data and interfaces

No new secrets or env vars. No live vendor I/O from the dashboard. Each new run writes a `desk.json` next to `report.html` with the board and detail payloads derived at write time from the dossier and decision. The dashboard reads that file (and links into `report.html` for the full card). Chance, bias, and action remain code-computed values from the run. Older runs without `desk.json` may fall back to the existing report iframe until re-run.

## Security

- New/changed output: board and detail HTML/JSON derived from saved run + vendor/model text. Threat: injection into the desk page. Mitigation: escape untrusted strings (category 5).
- Dashboard still only serves paths under the reports root on loopback (categories 3 and 9). No new secret channel; keys stay in the environment and out of the UI (categories 1–2).
- Numbers on the board stay run-computed; the desk does not let model prose set chance, bias, or action (category 8).

## Verification

- R1, R2, R8 → dashboard/board tests: board is the home view; columns and em dashes; empty folder copy.
- R3, R4 → board tests with Massive present, Massive missing, sentiment present, and gaps present/absent.
- R5, R6 → `tests/test_dashboard.py::test_ticker_click_embeds_full_card_when_ticker_html_exists`, fallback workspace tests; `report.html` still has the full card stack.
- R7 → dashboard handler tests assert no Massive/network client is invoked when serving the desk (mock/spy or architectural assert in unit tests).
- R9 → markup in a headline or Massive title is escaped on the board/detail.
- R10 → home URL / host assertions stay on `127.0.0.1` and `/trade-researcher`.
- Manual: `trade-researcher --dashboard`, scan the board, open a ticker detail, open full card, confirm refresh after a new run.

## Open questions

---

## How it works

`report.write_reports` calls `desk_home.write_desk_json`, which builds `desk.json` next to `report.html` from the run’s dossiers and decisions (Massive cue judgments reuse the same helpers as the wire-and-tape rail). The dashboard main pane loads that file for the selected run: a multi-ticker signal board, or — when `?ticker=` is set — an iframe of `{TICKER}.html?embed=1` when present, else the detail workspace with “Open full card” into `/run/<id>/report.html#TICKER`. Runs without `desk.json` still iframe `report.html`. Serving never calls Massive or other vendors.

## Tests

- R1 → `tests/test_dashboard.py::test_desk_home_shows_signal_board_not_report_iframe`
- R2 → `tests/test_desk_home.py::test_board_row_columns_and_em_dashes`
- R3 → `tests/test_desk_home.py::test_massive_cues_or_gap_mark`
- R4 → `tests/test_desk_home.py::test_sentiment_and_gaps_on_board`
- R5 → `tests/test_dashboard.py::test_detail_pane_shows_judgment_massive_board_gaps`, `tests/test_dashboard.py::test_detail_renders_gates`
- R6 → `tests/test_dashboard.py::test_detail_offers_full_card_link` (full card stack still covered by `tests/test_outlook.py`)
- R7 → `tests/test_dashboard.py::test_serving_desk_does_not_call_massive`
- R8 → `tests/test_dashboard.py::test_dashboard_without_reports_says_to_run_trade_researcher`
- R9 → `tests/test_desk_home.py::test_board_and_detail_escape_markup`
- R10 → `tests/test_dashboard.py::test_home_url`

## History

- 2026-11-21 · `.cursor/plans/archive/desk-home.md` · [#10](https://github.com/hadhwaryu/catalyst-desk/pull/10)
- 2026-11-24 · Board `?ticker=` embeds `{TICKER}.html` when present; else detail workspace · Plan: `.cursor/plans/archive/full-brief-card.md`
