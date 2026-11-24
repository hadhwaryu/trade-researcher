---
name: desk-design
description: >-
  Scores and directs visual work on the Trade Researcher shell and HTML report
  so the page reads as a one-person research desk and fails generic AI chrome.
  Use when changing catalyst_desk/desk/dashboard.py, catalyst_desk/desk/html_report.py,
  report CSS, the localhost desk layout, or when the user asks for a redesign,
  a visual pass, dashboard design, or a design scale.
---

# Desk design

Trade Researcher is a local research tool for one person. The page is a desk, not a product landing page. The judge writes scenarios. Chance, bias, and action are computed in code. The screen's job is to make that call readable in one second, then show the evidence.

The shell (`dashboard.py`) picks a saved run. The report (`html_report.py`) is the work. They share one visual system. Do not invent a second theme inside the iframe.

## The scale

Score the surface before writing CSS, and again before calling the work done. A visual change ships at **4 or higher**. Two or more tells from the reject list cap the score at **2**.

| Mark | Name | What you see |
| --- | --- | --- |
| 1 | Template | Gradient, purple accent, one sans for everything, equal cards, greeting copy, decorative icons. |
| 2 | Skinned template | Real data, but the default system stack as the only face, pill chips, radii over 8px, color used as branding, every block the same weight. The current desk sits here. |
| 3 | Readable tool | The setup is findable and color is mostly semantic. It still looks like a generated report. |
| 4 | Desk | The setup is the first read. Type has two jobs (words vs numbers). Alignment is strict. Decoration is gone. Density fits a scan. |
| 5 | Hallmark | A second ticker is comparable without relearning the page. The appendix stays quiet. Nothing on screen is there for style. |

## Reject list

Any two of these mean the design has not left generic AI chrome:

- Inter, Roboto, Arial, or the default system stack as the only typeface
- A purple, violet, or blue-purple gradient, or a glow
- `backdrop-filter`, glass panels, or a shadow on every block
- `border-radius` above 8px on data blocks
- Three identical metric tiles as the hero
- Emoji, icon rows, or sparkle marks standing in for structure
- A centered marketing header or a wordmark larger than the call
- Uppercase micro-labels on every field
- A rainbow of badge colors
- A second accent added because the first felt plain
- Ticker symbols painted in the brand red (red is for down, and for the product name in the shell)

## What a 4 looks like

One direction. Do not offer a menu of moods.

- **Type.** The call (ticker, setup sentence) uses a local serif: `"Iowan Old Style", Palatino, "Palatino Linotype", Georgia`. Chrome uses `"Avenir Next", "Helvetica Neue", sans-serif`. Prices, chances, and counts use `"SF Mono", ui-monospace, Menlo` with `font-variant-numeric: tabular-nums`. No font CDN. No new package.
- **Color means a fact.** Up is blue. Down is red. A passed gate is green. A gap is muted ink, never silence. Brand red appears once, on the shell name. Everything else is ink, a quieter ink, and a hairline.
- **Shape.** Hairline borders. Radius 0 or 2px. No card shadows. The chart tip may keep a single shadow.
- **Order.** First viewport of a ticker: ticker, setup, then chance / bias / action on one line, then what invalidates it. Evidence follows. Source notes, raw vendor text, and history sit in the appendix.
- **Board.** The multi-ticker view stays a table with aligned columns, not a card grid. A row opens the same decision block.
- **Shell.** A narrow run list and the report. The list shows when, the setup mix, and how many names. It does not grow a logo, nav icons, or a second header inside the report.
- **Copy.** Name the thing. No "Welcome", no "Here's your overview", no explanatory subtitles under every heading.

## How to apply it

1. Score the current screen in a short paragraph. Name the tells. The current shell and report are a **2**: system font, 10–14px radii, pill chips, uppercase labels, tickers in brand red.
2. List only the moves that raise the score. Keep one direction.
3. Restyling both `dashboard.py` and `html_report.py`, or changing what the first screen shows, is a feature. Stop and use `/spec`. The spec's done-when is this scale at 4 or higher, checked in the browser.
4. A one-file visual fix can proceed as a tiny change: test first, then the CSS.
5. Put shared color and type names in one token block. The shell and the report use the same names for ink, line, up, down, and gap.
6. After the edit, rescore. If it is under 4, name the remaining tells and fix them before finishing.

## Hard limits

These outrank the look:

- Escape vendor and model text before it enters HTML. `dashboard.py` and `html_report.py` are high-risk.
- The layout must not imply the model chose the chance, the bias, or the action.
- A missing source stays a gap on the page.
- No new dependency, no icon font, no CSS framework, no remote font or stylesheet.
- The dashboard stays on `127.0.0.1`.
- Light and dark already exist on the report. Extend those tokens. Do not add a third theme.
- Do not weaken HTML escaping tests to land a visual change.

## Example

A ticker row that fails (score 2): a 14px rounded card, the symbol in brand red, three equal tiles labeled CHANCE / BIAS / ACTION in tracked small caps, a pill for the setup, Roboto everywhere.

The same row at 4: a hairline table row or a flat block. The symbol is ink. The setup is a serif sentence ("Up · Setup"). Under it, one mono line: `chance 62 · bias long · action stalk`. The invalidation is the next line, in the quieter ink. Blue or red appears only as a 2px rule on the side of that block.
