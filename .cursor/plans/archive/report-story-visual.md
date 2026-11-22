# Plan: Report story visual

Status: done

## Goal

Implement [docs/features/report-story-visual.md](../../../docs/features/report-story-visual.md): full-card story visual. Desk-design mark stays **4+**.

## Done when

- R1 → `tests/test_report_story_visual.py::test_full_card_first_viewport_is_call_then_kill`
- R2 → `tests/test_report_story_visual.py::test_chapter_nav_sticky_and_scroll_highlight`
- R3 → `tests/test_report_story_visual.py::test_dense_sections_collapsible_decision_open`
- R4 → `tests/test_report_story_visual.py::test_story_beats_use_semantic_color_not_pill_hero`
- R5 → `tests/test_outlook.py::test_the_report_page_tells_the_story_card_by_card`
- R6 → `tests/test_outlook.py::test_landing_why_is_the_headline_and_escapes_markup`
- R7 → `tests/test_report_story_visual.py::test_no_remote_assets_and_shared_tokens`
- R8 → History desk-design mark **4**

## Design

None: single-component change on `html_report.py`.

## Security

Full-card HTML/CSS/JS only. Keep escapes (category 5). No new secrets. Chance/bias/action stay code-computed (category 8).

## Tasks

- [x] Failing tests
- [x] Decision lead (call-metrics + kill)
- [x] Chapter scroll-spy (observes every card, not only the first)
- [x] Collapsible story sections
- [x] Semantic story-beat CSS
- [x] Focused regression
- [x] Desk-design rescore (self-score; History note at ship) (R8)

## Docs to update

`docs/features/report-story-visual.md`, `docs/architecture.md` (decision line), `docs/backlog.md` (scroll-spy gap between chapters).

## Notes

Regression before the multi-card spy fix: `pytest tests/test_report_story_visual.py tests/test_desk_visual.py tests/test_outlook.py tests/test_dashboard.py tests/security -q` → 84 passed, 1 xfailed. Ruff clean on touched paths.

Desk-design self-score **4** (Desk): call-first viewport with mono `call-metrics` + muted `kill-line`; sticky chapter nav with `is-active` scroll-spy; `details.story-section` for Street/evidence/timeline; semantic up/down/good/gap; shared tokens; no remote assets. Remaining tells (not enough to drop below 4): uppercase story summaries mirror existing h2 chrome; tiny `.pill` marks remain on hype chips only.

Ship fix: `chapterSpy` uses `querySelectorAll` so later cards are observed. Bands between the four anchors keep the previous chapter lit (backlog). Kill line still takes the first clause.
