# Feature: Report story visual

- Status: built
- Risk: medium
- Key files: `trade_researcher/desk/html_report.py`, `trade_researcher/desk/desk_css.py` (tokens only if needed)

## Problem and goal

The full report card already has the call, evidence, chatter, and price, but it still reads like a long generated dump: hard to feel the story of one ticker in a few seconds. You want the card to feel modern and dynamic — clearer chapter flow, stronger semantic color on story beats, and light interactivity — without rainbow chrome, new LLM copy, or restyling the command board. Done means the first viewport of a ticker card answers call + chance/bias/action + what invalidates it, and the rest of the card continues that story under sticky chapter nav with expand/collapse for dense sections; desk-design score stays **4 or higher**.

## Requirements

- R1. When a ticker’s full card is shown, the first viewport (above the fold of that card) shall lead with ticker, setup/decision sentence, usable chance · bias · action on one line, then the invalidation/kill line when present — before Street, Massive rail, evidence list, timeline, chatter, or price chart.
- R2. When the full card is rendered, it shall keep a sticky chapter nav that jumps to Decision, Evidence, Chatter, and Price (existing anchors or equivalent), and shall highlight the chapter that is currently in view while the operator scrolls.
- R3. When dense card sections (at least evidence checklist, timeline, and Street/related blocks when present) are rendered, each shall be collapsible via stdlib HTML/JS; Decision (call + metrics + kill) shall remain expanded by default; collapsed state shall not hide that a section exists (visible heading + control).
- R4. When up/down/pass/gap state appears on the card’s story beats (decision border/setup, gate marks, kill line mutedness), color shall stay semantic only (up blue, down red, pass green, gap/muted ink); ticker symbols shall not use brand red; no decorative rainbow badges or pill-hero metric tiles.
- R5. When the card is restyled, every field already shown today on the full card shall still appear somewhere on that card (or behind an expand control for that section); missing sources remain explicit gaps, never silence.
- R6. When model or vendor text is shown after this change, the page shall still escape it as HTML text; chance, bias, and action shall remain the run’s code-computed values and shall not be recomputed in CSS, JS, or new prose.
- R7. When the report is served, it shall remain stdlib HTML/CSS/JS with no new dependency, icon font, CSS framework, remote font, or remote stylesheet; light and dark tokens shall extend the shared desk token block (`desk_css` / existing report tokens), not invent a third theme.
- R8. When a visual pass is claimed done, a short desk-design score note (mark and remaining tells, if any) shall live in this feature’s History; the ship bar is mark **4+** with fewer than two reject-list tells from the desk-design skill.

## Out of scope

- Restyling the command board or ticker workspace (board/workspace stay as `desk-visual` / `interactive-desk`).
- New LLM-authored story paragraphs, new scores, sources, or recomputing chance/bias/action.
- Animated/live charts, WebSockets, live Massive refresh, React/SPA, or new chart libraries.
- Re-landing the reverted `desk-hallmark-restyle` look as a wholesale shell redesign.
- Splitting `html_report.py` (backlog refactor).

## Experience

Open a run’s full card (from “Open full card” or `report.html#TICKER`). First screen of that ticker: ticker + setup, then chance · bias · action, then what kills it — readable without scrolling past the fold. Sticky chapter nav stays put; scrolling highlights Decision → Evidence → Chatter → Price. Dense blocks (evidence, timeline, Street) start expanded or with clear expand controls so the story can be skimmed. Color only marks facts (up/down/pass/gap). Empty gaps still say gap. Board and workspace look unchanged.

## Data and interfaces

Presentation-only changes in `html_report.py` (structure/CSS/JS). May reuse or lightly extend shared tokens in `desk_css.py` so the card stays on the same ink/up/down/gap system. No new env vars, secrets, or `desk.json` field shapes. Payload fields already on the brief/decision stay as today.

## Security

- Changed output: restyled full-card HTML/CSS/JS including escaped model/vendor strings and new expand/collapse controls. Threat: injection via markup or attribute injection in section ids/labels. Mitigation: keep existing `html.escape` paths; do not weaken escape tests (category 5).
- No new secrets or vendor I/O from the report/dashboard (categories 1–2, 9 unchanged).
- Layout and chapter copy must not imply the model chose chance, bias, or action (category 8).
- Dashboard remains loopback-only; no new remote assets (category 9).

## Verification

- R1 → new report-story tests asserting first-viewport order (ticker/setup/metrics/kill before later sections).
- R2 → tests for sticky chapter nav + in-view chapter mark (CSS/JS hooks or class names present and wired).
- R3 → tests that evidence/timeline/Street sections expose expand/collapse controls; Decision stays open by default.
- R4 → extend or mirror `tests/test_desk_visual.py` semantic-color / no-pill-hero assertions for the card.
- R5 → existing `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card` (and related) still pass.
- R6 → existing escape + decision-field tests still pass.
- R7 → no new package; shared/light/dark token assertions.
- R8 → History mark below after build.
- Manual: open `trade-researcher --dashboard` → full card for one ticker; confirm call + kill in first viewport, chapter highlight on scroll, expand/collapse works, board unchanged.

## Open questions

---

## How it works

The full card in `html_report.py` leads with ticker, setup, a mono `call-metrics` line (usable chance · bias · action from the run’s decision), then a muted `kill-line`. Street, the evidence checklist, and the timeline sit in `details.story-section` (open by default, heading always visible). A sticky `.card-nav` jumps to Decision, Evidence, Chatter, and Price. `chapterSpy` observes every card’s `[data-chapter]` nodes and sets `is-active` on the open card. Color stays on the shared desk tokens. The kill line keeps the first clause, capped near 120 characters. Chance, bias, and action are still the code-computed fields.

## Tests

- R1 → `tests/test_report_story_visual.py::test_full_card_first_viewport_is_call_then_kill`
- R2 → `tests/test_report_story_visual.py::test_chapter_nav_sticky_and_scroll_highlight`
- R3 → `tests/test_report_story_visual.py::test_dense_sections_collapsible_decision_open`
- R4 → `tests/test_report_story_visual.py::test_story_beats_use_semantic_color_not_pill_hero`
- R5 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R6 → `tests/test_outlook.py::test_landing_why_is_the_headline_and_escapes_markup`; chance, bias, and action stay the decision fields rendered by `decision_box` (no JS recompute; `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`)
- R7 → `tests/test_report_story_visual.py::test_no_remote_assets_and_shared_tokens`
- R8 → History mark below (desk-design **4**)

## History

- 2026-11-21 · `.cursor/plans/archive/report-story-visual.md` · desk-design mark **4** (Desk): call-first viewport, sticky chapter nav with scroll-spy on every card, collapsible Street/evidence/timeline, semantic color only. Remaining tells: uppercase story summaries match existing h2 chrome; tiny `.pill` marks stay on hype chips only. Scroll-spy tracks the four chapter anchors, so bands between them keep the previous chapter lit.
