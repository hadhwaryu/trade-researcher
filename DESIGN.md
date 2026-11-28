---
name: Trade Researcher Desk
description: One-operator paper desk — code call first, evidence second, hairline chrome.
colors:
  paper-ground: "#f3f2ee"
  paper-card: "#fffcf8"
  ink: "#141413"
  ink-muted: "#3c3c39"
  ink-quiet: "#5c5b56"
  hairline: "#d4d3cd"
  chip-well: "#e7e6e0"
  up: "#1f5fad"
  down: "#c62828"
  good: "#0b6b0b"
  gap: "#5c5b56"
  brand: "#c62828"
  volume: "#b7d3f6"
  paper-ground-dark: "#121211"
  paper-card-dark: "#1a1a19"
  ink-dark: "#f4f3ee"
  ink-muted-dark: "#c8c7bc"
  ink-quiet-dark: "#a4a398"
  hairline-dark: "#3a3a36"
  chip-well-dark: "#262624"
  up-dark: "#6aa7ef"
  down-dark: "#f08a88"
  good-dark: "#6dcc6d"
  gap-dark: "#a4a398"
  brand-dark: "#ef5350"
  volume-dark: "#1c5cab"
typography:
  display:
    fontFamily: "\"Iowan Old Style\", Palatino, \"Palatino Linotype\", Georgia, \"Liberation Serif\", \"DejaVu Serif\", serif"
    fontSize: "2.15rem"
    fontWeight: 650
    lineHeight: 1.1
    letterSpacing: "normal"
  headline:
    fontFamily: "\"Iowan Old Style\", Palatino, \"Palatino Linotype\", Georgia, \"Liberation Serif\", \"DejaVu Serif\", serif"
    fontSize: "1.45rem"
    fontWeight: 650
    lineHeight: 1.3
    letterSpacing: "normal"
  title:
    fontFamily: "\"Avenir Next\", \"Helvetica Neue\", \"Liberation Sans\", sans-serif"
    fontSize: "1.05rem"
    fontWeight: 650
    lineHeight: 1.4
    letterSpacing: "normal"
  body:
    fontFamily: "\"Avenir Next\", \"Helvetica Neue\", \"Liberation Sans\", sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "normal"
  label:
    fontFamily: "\"Avenir Next\", \"Helvetica Neue\", \"Liberation Sans\", sans-serif"
    fontSize: "13px"
    fontWeight: 650
    lineHeight: 1.35
    letterSpacing: "normal"
  mono:
    fontFamily: "\"SF Mono\", ui-monospace, Menlo, \"Cascadia Mono\", \"Liberation Mono\", \"DejaVu Sans Mono\", monospace"
    fontSize: "1rem"
    fontWeight: 650
    lineHeight: 1.4
    letterSpacing: "normal"
rounded:
  sm: "2px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "14px"
  lg: "18px"
  xl: "22px"
  section: "28px"
components:
  button-quiet:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
  button-quiet-hover:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink}"
  button-ask:
    backgroundColor: "{colors.paper-ground}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-ask-hover:
    backgroundColor: "{colors.paper-ground}"
    textColor: "{colors.ink}"
  button-nav-active:
    backgroundColor: "color-mix(in srgb, #1f5fad 8%, #fffcf8)"
    textColor: "{colors.up}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
  input-ask:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
  call-highlight:
    backgroundColor: "{colors.chip-well}"
    textColor: "{colors.ink}"
    typography: "{typography.mono}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
  mosaic-chip:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0 0 8px"
  chart-panel:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.sm}"
    padding: "8px 8px 4px"
  shell-tab:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    typography: "{typography.label}"
    padding: "10px 2px 12px"
  shell-tab-active:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    padding: "10px 2px 12px"
---

# Design System: Trade Researcher Desk

## Overview

**Creative North Star: "The Loud Call Desk"**

Trade Researcher is a single-operator localhost research desk. The visual system makes the code-owned call — ticker, setup, chance / bias / action, kill — the loudest thing on screen, then lets evidence (mosaic, scenarios, price path) follow without competing chrome. Paper ground and card surfaces, ink hierarchy, and hairline structure do the work; color is semantic (up / down / pass / gap), not decorative.

Density stays high and chrome stays quiet. Local serif / sans / mono stacks only — no remote fonts or CSS packages. Shell and full card share one token block so board, workspace, and report read as the same desk.

Confirmed visual rejections: equal-weight card grids, filled pill chrome, uppercase tracked section labels, brand red on tickers or scores, and chart chrome that hides the price path.

**Key Characteristics:**
- Call-first hierarchy: serif ticker + setup, highlighted mono metrics, kill before evidence
- Paper + ink + hairline structure; `--radius: 2px` everywhere interactive
- Three faces: call serif, UI sans, tabular mono numbers
- Brand red once — product name only; semantic colors for market meaning
- Flat surfaces; the only shadow is the chart tooltip tip

## Colors

Warm paper neutrals with a cool ink stack; semantic blues / reds / greens carry market meaning. Brand red matches light `--down` but is reserved for the product name.

### Primary
- **Brand Red** (`#c62828` light / `#ef5350` dark): Product name in the shell header only. Never on ticker symbols, chance, bias, action, or chart marks.

### Secondary
- **Up Blue** (`#1f5fad` / `#6aa7ef`): Bullish lean, positive table cells, links, focus ring, call-highlight left edge, active card-nav border.
- **Down Red** (`#c62828` / `#f08a88`): Bearish lean, kill / Invalidated emphasis, negative cells. Distinct role from brand even when light hex matches.

### Tertiary
- **Good Green** (`#0b6b0b` / `#6dcc6d`): Pass / check marks only.
- **Gap Ink** (`#5c5b56` / `#a4a398`): Missing sources, muted kill when not invalidated, chart gap copy — never silent omission.

### Neutral
- **Paper Ground** (`#f3f2ee` / `#121211`): Page and shell background (`--bg`).
- **Paper Card** (`#fffcf8` / `#1a1a19`): Chart panels, inputs, bordered story details (`--card`).
- **Ink** (`#141413` / `#f4f3ee`): Primary text and ticker symbols (`--ink`).
- **Ink Muted** (`#3c3c39` / `#c8c7bc`): Meta, labels, captions (`--ink-muted` / `--ink2`).
- **Ink Quiet** (`#5c5b56` / `#a4a398`): Tertiary labels and scenario-flat bars (`--ink3`).
- **Hairline** (`#d4d3cd` / `#3a3a36`): Borders and section rules (`--line` / `--mid`).
- **Chip Well** (`#e7e6e0` / `#262624`): Runs-pane wash, call-highlight fill, code chips (`--chip` / `--accent-soft`).
- **Volume Tint** (`#b7d3f6` / `#1c5cab`): Volume bars under the price path (`--vol`).

### Named Rules
**The Once-Red Rule.** Brand red appears at most once on a surface — the product name. Ticker ink stays `--ink`; market meaning uses `--up` / `--down` / `--good` / `--gap`.

**The Gap Is Visible Rule.** A missing source uses `--gap` (or an explicit gap message), never empty chrome that looks like silence.

## Typography

**Display Font:** Iowan Old Style (with Palatino / Georgia / Liberation Serif)
**Body Font:** Avenir Next (with Helvetica Neue / Liberation Sans)
**Label/Mono Font:** SF Mono / ui-monospace (with Menlo / Cascadia / Liberation Mono)

**Character:** Call serif carries judgment voice; UI sans runs the desk chrome; mono locks chance, bias, action, and prices into scannable columns. Sentence case everywhere — no tracked uppercase labels.

### Hierarchy
- **Display** (650, 2.15rem workspace / ~34px card head / 28–32px card judgment, line-height ~1.1): Ticker and loud call headings — `--font-call`, always `--ink`.
- **Headline** (650, 1.45rem workspace setup / ~22–28px card setup/call, line-height 1.2–1.3): Setup sentence; max-width ~40rem.
- **Title** (650, ~1.05rem–16px): Shell section titles, workspace `h2`, board sticky headers stay smaller muted labels (13px).
- **Body** (400, 16px, line-height 1.5–1.55): Shell and card prose; reading measure ~42–46rem on card story.
- **Label** (650, 13–15px, letter-spacing 0, sentence case): Table headers, chip keys, tab labels — never uppercase tracking.
- **Mono** (650, ~1rem metrics / tabular nums): `.call-metrics`, `.num`, prices, overview stats — `--font-num` + `tabular-nums`.

### Named Rules
**The Three-Face Rule.** Judgment copy uses call serif; chrome and prose use UI sans; every decision number and price uses mono. Do not mix roles for decoration.

**The Sentence-Case Rule.** Headings, `th`, `.k`, and `.chip-k` keep `letter-spacing: 0` and `text-transform: none`.

## Layout

Shell: column flex — header (14px 22px), tab strip (0 22px), then content. Desk grid is `232px` runs pane + main; at `max-width: 820px` it stacks (runs pane max-height ~28vh). Main pane padding `18px 22px 48px`.

Command board (call sheet) columns: `# · Ticker · Price · Today · Decision · Chance · Gaps · Why`. No Bias/Action columns; mosaic cues are not under the ticker cell. Ticker click opens the lean workspace first; **Open full card** is an explicit link (iframe embed is not the default). Chance cells use `usable N%` / `raw N%` on board, workspace, and card metrics.

Workspace first read: ticker → setup → highlighted call-metrics → kill / Invalidated → mosaic and later sections, each separated by a hairline and ~28px section rhythm. Mosaic is `repeat(auto-fill, minmax(148px, 1fr))` with gap `14px 18px`. Card reading column centers at `max-width: 1080px` (story ~46rem); embed mode drops the max-width so the iframe fills the pane. Card two-column blocks collapse at `720px`.

Spacing rhythm observed: 4 / 8 / 14 / 18 / 22 / 28px — prefer these over inventing new steps.

## Elevation & Depth

Flat by default. Depth comes from paper vs chip-well wash, 1px hairlines, and the 2px left rules on call-highlight and decision blocks — not stacked shadows or glass.

### Shadow Vocabulary
- **Tooltip tip** (`box-shadow: var(--shadow-tip)` → `0 2px 8px` ink at 12% light / 18% dark): Chart hover tip only.

### Named Rules
**The Flat Desk Rule.** No ambient card shadows. The only lift is `--shadow-tip` on the price-chart tooltip.

## Shapes

Near-square corners: `--radius: 2px` on buttons, inputs, call-highlight, chart frame, tiles, and story details. Structural blocks (watchbox, massive, outlook, decision, mosaic chips) use `border-radius: 0` with hairline top/bottom or left rules. Timeline markers are 10px circles — the only full roundels, as path dots, not chrome.

### Named Rules
**The Two-Pixel Rule.** Interactive and framed surfaces use `--radius: 2px`. Do not introduce 8px+ soft cards or pill capsules.

## Components

Quiet controls, loud call. Surfaces are hairline-framed or rule-separated; nothing competes with ticker / metrics / kill.

### Buttons
- **Shape:** 2px radius; 1px `--line` border; `--card` or `--bg` fill
- **Quiet (card-nav / card actions):** padding `7px 12px`, weight 600–650; hover darkens border to `--up` / `--blue`
- **Ask (shell):** padding `8px 14px` on `--bg`; hover border `--ink`
- **Active card-nav:** `--up` border + text; soft wash `color-mix(in srgb, var(--up) 8%, var(--card))`
- **Text actions (follow toggle):** underline, `--up`, no box
- **Active press:** opacity `.88` (disabled under `prefers-reduced-motion`)

### Chips / Mosaic cues
- **Style:** Not filled pills. Workspace mosaic: transparent block, bottom hairline, muted 13px key over 15px value. Board rows stay call-sheet only (no mosaic-under).
- **Gap state:** `.chip.gap` uses `--gap` color
- **Lean labels (`.pill` class):** Transparent background, padding `1px 0` — color only via `--up` / `--down` / muted; do not restyle into capsule chrome

### Cards / Containers
- **Corner Style:** 2px on framed panels; 0 on rule-separated sections
- **Background:** Transparent sections on `--bg`; charts and details on `--card`
- **Shadow Strategy:** None at rest (see Elevation)
- **Border:** 1px `--line`; call-highlight adds 2px left `--up`
- **Internal Padding:** Chart `8px 8px 4px`; call-highlight `8px 12px`; section padding-bottom ~8px before hairline

### Inputs / Fields
- **Style:** `--card` fill, 1px `--line`, 2px radius, 15px UI type, padding `8px 10px`
- **Focus:** `outline: var(--focus-ring)` (`2px solid var(--up)`), offset 2px
- **Ask row:** flex wrap; textarea flex `1 1 16rem`

### Navigation
- **Shell tabs:** Muted 15px weight 650; 2px transparent bottom border; active uses `--ink` border; hover ink
- **Runs list:** Transparent rows; active = 2px left `--ink` + `--card` fill; day labels muted until active
- **Card chapter nav:** Sticky on `--bg` with bottom hairline; quiet buttons as above

### Call highlight (signature)
Mono metrics row inside a chip-well panel, 1px hairline + 2px `--up` left edge, weight 650. Workspace and card judgment both use `.call-metrics.call-highlight` so chance / bias / action read as one unit.

### Chart panel (signature)
`--card` frame, 1px hairline, 2px radius. Price path and volume are the content; legend/caption sentence-case at 12–13px muted. Story marks fill `--ink`. Gap copy uses `--gap` when history is missing. Tooltip uses `--shadow-tip` only while hovering.

### Kill line (signature)
When invalidated: `--down`, weight 600–650, “Invalidated if” bolded. When quiet/muted: `--gap` or muted ink at weight 400 so kill does not scream twice under Watch.

## Do's and Don'ts

### Do:
- **Do** lead workspace and card judgment with serif ticker → serif setup → highlighted mono call-metrics → kill, then mosaic/evidence.
- **Do** keep brand red on the shell product name only; keep tickers in `--ink`.
- **Do** use `--up` / `--down` / `--good` / `--gap` for market and coverage meaning.
- **Do** separate sections with 1px `--line` hairlines and the 4–28px spacing rhythm.
- **Do** show chart path, axes, volume, named story marks, and a sentence-case caption — or an explicit gap message.

### Don't:
- **Don't** build equal-weight card grids or dashboard tile walls that compete with the call.
- **Don't** ship filled pill / capsule chrome (even if a legacy `.pill` class name remains — keep it color-only).
- **Don't** uppercase-track labels or add eyebrow/kicker strips above headings.
- **Don't** put brand red on scores, tickers, or chart decoration.
- **Don't** add ambient shadows, soft 8px+ radii, remote fonts, or chart UI that obscures the price path.
