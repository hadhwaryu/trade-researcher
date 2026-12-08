"""Shared visual tokens for the localhost shell and HTML report (heman-design).

One token block so board, workspace, and full card read as the same desk.
No remote fonts or CSS packages — local stacks only.
"""

from __future__ import annotations

# Light + dark root tokens. Shell may embed only the light block; the report
# keeps prefers-color-scheme / data-theme overrides that alias the same names.
SHARED_ROOT = """
/* Hallmark · checked: 2026-11-24 · genre: modern-minimal (inferred) · shape: app screen
 * floor: focus/overflow/token · waive 65 · cream paper + call serif locked in desk-design
 * built: the project · redesign: polish · v2.0.0 */
:root{
  color-scheme:light;
  --bg:#eee8dd;--card:#fcf9f3;
  --ink:#202326;--ink-muted:#485362;--ink2:#485362;--ink3:#626c77;
  --line:#d2c9bb;
  --up:#1f5fad;--down:#c62828;--good:#0b6b0b;--gap:#5c5b56;
  --blue:var(--up);--red:var(--down);
  --mid:#d2c9bb;--chip:#eae3d7;--vol:#b7d3f6;
  --brand:#a44423;--accent:var(--brand);--accent-soft:#f1ebe2;
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink) 12%,transparent);
  --focus-ring:2px solid var(--up);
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
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink) 18%,transparent);
  --focus-ring:2px solid var(--up);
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
  --shadow-tip:0 2px 8px color-mix(in srgb,var(--ink) 18%,transparent);
  --focus-ring:2px solid var(--up);
}
""".strip()

TYPE_BASE = """
*{box-sizing:border-box}
html{overflow-x:clip}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:var(--font-ui);font-size:16px;line-height:1.5;
  font-variant-numeric:tabular-nums;overflow-x:clip}
.num,.call-metrics,.stat .v,.head .p,td.num,td.mosaic{
  font-family:var(--font-num);font-variant-numeric:tabular-nums}
.setup,.decision .setup,td.setup{
  font-family:var(--font-call)}
h1,h2{text-wrap:balance}
h2,th,.k,.chip-k{letter-spacing:0;text-transform:none}
a:focus-visible,button:focus-visible,summary:focus-visible,
.shell-tabs .tab:focus-visible,a.run:focus-visible,a.day:focus-visible,
tr.desk-pick:focus-visible,tr.pick:focus-visible,
input:focus-visible{
  outline:var(--focus-ring);outline-offset:2px}
a:active,button:active,.shell-tabs .tab:active,a.run:active{
  opacity:.88}
.workspace-judgment .ticker-call,h2.ticker-call{
  font-family:var(--font-call);font-size:2.15rem;font-weight:650;
  line-height:1.1;margin:0;color:var(--ink)}
.workspace-judgment .decision.setup,p.decision.setup{
  font-family:var(--font-call);font-size:1.45rem;line-height:1.3;
  margin:8px 0 12px;max-width:40rem;color:var(--ink)}
.call-metrics{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}
.call-metrics .m{white-space:nowrap}
.call-metrics.call-highlight,.call-highlight{
  border:1px solid var(--line);border-left:2px solid var(--up);
  background:var(--accent-soft);padding:8px 12px;border-radius:var(--radius);
  list-style:none;margin:8px 0;font-weight:650;max-width:100%;overflow-wrap:anywhere}
.call-metrics.call-highlight .m{white-space:normal}
.workspace-judgment .kill-line,.kill-line{
  font-size:15px;line-height:1.45;margin:0 0 12px;color:var(--down);font-weight:600;
  max-width:42rem;list-style:none}
.workspace-judgment .kill-line b,.kill-line b{color:var(--down);font-weight:650}
.workspace-judgment .kill-line.muted,.kill-line.muted{color:var(--gap);font-weight:400}
.chart{border:1px solid var(--line);border-radius:var(--radius);padding:8px 8px 4px;background:var(--card)}
.chart .legend{font-size:13px;color:var(--ink-muted);margin:6px 2px 2px;line-height:1.4}
.chart-gap{color:var(--gap);font-size:14px;margin:8px 0}
.price-chart,.volume-chart{display:block;width:100%}
.story-mark{fill:var(--ink)}
@media (prefers-reduced-motion:reduce){
  a:active,button:active,.shell-tabs .tab:active,a.run:active{opacity:1}
}
""".strip()


REFERENCE_LAYOUT = """
.desk-masthead{
  display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;
  gap:8px 22px;border-bottom:2px solid var(--ink);padding:0 0 14px;
}
.desk-masthead .brand{
  font:650 clamp(1.8rem,4vw,2.75rem)/1.1 var(--font-call);margin:0;color:var(--ink);
}
.desk-masthead .brand span{color:var(--brand)}
.desk-masthead .meta{font:400 .82rem/1.5 var(--font-num);color:var(--ink-muted)}
.paper-panel{background:var(--card);border:1px solid var(--line);border-radius:var(--radius)}
.call-title,.call-lead .setup{
  font:650 clamp(1.8rem,4vw,3.1rem)/1.1 var(--font-call);
  margin:10px 0 12px;max-width:42rem;overflow-wrap:anywhere;
}
.call-title + .setup{font-size:1.25rem;line-height:1.25;margin:0 0 8px}
.call-lead .call-metrics.call-highlight{
  padding:0;border:0;background:none;margin:0 0 14px;color:var(--ink);
}
.call-lead .kill-line{color:var(--ink-muted);font-weight:400;margin-bottom:14px}
.workspace-scenarios{max-width:72rem}
.workspace-scenarios h2{font-size:1rem;margin:0 0 10px}
.scenario-path{
  display:grid;grid-template-columns:minmax(8rem,1fr) minmax(5rem,3fr) 3.5rem;
  gap:4px 14px;align-items:center;margin:0 0 10px;
}
.scenario-label{font:500 1rem/1.35 var(--font-call);overflow-wrap:anywhere}
.scenario-track{height:9px;background:var(--chip);border-radius:var(--radius);overflow:hidden}
.scenario-bar{height:100%}
.scenario-bar.up{background:var(--up);}
.scenario-bar.down{background:var(--down);}
.scenario-bar.flat{background:var(--ink3);}
.scenario-percent{font:650 .88rem/1.4 var(--font-num);text-align:right}
.scenario-path .muted{grid-column:1/-1;overflow-wrap:anywhere}
.scenario-gates{display:flex;flex-wrap:wrap;gap:4px 14px;margin:0 0 12px;font-size:.875rem}
@media (max-width:540px){
  .scenario-path{grid-template-columns:minmax(0,1fr) 3.5rem;gap:4px 8px}
  .scenario-label{grid-column:1/-1}
}
""".strip()
