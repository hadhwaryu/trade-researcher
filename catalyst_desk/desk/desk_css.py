"""Shared visual tokens for the localhost shell and HTML report (desk-design).

One token block so board, workspace, and full card read as the same desk.
No remote fonts or CSS packages — local stacks only.
"""

from __future__ import annotations

# Light + dark root tokens. Shell may embed only the light block; the report
# keeps prefers-color-scheme / data-theme overrides that alias the same names.
SHARED_ROOT = """
:root{
  color-scheme:light;
  --bg:#f3f2ee;--card:#fffcf8;
  --ink:#141413;--ink-muted:#3c3c39;--ink2:#3c3c39;--ink3:#5c5b56;
  --line:#d4d3cd;
  --up:#1f5fad;--down:#c62828;--good:#0b6b0b;--gap:#5c5b56;
  --blue:var(--up);--red:var(--down);
  --mid:#d4d3cd;--chip:#e7e6e0;--vol:#b7d3f6;
  --brand:#c62828;--accent:var(--brand);--accent-soft:#e7e6e0;
  --font-call:"Iowan Old Style",Palatino,"Palatino Linotype",Georgia,"Liberation Serif","DejaVu Serif",serif;
  --font-ui:"Avenir Next","Helvetica Neue","Liberation Sans",sans-serif;
  --font-num:"SF Mono",ui-monospace,Menlo,"Cascadia Mono","Liberation Mono","DejaVu Sans Mono",monospace;
  --radius:2px;
}
""".strip()

SHARED_DARK = """
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  color-scheme:dark;
  --bg:#121211;--card:#1a1a19;
  --ink:#f4f3ee;--ink-muted:#c8c7bc;--ink2:#c8c7bc;--ink3:#a4a398;
  --line:#3a3a36;
  --up:#6aa7ef;--down:#f08a88;--good:#6dcc6d;--gap:#a4a398;
  --blue:var(--up);--red:var(--down);
  --mid:#4a4a46;--chip:#262624;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#262624;
}}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#121211;--card:#1a1a19;
  --ink:#f4f3ee;--ink-muted:#c8c7bc;--ink2:#c8c7bc;--ink3:#a4a398;
  --line:#3a3a36;
  --up:#6aa7ef;--down:#f08a88;--good:#6dcc6d;--gap:#a4a398;
  --blue:var(--up);--red:var(--down);
  --mid:#4a4a46;--chip:#262624;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#262624;
}
""".strip()

TYPE_BASE = """
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:var(--font-ui);font-size:16px;line-height:1.5;
  font-variant-numeric:tabular-nums}
.num,.call-metrics,.stat .v,.head .p,td.num,td.mosaic{
  font-family:var(--font-num);font-variant-numeric:tabular-nums}
.setup,.call,.verdict,.decision .setup,.head .t,.ticker-call,td.setup{
  font-family:var(--font-call)}
h2,th,.k,.chip-k{letter-spacing:0;text-transform:none}
""".strip()
