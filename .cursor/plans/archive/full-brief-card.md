# Plan: Full brief card on every click

## Goal

Board / table ticker clicks always open the full card (not the judgment-lite workspace). Enrich that card with the five brief pieces that already live in ticker Markdown: WATCH list, near-term call narrative (blip / next lean), Bull/Bear debate, code signals, and a Radar / under-discussed snippet — all escaped.

## Done when

- Clicking a desk board row with a saved `{TICKER}.html` shows that full card in the main pane (iframe), not `render_detail` judgment workspace.
- Batch `report.html` opens a picked ticker in full-card mode (not judgment-first).
- Full card Watch / kill lists `card.watch` items plus invalidation.
- Full card Why / Call shows blip and near-term lean when present.
- Full card shows escaped Bull/Bear debate when `state.debate.history` exists.
- Full card shows escaped code signals when the dossier has flags.
- Full card shows an escaped Radar snippet when `state.radar_report` exists.
- Tests cover the above; ruff clean on touched paths.

## Design

Option A: Keep `render_detail` and duplicate brief fields into `desk.json` — more surface area, stale vs HTML.
Option B (recommended): Board ticker click embeds `/run/<id>/{TICKER}.html` (already `show-full` via `render_ticker`); enrich `card_html` once so Markdown and HTML share the same brief slices.

```mermaid
flowchart LR
  BoardRow -->|ticker query| MainPane
  MainPane -->|file exists| Iframe["iframe TICKER.html"]
  MainPane -->|missing| Fallback["render_detail fallback"]
  card_html --> Watch
  card_html --> BlipNear
  card_html --> Debate
  card_html --> Signals
  card_html --> Radar
```

## Security

| New / changed | Threat | Mitigation | Category |
|---|---|---|---|
| iframe `src` from run id + ticker | Path escape / XSS | Existing `/run/` allowlist + `safe_ticker_component`; escape in attributes | Path / injection |
| Debate, radar, watch, blip prose in HTML | XSS from model / vendor text | `escape()` all strings before insert | Injection (cat 8) |

No new secrets, env vars, or network calls.

## Tasks

- [x] T1. Failing tests: dashboard `?ticker=` embeds full ticker card iframe when `{TICKER}.html` exists; falls back to detail when missing. **Check:** `pytest tests/test_dashboard.py -k 'ticker_click' -q`
- [x] T2. ⚠ Implement T1 in `dashboard._main_pane`. **Check:** same as T1 green
- [x] T3. Failing tests: `report.html` pick opens full card (`show-full`); card Watch lists watch items; blip/near, signals, debate, radar appear escaped. **Check:** `pytest tests/test_outlook.py -k 'full_card or opens_the_full' -q`
- [x] T4. ⚠ Implement T3 in `html_report` (CSS/JS open path + `card_html` sections). **Check:** T3 green + `ruff check` on touched files
- [x] T5. Update feature docs (`report.md` / `dashboard-layout` / `desk-home`) notes for ship. **Check:** docs mention always-full + new sections

## Docs to update

`docs/features/report.md`, `docs/features/dashboard-layout.md` (and honest-card R8 watch note if wording drifts). Security row only if ship skill needs it — categories already covered.

## Notes

User asked to keep building without `plan approved`; build proceeds on this plan.

Ship fix (Bugbot): iframe uses `?embed=1`; Board/Prev/Next (and file-nav links) call `parent.location` to `/dashboard?run=…` so navigation is not trapped in the iframe. Embed JS stays `$`-free so failed ticker pages stay dollar-free.

## Status

Done 2026-11-24. Shipped.
