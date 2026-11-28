# Feature: Report call-first card

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`, `trade_researcher/desk/desk_css.py`

## Problem and goal

The full ticker card still reads like a labeled research dump: outline headers (Call / Why / Watch…), a separate Go/No judgment splash, serif and heavy weight on too many surfaces, and Related links buried under chatter. You want one call-first desk surface so chance, bias, action, kill, and Related land in the first viewport — without changing decision math or dropping fields. Done means desk-design mark **4 or higher** on the full card.

## Requirements

- R1. When a ticker’s full card is shown (`report.html` / `{TICKER}.html`), the first viewport of that card shall lead with ticker, then the setup/decision sentence, then usable chance / bias / action on one mono metrics line, then the invalidation/kill line when present — before Street, Massive rail, evidence list, timeline, debate, radar, or price chart.
- R2. When those call fields are present, a Related strip (StockTwits, Reddit, ApeWisdom, X search, Yahoo analysis — whichever URLs exist for the ticker) shall appear under the call block (after kill when kill is present) and still above the dense evidence/chatter/price sections; missing link keys are omitted, not invented.
- R3. When the full card is rendered, it shall be one continuous story surface: there shall be no separate pre-story judgment splash that hides the call-first block behind a second hero. Go/No (or equivalent Setup vs not), gates, headline expectation, and about-two-week target shall still appear, but as quiet content under or beside the call — not a second equally weighted splash before the story.
- R4. When the full card is rendered, it shall not use the repeating outline section labels Call / Why / Watch / Evidence / Chatter as the primary hierarchy; sticky chapter nav (Decision, Evidence, Chatter, Price or equivalent) plus content titles shall carry navigation. Every field already shown today shall still appear somewhere on the card (or behind an expand control for that section).
- R5. When dense card sections (at least evidence checklist, timeline, Street/related dense block, Bull/Bear debate, and Radar when present) are rendered, each shall be collapsible; Decision/call + kill + Related shall remain expanded by default; those dense sections shall start collapsed (heading always visible).
- R6. When type is applied on the card, the local serif stack shall be reserved for the setup/decision sentence (and at most the ticker call line); UI chrome and body use the UI sans stack; prices, chances, and counts use the mono / tabular-nums stack. Color stays semantic only (up blue, down red, pass green, gap muted); ticker symbols shall not use brand red; no pill/chip hero metric tiles; hairline structure and radius at most 2px.
- R7. When model or vendor text (headlines, Related labels via escaped URLs/text, gaps, debate, radar, watch items) is shown after this change, the page shall still escape it as HTML text; chance, bias, and action shall remain the run’s code-computed values and shall not be recomputed in CSS, JS, or new prose.
- R8. When the report is served, it shall remain stdlib HTML/CSS/JS with no new dependency, icon font, CSS framework, remote font, or remote stylesheet; light and dark tokens shall extend the shared desk token block, not invent a third theme. Command board and ticker workspace presentation are unchanged by this feature.
- R9. When this visual pass is claimed done, a short desk-design score note (mark and remaining tells, if any) shall live in this feature’s History; the ship bar is mark **4+** with fewer than two reject-list tells from desk-design.

## Out of scope

- Restyling the command board, ticker workspace, or dashboard shell (those stay on desk-visual / desk-researcher-ux / desk-redesign).
- Recomputing chance, bias, or action; new scores, sources, or LLM-authored marketing copy.
- React/SPA, chart libraries, live Massive from the dashboard, remote fonts, new UI dependencies.
- Splitting `html_report.py` (backlog refactor).

## Experience

Open a run’s full card (from “Open full card” / `{TICKER}.html` / `report.html#TICKER`). First screen: ticker, setup, mono chance · bias · action, kill line, Related links — readable without scrolling past labeled bureaucracy. Sticky chapters jump Decision → Evidence → Chatter → Price. Dense blocks start collapsed with visible headings. No Go/No wall before the story; gates and two-week target sit quietly with the call. Board and workspace look unchanged.

## Data and interfaces

No new env vars or secrets. Presentation-only changes in `html_report.py` (structure/CSS/JS). May lightly extend shared tokens in `desk_css.py`. Related URLs continue from existing decision/street `related` fields / `related_links(ticker)`. No `desk.json` shape changes required.

## Security

- Changed output: restyled full-card HTML/CSS/JS including escaped model/vendor strings, Related hrefs, and expand/collapse controls. Threat: XSS via markup or attribute injection. Mitigation: keep `html.escape` on untrusted text and existing `_link` escaping; do not weaken escape tests (`docs/security.md` category 5).
- No new secrets or vendor I/O from the report (categories 1–2, 9 unchanged).
- Layout and copy must not imply the model chose chance, bias, or action (category 8).
- Dashboard remains loopback-only; no new remote assets (category 9).

## Verification

- R1–R2 → new/extended tests in `tests/test_report_call_first.py` (first-viewport order includes Related under call).
- R3 → tests that the card has one call-first surface (no hide-the-story judgment-only hero); Go/No/gates/target still present when they were before.
- R4–R5 → no primary `sec-label` outline for Call/Why/Watch/Evidence/Chatter; dense sections collapsed by default; chapter nav still present; field-presence assertions from existing outlook/story tests still pass (updated markers if structure moves).
- R6 → type/color/radius assertions (extend desk-visual / story-visual patterns).
- R7 → existing escape + decision-field tests still pass.
- R8 → no new package; shared token assertions; board/workspace tests unchanged.
- R9 → History mark below after build.
- Manual: open `trade-researcher --dashboard` → full card for one ticker; confirm call + kill + Related above the fold, dense sections collapsed, board unchanged.

## Open questions

---

## How it works

`card_html` opens straight into `.full` (no judgment splash). The lead is head → `decision_box` (setup, mono `call-metrics`, kill, gates) → quiet Go/No marks → Related from `related_links` merged with `dec.related`. Outline `sec-label` Call/Why/Watch/Evidence/Chatter headers are gone; sticky chapter nav plus content titles navigate. Dense `details.story-section` blocks (evidence, timeline, Street, debate, signals, radar) start collapsed. Shared `_CHAPTER_NAV_JS` marks the active chapter on both `report.html` and `{TICKER}.html` (dashboard embed). Serif stays on setup (+ ticker head); Go/No uses UI sans. Chance/bias/action remain code-computed fields.

## Tests

- R1 → `tests/test_report_call_first.py::test_first_viewport_is_call_metrics_kill_then_related`
- R2 → `tests/test_report_call_first.py::test_related_strip_under_call_above_dense`
- R3 → `tests/test_report_call_first.py::test_one_call_first_surface_no_pre_story_splash`
- R4 → `tests/test_report_call_first.py::test_no_outline_sec_labels_chapters_carry_nav`
- R5 → `tests/test_report_call_first.py::test_dense_sections_start_collapsed_call_open`
- R6 → `tests/test_report_call_first.py::test_type_jobs_semantic_color_low_radius`
- R7 → `tests/test_report_call_first.py::test_no_remote_assets_shared_tokens_board_untouched` (+ outlook/honest escape paths)
- R8 → same + desk tokens; board/workspace out of scope
- R4 embed → `tests/test_report_call_first.py::test_ticker_page_chapter_nav_scroll_highlight`
- R9 → History mark below

## History

- 2026-11-27 · `.cursor/plans/archive/report-call-first.md` · desk-design mark **4** (Desk): call-first lead + Related, one story surface, no outline labels, dense collapsed, type by job, shared chapter spy on ticker pages. Remaining tells: chapter buttons still lightly chip-like.
