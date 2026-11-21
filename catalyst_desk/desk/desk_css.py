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
  --bg:#ffffff;--card:#ffffff;
  --ink:#0b0b0b;--ink-muted:#4a4a4a;--ink2:#4a4a4a;--ink3:#8a8a8a;
  --line:#e8e8e8;
  --up:#2a78d6;--down:#e34948;--good:#008300;--gap:#8a8a8a;
  --blue:var(--up);--red:var(--down);
  --mid:#d9d8d3;--chip:#f5f5f5;--vol:#b7d3f6;
  --brand:#c62828;--accent:var(--brand);--accent-soft:#f3f3f1;
  --font-call:"Iowan Old Style",Palatino,"Palatino Linotype",Georgia,serif;
  --font-ui:"Avenir Next","Helvetica Neue",sans-serif;
  --font-num:"SF Mono",ui-monospace,Menlo,monospace;
  --radius:2px;
}
""".strip()

SHARED_DARK = """
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  color-scheme:dark;
  --bg:#121211;--card:#1a1a19;
  --ink:#fff;--ink-muted:#c3c2b7;--ink2:#c3c2b7;--ink3:#8f8e86;
  --line:#2e2e2b;
  --up:#3987e5;--down:#e66767;--good:#3fae3f;--gap:#8f8e86;
  --blue:var(--up);--red:var(--down);
  --mid:#4a4a46;--chip:#262624;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#262624;
}}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#121211;--card:#1a1a19;
  --ink:#fff;--ink-muted:#c3c2b7;--ink2:#c3c2b7;--ink3:#8f8e86;
  --line:#2e2e2b;
  --up:#3987e5;--down:#e66767;--good:#3fae3f;--gap:#8f8e86;
  --blue:var(--up);--red:var(--down);
  --mid:#4a4a46;--chip:#262624;--vol:#1c5cab;
  --brand:#ef5350;--accent:var(--brand);--accent-soft:#262624;
}
""".strip()

TYPE_BASE = """
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:var(--font-ui);font-variant-numeric:tabular-nums}
.num,.call-metrics,table.callboard td,table.desk-board td,.stat .v,.head .p{
  font-family:var(--font-num);font-variant-numeric:tabular-nums}
.setup,.call,.verdict,.decision .setup{font-family:var(--font-call)}
""".strip()
