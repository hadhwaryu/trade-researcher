"""Shared visual tokens for the localhost shell and HTML report (desk-design).

One token block so board, workspace, and full card read as the same desk.
No remote fonts or CSS packages — local stacks only.

Hallmark restyle (Cobalt material on desk brand): cool paper, cobalt focus wash,
kept Iowan / Avenir / SF Mono and radius 2px.
"""

from __future__ import annotations

# Light + dark root tokens. Shell may embed only the light block; the report
# keeps prefers-color-scheme / data-theme overrides that alias the same names.
SHARED_ROOT = """
/* Hallmark · shape: app screen · genre: modern-minimal · theme: cobalt (brand fonts kept) · redesign: restyle
 * paper: cool near-white · accent: cobalt up · display: Iowan Old Style · body: Avenir Next
 * nav: kept shell · signature: callboard then Go/No · states: loading listed for owner; empty, full
 * axes: light/grotesk-sans/cool · posture: restrained · contrast: pass · v2.0.0
 * critique: P3 H4 E4 S3 R4 V3 · weakest: H, denser judgment actions and keyboard board
 * waive 19: em dash is the desk gap glyph, not decorative copy
 * waive 63: Bias · Action and Up · Setup are product vocabulary on the call line
 * waive cobalt CDN fonts and 8px radius: desk R8 + desk-design max 2px */
:root{
  color-scheme:light;
  --bg:#f7f8fa;--card:#ffffff;
  --ink:#141821;--ink-muted:#4a5568;--ink2:#4a5568;--ink3:#8b93a0;
  --line:#e2e6ee;
  --up:#2563c7;--down:#d64545;--good:#1a7a2e;--gap:#8b93a0;
  --blue:var(--up);--red:var(--down);
  --on-up:#ffffff;--ink-deep:#000000;
  --mid:#d5d9e2;--chip:#eef1f6;--vol:#b7d3f6;
  --brand:#c62828;--accent:var(--brand);--accent-soft:#e8eef9;
  --wash:color-mix(in srgb,var(--up) 10%,var(--card));
  --focus:var(--up);
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink) 14%,transparent);
  --font-call:"Iowan Old Style",Palatino,"Palatino Linotype",Georgia,serif;
  --font-ui:"Avenir Next","Helvetica Neue",sans-serif;
  --font-num:"SF Mono",ui-monospace,Menlo,monospace;
  --radius:2px;
  --dur-micro:120ms;--dur-short:220ms;
}
""".strip()

SHARED_DARK = """
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  color-scheme:dark;
  --bg:#12141a;--card:#1a1d26;
  --ink:#f2f4f8;--ink-muted:#b0b6c2;--ink2:#b0b6c2;--ink3:#7e8696;
  --line:#2c3140;
  --up:#5b8fef;--down:#e66767;--good:#3fae3f;--gap:#7e8696;
  --blue:var(--up);--red:var(--down);
  --on-up:#ffffff;--ink-deep:#000000;
  --mid:#4a5060;--chip:#242833;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#1e2a40;
  --wash:color-mix(in srgb,var(--up) 16%,var(--card));
  --focus:var(--up);
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink-deep) 40%,transparent);
}}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#12141a;--card:#1a1d26;
  --ink:#f2f4f8;--ink-muted:#b0b6c2;--ink2:#b0b6c2;--ink3:#7e8696;
  --line:#2c3140;
  --up:#5b8fef;--down:#e66767;--good:#3fae3f;--gap:#7e8696;
  --blue:var(--up);--red:var(--down);
  --on-up:#ffffff;--ink-deep:#000000;
  --mid:#4a5060;--chip:#242833;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#1e2a40;
  --wash:color-mix(in srgb,var(--up) 16%,var(--card));
  --focus:var(--up);
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink-deep) 40%,transparent);
}
""".strip()

TYPE_BASE = """
*{box-sizing:border-box}
html,body{overflow-x:clip}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:var(--font-ui);font-variant-numeric:tabular-nums}
.num,.call-metrics,table.callboard td,table.desk-board td,.stat .v,.head .p{
  font-family:var(--font-num);font-variant-numeric:tabular-nums}
.setup,.call,.verdict,.decision .setup{font-family:var(--font-call)}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
button:focus-visible,a:focus-visible,summary:focus-visible,tr.pick:focus-visible,
a.run:focus-visible,a.day:focus-visible{
  outline:2px solid var(--focus);outline-offset:2px
}
button:active:not(:disabled){transform:translateY(1px)}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
  button:active:not(:disabled){transform:none}
}
""".strip()
