---
name: heman-design
description: >-
  Heman's one-shot desk design pass for Trade Researcher. Use ONLY when the user
  explicitly invokes /heman-design, @heman-design, "heman-design", or "heman design".
  Do NOT auto-load on ordinary CSS edits, Plan mode, /spec, or "make it prettier"
  unless they named heman-design. On invoke, run the full pass end-to-end without
  asking which verb to use.
argument-hint: "[optional focus, e.g. the board | ticker card]"
---

# Heman design

## What you type

```
/heman-design
```

That is enough. Optional focus after it is fine:

```
/heman-design the board
/heman-design ticker card kill line
```

No verb menu. No “which option?”. Do **not** enter Plan mode just because this loaded. Stay in Agent and run the full pass below.

Also accept: `@heman-design`, “heman design”, “heman-design”, “my heman design”.

## Full pass (always — one go)

When invoked, do **all** of these in order without stopping to ask which step. Only stop to ask if a hard limit blocks you (secrets, new dependency, or a feature-sized shell+report first-screen change that needs `/spec`).

1. **See the desk** — Open or use `trade-researcher --dashboard` / the live board + one ticker (or the rendered HTML/CSS if the server is down). Read `desk_css.py`, `dashboard.py`, `desk_home.py`, `html_report.py` as needed.
2. **Score** — Mark 1–5. Name reject-list tells in one short paragraph.
3. **Decide moves** — List only the changes that raise the mark to **4+**. One direction. Quieter / distill / polish are baked in here — strip noise, lead with call + kill, tighten type and alignment. Do not invent a new aesthetic.
4. **Apply** — Implement those moves now.
   - One-file / presentation-only CSS → do it (tests first when behavior could break).
   - Restyling shell + report first screen together, or changing what the first screen shows → stop, say “this needs `/spec`”, and hand them the done-when (mark 4+ in browser). Do not half-apply.
5. **QA** — Run the checklist. Prefer a live look or existing e2e (`pytest tests/e2e`) over inventing tooling.
6. **Rescore** — Must be **4+** with fewer than two reject-list tells. If not, fix once more, then stop (no endless polish loop).
7. **Report** — End with: starting mark → ending mark → what changed → what (if anything) still needs `/spec` or a human look.

If they added a focus phrase (“the board”), bias steps 3–5 at that surface but still run the full pass.

**Banned:** Impeccable `bolder` / `delight` / `overdrive`. Persuade / Hallmark landing redesigns. Asking them to pick score vs apply vs polish.

## Product

Trade Researcher is a one-person local research desk. Chance, bias, and action are computed in code. The screen makes the call readable in one second, then shows evidence.

Shell: `trade_researcher/desk/dashboard.py`. Board / workspace: `desk_home.py`. Report: `html_report.py`. Tokens: `desk_css.py`. One visual system — no second theme in the iframe.

**Mode:** Operate. Never Persuade.

Upstream (depth only — never run as skills):  
`_upstream/desk-design/ARCHIVE.md` · `_upstream/dashboard-design/skills/dashboard-design/` (`ARCHIVE_SKILL.md`, esp. `references/qa.md`) · `_upstream/impeccable/reference/{operate,craft-floor,quieter,distill,polish,critique}.md`.  
Impeccable Cursor plugin supplies the launcher if needed; do not recreate `.impeccable/` from this tree.

## Leading words

- **First glance** — ~3 seconds, no hover.
- **Monitor** — overview → attention → closer look → act. Attention = call + kill line.
- **Quiet** — calm until something is wrong.
- **Honest** — same number everywhere; missing = gap (`—` / muted gap), never a fake zero.
- **Wordless enough** — no welcome copy; research prose on the card is fine.

## The scale

Ship at **4+**. Two+ reject-list tells → mark capped at **2**.

| Mark | Name | What you see |
| --- | --- | --- |
| 1 | Template | Gradient, purple, one sans, equal cards, greeting copy, decorative icons. |
| 2 | Skinned template | Real data, system stack only, pills, radii >8px, colour as brand, equal weight. |
| 3 | Readable tool | Setup findable, colour mostly semantic, still feels generated. |
| 4 | Desk | Setup first; words vs numbers; strict alignment; density for a scan. |
| 5 | Heman | Second ticker comparable without relearning; appendix quiet; honesty + salience on a real look. |

## Reject list

Any two = still AI chrome:

- Inter / Roboto / Arial / system stack as the only face
- Purple / violet / blue-purple gradient or glow
- `backdrop-filter`, glass, shadow on every block
- `border-radius` > 8px on data blocks
- Three identical metric tiles as the hero
- Emoji / icon rows / sparkles as structure
- Centered marketing header or wordmark larger than the call
- Uppercase micro-labels on every field
- Rainbow badges; second accent for boredom
- Ticker in brand red (red = down, or the shell product name once)
- Sentences restating a number already on screen
- Two places disagreeing on the same figure

## What a 4 looks like

- **Type.** Call / setup: `"Iowan Old Style", Palatino, "Palatino Linotype", Georgia`. Chrome: `"Avenir Next", "Helvetica Neue", sans-serif`. Figures: `"SF Mono", ui-monospace, Menlo` + `tabular-nums`. No font CDN. No new package.
- **Color = fact.** Up blue, down red, pass green, gap muted ink. Brand red once on the shell name.
- **Shape.** Hairlines. Radius 0–2px. No card shadows (chart tip may keep one).
- **Order.** Ticker → setup → `chance · bias · action` → invalidation → evidence. Appendix last.
- **Board.** Table, not card grid.
- **Shell.** Narrow run list + report. No logo farm.
- **Copy.** Name the thing. No "Welcome" / "Here's your overview".
- **Selection.** Soft tint + faint ring.
- **Motion.** State only, 150–250 ms.

## QA checklist

- [ ] Chance / bias / action match code-computed values everywhere
- [ ] Missing sources are gaps, not blank calm
- [ ] First glance: ticker + setup + call without scrolling the workspace
- [ ] Board is a table; not three equal hero metric cards
- [ ] Eye lands on call or problem first, not chrome
- [ ] Fewer than two reject-list tells; mark **4+**
- [ ] Escape tests still pass — never weaken them

## Hard limits

- Escape vendor/model text before HTML.
- Layout must not imply the model chose chance, bias, or action.
- Missing source = gap on the page.
- No new dependency, icon font, CSS framework, or remote stylesheet.
- Dashboard on `127.0.0.1` only.
- Extend existing light/dark tokens; no third theme.
- Do not weaken escaping tests for a visual win.

## Example

Fail (2): rounded card, ticker in brand red, three CHANCE/BIAS/ACTION tiles, pill setup, Roboto everywhere.

Pass (4): hairline row; ticker in ink; serif setup; mono `chance 62 · bias long · action stalk`; kill line in quieter ink; 2px up/down rule on the block edge.
