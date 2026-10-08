"""The run as a page to read: one story card per ticker, opened in the browser.

Each card tells the catalyst the way a person would: what happened, where it is
showing up (news, filings, StockTwits, Reddit, X, options, consumers) and how
loudly, when it showed up, whether it is real, what the price has done (a chart
with the news days marked), and what to expect. Every number comes from the run;
the page only arranges it. Self-contained: no scripts or fonts from elsewhere.
"""

from __future__ import annotations

import json
from datetime import datetime
from html import escape

from .outlook import _NY, _REAL, CATALYST_TYPES

_CSS = """
:root{color-scheme:light;--bg:#f6f5f2;--card:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--ink3:#8a8984;--line:#e4e2dc;
--blue:#2a78d6;--red:#e34948;--mid:#d9d8d3;--good:#008300;--chip:#efeee9;--vol:#b7d3f6}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#121211;--card:#1a1a19;
--ink:#fff;--ink2:#c3c2b7;--ink3:#8f8e86;--line:#2e2e2b;--blue:#3987e5;--red:#e66767;--mid:#4a4a46;--good:#3fae3f;
--chip:#262624;--vol:#1c5cab}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#121211;--card:#1a1a19;--ink:#fff;--ink2:#c3c2b7;--ink3:#8f8e86;
--line:#2e2e2b;--blue:#3987e5;--red:#e66767;--mid:#4a4a46;--good:#3fae3f;--chip:#262624;--vol:#1c5cab}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,
BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}main{max-width:1040px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:22px;margin:0 0 4px;font-weight:650}h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);
margin:22px 0 8px}.muted{color:var(--ink2)}.small{font-size:13px}a{color:var(--blue)}
.summary{display:grid;gap:8px;margin:16px 0 8px}.row{display:grid;grid-template-columns:70px 1fr auto;gap:12px;
align-items:center;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;
text-decoration:none;color:inherit}.row b{font-size:16px}
.row .pills{display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end;align-items:center}
details.appendix{margin:28px 0 8px;border:1px solid var(--line);border-radius:10px;padding:10px 14px;
background:var(--card)}details.appendix>summary{font-weight:600;color:var(--ink);list-style:none}
details.appendix>summary::-webkit-details-marker{display:none}
details.appendix>summary::before{content:"▸ ";color:var(--ink3)}
details.appendix[open]>summary::before{content:"▾ "}
.watchbox{margin:10px 0 4px;border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--chip)}
.watchbox summary{color:var(--ink);font-weight:600}
.related{display:flex;flex-wrap:wrap;gap:8px 14px;margin:8px 0 4px;font-size:13px}
.related a{text-decoration:none}.related a:hover{text-decoration:underline}
.recipe{font-size:12px;color:var(--ink2);margin:2px 0 8px}
.pill{display:inline-block;border-radius:999px;padding:2px 10px;font-size:13px;font-weight:600;background:var(--chip)}
.pill.down{color:var(--red)}.pill.up{color:var(--blue)}.pill.none{color:var(--ink2)}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin:22px 0}
.head{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline}.head .t{font-size:26px;font-weight:700}
.head .n{color:var(--ink2)}.head .p{font-size:20px;font-weight:600;margin-left:auto}
.call{font-size:20px;font-weight:650;margin:12px 0 6px}.lead{font-size:16px;margin:8px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px}
.tile{border:1px solid var(--line);border-radius:10px;padding:10px 12px}.tile.off{opacity:.55}
.tile .k{font-size:12px;color:var(--ink2);text-transform:uppercase;letter-spacing:.05em}
.tile .v{font-size:20px;font-weight:650;margin:2px 0}.tile .s{font-size:13px;color:var(--ink2)}
ul.list{margin:0;padding-left:18px}ul.list li{margin:3px 0}
.timeline{list-style:none;margin:0;padding:0;border-left:2px solid var(--line)}.timeline li{position:relative;
padding:3px 0 3px 16px}.timeline li:before{content:"";position:absolute;left:-6px;top:11px;width:10px;height:10px;
border-radius:50%;background:var(--card);border:2px solid var(--ink3)}.timeline li.hard:before{border-color:var(--blue)}
.timeline .w{color:var(--ink2);font-size:13px;display:inline-block;min-width:118px}
.check{display:grid;grid-template-columns:22px 1fr auto;gap:8px;padding:4px 0;border-bottom:1px solid var(--line)}
.check .ok{color:var(--good);font-weight:700}.check .no{color:var(--ink3)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media (max-width:720px){.grid2{grid-template-columns:1fr}
.head .p{margin-left:0}.row{grid-template-columns:60px 1fr}.row .pill{grid-column:2}}
svg text{fill:var(--ink2);font-size:11px}.chart{position:relative}.tip{position:absolute;pointer-events:none;
background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 9px;font-size:12px;
box-shadow:0 2px 8px rgba(0,0,0,.12);display:none;max-width:260px}.tip b{font-size:13px}
.legend{font-size:12px;color:var(--ink2);margin-top:4px}.sw{display:inline-block;width:10px;height:10px;
border-radius:2px;vertical-align:-1px;margin:0 4px 0 10px}
.hist{margin:4px 0;font-size:14px}.hist b{font-weight:650}.call-line{margin:8px 0 4px;font-size:15px}
ul.scen{margin:8px 0 0;padding-left:18px}ul.scen li{margin:6px 0;line-height:1.4}
.outlook{margin:8px 0 0;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--chip)}
.outlook>p.bridge{margin:0 0 10px}.outlook h2{margin-top:14px}.outlook h2:first-of-type{margin-top:0}
details{margin-top:10px}summary{cursor:pointer;color:var(--ink2)}
.decision{border:1px solid var(--line);border-left:6px solid var(--ink3);border-radius:12px;padding:14px 16px;
margin:12px 0}.decision.up{border-left-color:var(--blue)}.decision.down{border-left-color:var(--red)}
.decision .setup{font-size:24px;font-weight:700;margin-bottom:8px}.decision.up .setup{color:var(--blue)}
.decision.down .setup{color:var(--red)}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
gap:10px;margin-bottom:10px}.stat .k{font-size:12px;color:var(--ink2);text-transform:uppercase;letter-spacing:.05em}
.stat .v{font-size:20px;font-weight:650}.stat .s{font-size:12px;color:var(--ink2)}
table.board{width:100%;border-collapse:collapse}table.board td{padding:6px 8px;border-bottom:1px solid var(--line);
vertical-align:top}table.board tr.off{opacity:.55}td.arrow{width:28px;font-size:18px;font-weight:700;color:var(--ink3)}
td.arrow.up{color:var(--blue)}td.arrow.down{color:var(--red)}
.recipe{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;background:var(--chip);border:1px solid var(--line);
border-radius:8px;padding:8px 10px;margin:8px 0 4px;color:var(--ink2);line-height:1.45}
.subs{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 2px}.sub{background:var(--chip);border:1px solid var(--line);
border-radius:999px;padding:2px 9px;font-size:12px;font-weight:600}.sub b{font-weight:700}
.related{display:flex;flex-wrap:wrap;gap:10px 14px;margin:8px 0 2px;font-size:13px}
.related a{font-weight:600}.street-box,.statements{border:1px solid var(--line);border-radius:10px;padding:10px 12px;
margin:10px 0;background:var(--card)}.street-box .v,.statements .v{font-size:16px;font-weight:650;margin:2px 0 4px}
.statements li{margin:4px 0}.na{color:var(--ink3)}
.social{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:12px 0;background:var(--card)}
.social h2{margin-top:0}.social .related{margin-top:10px}
.massive{border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:12px 0;background:var(--chip)}
.massive .tape{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:8px 0 10px}
.massive .tag{display:inline-block;background:var(--card);border:1px solid var(--line);border-radius:4px;
padding:0 6px;font-size:11px;font-weight:650;margin-right:4px;color:var(--ink2)}
.massive .story{margin:4px 0;font-size:13px}.massive .story .meta{color:var(--ink3);font-size:12px}
"""

_JS = """
document.querySelectorAll('.chart[data-points]').forEach(function(box){
  var pts=JSON.parse(box.dataset.points),svg=box.querySelector('svg'),tip=box.querySelector('.tip'),
      hair=svg.querySelector('.hair'),dot=svg.querySelector('.hov');
  function show(e){var r=svg.getBoundingClientRect(),x=(e.clientX-r.left)*svg.viewBox.baseVal.width/r.width,
      best=pts[0];pts.forEach(function(p){if(Math.abs(p.x-x)<Math.abs(best.x-x))best=p});
    hair.setAttribute('x1',best.x);hair.setAttribute('x2',best.x);hair.style.display='';
    dot.setAttribute('cx',best.x);dot.setAttribute('cy',best.y);dot.style.display='';
    tip.textContent='';var b=document.createElement('b');b.textContent=best.c;tip.appendChild(b);
    tip.appendChild(document.createTextNode(' '+best.d+' · '+best.chg));
    (best.ev||[]).forEach(function(t){var d=document.createElement('div');d.textContent=t;tip.appendChild(d)});
    tip.style.display='block';var left=(best.x/svg.viewBox.baseVal.width)*r.width;
    tip.style.left=Math.min(left+12,r.width-200)+'px';tip.style.top='8px';}
  function hide(){tip.style.display='none';hair.style.display='none';dot.style.display='none'}
  svg.addEventListener('pointermove',show);svg.addEventListener('pointerleave',hide);
});
"""

_HARD = {"primary", "wire", "flag"}


def _money(v) -> str:
    v = float(v or 0)
    return f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K" if v >= 1e3 else f"${v:,.0f}"


# ---------------------------------------------------------------- charts

def price_chart(history: list, moments: list, width: int = 640, height: int = 210) -> str:
    """The last 3 months' closes, with the days the story showed up marked; volume underneath, on its own axis."""
    if len(history) < 5:
        return '<p class="muted small">No price history to chart.</p>'
    closes = [c for _, c, _ in history]
    lo, hi = min(closes), max(closes)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    left, right, top, bottom = 8, 52, 10, 22
    w, h = width - left - right, height - top - bottom
    step = w / (len(history) - 1)

    def x(i):
        return left + i * step

    def y(c):
        return top + h * (1 - (c - lo) / (hi - lo))

    events: dict[str, list[str]] = {}
    for m in moments:
        day = (m.at.astimezone(_NY).date() if m.timed else m.at.date()).isoformat()
        if m.kind in _HARD or m.kind == "media":
            events.setdefault(day, []).append(f"{m.source}: {m.text[:90]}")
    dates = [d for d, _, _ in history]
    points, marks = [], []
    for i, (d, c, _) in enumerate(history):
        prev = history[i - 1][1] if i else c
        evs = events.get(d, [])
        points.append({"x": round(x(i), 1), "y": round(y(c), 1), "c": f"${c:,.2f}", "d": d,
                       "chg": f"{100 * (c / prev - 1):+.1f}%", "ev": evs[:3]})
        if evs:
            marks.append(f'<circle cx="{x(i):.1f}" cy="{y(c):.1f}" r="4.5" fill="var(--ink)" '
                         f'stroke="var(--card)" stroke-width="2"/>')
    # Events after the last bar (today, before the close) sit on the last point.
    late = [e for d, evs in events.items() if d > dates[-1] for e in evs]
    if late:
        points[-1]["ev"] = (points[-1]["ev"] + late)[:3]
        marks.append(f'<circle cx="{x(len(history) - 1):.1f}" cy="{y(closes[-1]):.1f}" r="4.5" fill="var(--ink)" '
                     f'stroke="var(--card)" stroke-width="2"/>')
    path = "M" + " L".join(f"{x(i):.1f},{y(c):.1f}" for i, c in enumerate(closes))
    grid = "".join(f'<line x1="{left}" x2="{left + w}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--line)"/>'
                   f'<text x="{left + w + 6}" y="{y(v) + 4:.1f}">${v:,.2f}</text>'
                   for v in (lo + pad, (lo + hi) / 2, hi - pad))
    ticks = "".join(f'<text x="{x(i):.1f}" y="{height - 6}" text-anchor="{a}">{dates[i][5:]}</text>'
                    for i, a in ((0, "start"), (len(dates) // 2, "middle"), (len(dates) - 1, "end")))
    price_svg = (f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" aria-label="Closing price, last '
                 f'{len(history)} sessions">{grid}{ticks}<path d="{path}" fill="none" stroke="var(--blue)" '
                 f'stroke-width="2" stroke-linejoin="round"/>{"".join(marks)}'
                 f'<line class="hair" y1="{top}" y2="{top + h}" stroke="var(--ink3)" style="display:none"/>'
                 f'<circle class="hov" r="4" fill="var(--blue)" stroke="var(--card)" stroke-width="2" '
                 f'style="display:none"/></svg>')
    vols = [v for _, _, v in history]
    vmax = max(vols) or 1
    vh = 46
    bw = max(step - 2, 1)
    bars = "".join(f'<rect x="{x(i) - bw / 2:.1f}" y="{vh - vh * v / vmax:.1f}" width="{bw:.1f}" '
                   f'height="{max(vh * v / vmax, 1):.1f}" rx="1" fill="var(--vol)"/>' for i, v in enumerate(vols))
    vol_svg = (f'<svg viewBox="0 0 {width} {vh + 4}" width="100%" role="img" aria-label="Daily volume">{bars}'
               f'<text x="{left + w + 6}" y="12">volume</text></svg>')
    return (f'<div class="chart" data-points="{escape(json.dumps(points))}">{price_svg}<div class="tip"></div></div>'
            f'{vol_svg}<div class="legend">Line: closing price. <span class="sw" style="background:var(--ink);'
            f'border-radius:50%"></span>a day the story showed up (hover for what). Bars: shares traded.</div>')


def _lean_line(up: int, down: int) -> str:
    """One plain sentence for the desk's fall/rise skew."""
    if up >= down + 8:
        return f"more likely up than down ({up}% / {down}%)"
    if down >= up + 8:
        return f"more likely down than up ({down}% / {up}%)"
    if up > down:
        return f"slightly more likely up than down ({up}% / {down}%)"
    if down > up:
        return f"slightly more likely down than up ({down}% / {up}%)"
    return f"no clear lean ({up}% up / {down}% down)"


def odds_bar(k: dict, by: str) -> str:
    """Fall / flat / rise as one bar, with a plain desk-call summary above it."""
    up, down = k["p_up_pct"], k["p_down_pct"]
    flat = max(100 - up - down, 0)
    segs = [(down, "var(--red)", f"Fall {down}%"), (flat, "var(--mid)", f"Flat {flat}%"),
            (up, "var(--blue)", f"Rise {up}%")]
    parts, xpos = [], 0.0
    for pct, color, _ in segs:
        if pct:
            parts.append(f'<rect x="{xpos + 1:.1f}" y="0" width="{max(pct * 6 - 2, 1):.1f}" height="16" rx="4" '
                         f'fill="{color}"/>')
        xpos += pct * 6
    labels = " · ".join(t for p, _, t in segs if p)
    return (f'<p class="call-line"><b>Desk call by {escape(by)}:</b> {_lean_line(up, down)}.</p>'
            f'<svg viewBox="0 0 600 16" width="100%" height="16" preserveAspectRatio="none" role="img" '
            f'aria-label="{labels}">{"".join(parts)}</svg>'
            f'<div class="legend">{labels} (averaged over the desk\'s runs)</div>')


def range_bar(price: dict, h: int, label: str) -> str:
    """What the stock usually did after weeks like this: the middle half as a bar, the typical move as a tick."""
    if not price.get(f"similar_{h}d_n"):
        why = ("too new a listing to tell" if price.get("similar_short_history_days")
               else "no week like this in its history" if price.get("similar_history_years") else "no history")
        return f'<div class="tile off"><div class="k">{label}</div><div class="s">{why}</div></div>'
    med, p25, p75 = (price[f"similar_{h}d_{k}_pct"] for k in ("median", "p25", "p75"))
    up = price[f"similar_{h}d_up_pct"]
    span = max(abs(p25), abs(p75), 1) * 1.25

    def sx(v):
        return 150 + 140 * v / span

    bar = (f'<svg viewBox="0 0 300 34" width="100%" role="img" aria-label="Half the time between {p25:+.1f}% and '
           f'{p75:+.1f}%, typical {med:+.1f}%"><line x1="150" x2="150" y1="2" y2="26" stroke="var(--ink3)"/>'
           f'<rect x="{sx(p25):.1f}" y="8" width="{max(sx(p75) - sx(p25), 2):.1f}" height="12" rx="4" '
           f'fill="var(--blue)" opacity=".35"/><rect x="{sx(med) - 1.5:.1f}" y="4" width="3" height="20" rx="1.5" '
           f'fill="var(--ink)"/><text x="{sx(p25):.1f}" y="33" text-anchor="middle">{p25:+.1f}%</text>'
           f'<text x="{sx(p75):.1f}" y="33" text-anchor="middle">{p75:+.1f}%</text></svg>')
    return (f'<div class="tile"><div class="k">{label}</div><div class="v">{med:+.1f}% typical</div>{bar}'
            f'<div class="s">Rose {up}% of the time after the {price[f"similar_{h}d_n"]} past weeks most like this '
            f'one; half the time between {p25:+.1f}% and {p75:+.1f}%.</div></div>')


def history_line(price: dict, h: int, label: str) -> str:
    """One plain sentence: what this stock usually did after similar weeks."""
    if not price.get(f"similar_{h}d_n"):
        why = ("too new a listing to tell" if price.get("similar_short_history_days")
               else "no week like this in its history" if price.get("similar_history_years") else "no history")
        return f'<p class="hist"><b>{escape(label)}:</b> <span class="muted">{escape(why)}</span></p>'
    med = price[f"similar_{h}d_median_pct"]
    p25, p75 = price[f"similar_{h}d_p25_pct"], price[f"similar_{h}d_p75_pct"]
    up = price[f"similar_{h}d_up_pct"]
    typ = f"usually about flat ({med:+.1f}%)" if abs(med) < 0.5 else f"usually about {med:+.1f}%"
    if up >= 55:
        chance = f"up more often than not ({up}%)"
    elif up <= 45:
        chance = f"up only {up}% of the time"
    else:
        chance = f"up about half the time ({up}%)"
    return (f'<p class="hist"><b>{escape(label)}:</b> {typ}; {chance}. '
            f'Often between {p25:+.1f}% and {p75:+.1f}%.</p>')


def scenario_list(call: dict, k: dict) -> str:
    """Scenarios as if → then, so they read as paths rather than a second forecast widget."""
    scenarios = call.get("scenarios") or []
    if not scenarios:
        return ""
    probs = k.get("scenario_probabilities") or [s.get("probability_pct", 0) for s in scenarios]
    items = []
    for s, p in sorted(zip(scenarios, probs, strict=False), key=lambda x: -x[1]):
        trigger = (s.get("trigger") or "").strip() or (s.get("name") or "this path")
        name = s.get("name") or ""
        move = float(s.get("move_pct") or 0)
        suffix = f" — {escape(name)}" if name and name.lower() not in trigger.lower() else ""
        items.append(f'<li><b>If {escape(trigger)}</b> → about {move:+g}% ({p}%){suffix}</li>')
    return f'<ul class="list scen">{"".join(items)}</ul>'


# ---------------------------------------------------------------- the card's parts

_SETUP_CLASS = {"Bullish setup": "up", "Bearish setup": "down"}
_HYPE_CLASS = {
    "Building": "up", "Emerging": "up", "Peaking": "down", "Fading": "down",
    "Thin": "none", "Pump": "down", "Quiet": "none", "Real": "up",
}


def _link(url: str, text: str) -> str:
    if not url:
        return escape(text)
    return f'<a href="{escape(url)}" target="_blank" rel="noopener">{escape(text)}</a>'


def _fmt_voices(r: dict) -> str:
    """Per-row unit: StockTwits authors, ApeWisdom upvotes — not one shared Voices header."""
    n = r.get("voices")
    if n is None:
        return '<span class="na">n/a</span>'
    unit = r.get("voices_unit") or ""
    if unit == "upvotes":
        return f"{_fmt_si(n)} upvotes"
    if unit == "authors":
        return f"{int(n)} authors"
    return str(int(n)) if isinstance(n, (int, float)) else str(n)


def _platforms_table(dec) -> str:
    rows = getattr(dec, "platforms", None) or []
    if not rows:
        return ""
    body_parts = []
    for r in rows:
        mult = "—" if r.get("multiple") is None else f'{r["multiple"]}×'
        elev = " ↑" if r.get("elevated") else ""
        cls = "" if r.get("available") else "off"
        body_parts.append(
            f'<tr class="{cls}"><td><b>{escape(r["platform"])}</b></td>'
            f'<td>{r["now"]:g} {escape(r["unit"])}</td><td>{r["normal"]:g}</td>'
            f'<td>{mult}{elev}</td><td>{_fmt_voices(r)}</td>'
            f'<td class="small muted">{escape(r.get("sample") or "")}</td></tr>')
    body = "".join(body_parts)
    return (f'<table class="board"><tr><td><b>Platform</b></td><td><b>Now</b></td><td><b>Normal</b></td>'
            f'<td><b>Talk vs usual</b></td><td><b>Voices / upvotes</b></td>'
            f'<td><b>Sample</b></td></tr>{body}</table>')


def _reddit_subs(dec) -> str:
    subs = getattr(dec, "reddit_subs", None) or {}
    if not subs:
        return ""
    order = ("WSB", "stocks", "investing", "StockMarket", "Daytrading", "options", "4chan")
    chips = []
    for key in order:
        if key in subs and subs[key]:
            chips.append(f'<span class="sub"><b>{escape(key)}</b> {int(subs[key])}</span>')
    for key, n in sorted(subs.items()):
        if key not in order and n:
            chips.append(f'<span class="sub"><b>{escape(str(key))}</b> {int(n)}</span>')
    if not chips:
        return ""
    return (f'<p class="small muted" style="margin:8px 0 4px">ApeWisdom by board</p>'
            f'<div class="subs">{"".join(chips)}</div>')


def _horizons_box(dec) -> str:
    cols = []
    for h in getattr(dec, "horizons", []) or []:
        arrow = "↑" if h.p_up >= 55 else "↓" if h.p_up <= 45 else "→"
        tgt = escape(h.target_text()) if h.target is not None else escape(h.range_text())
        cols.append(
            f'<div class="tile"><div class="k">In about {escape(h.label)}</div>'
            f'<div class="v">{arrow} {escape(h.chance_text())}</div>'
            f'<div class="s">target {tgt}<br>{escape(h.hype_outlook)}</div></div>')
    return (f'<h2>What to expect from here</h2>'
            f'<div class="tiles">{"".join(cols)}</div>') if cols else ""


def _hype_box(dec) -> str:
    """Compact hype read under the catalyst call — does not replace the decision."""
    short = getattr(dec, "hype_short", "Quiet")
    vel = f"{dec.velocity}×" if getattr(dec, "velocity", None) else "—"
    cls = _HYPE_CLASS.get(short, "none")
    return (
        f'<div class="stat"><div class="k">Hype</div>'
        f'<div class="v"><span class="pill {cls}">{escape(short)}</span></div>'
        f'<div class="s">{escape(getattr(dec, "hype_verdict", "No hype"))} · score '
        f'{getattr(dec, "hype_score", 0)}/100 · {vel} usual · '
        f'{getattr(dec, "breadth", 0)} platform(s)</div></div>'
    )


def _related_strip(dec, ticker: str = "") -> str:
    rel = getattr(dec, "related", None) or {}
    if not rel:
        from catalyst_desk.dataflows.sources.street import related_links
        rel = related_links(ticker)
    order = (("stocktwits", "StockTwits"), ("reddit", "Reddit"), ("apewisdom", "ApeWisdom"),
             ("x_search", "X search"), ("yahoo", "Yahoo analysis"))
    parts = [_link(rel[k], label) for k, label in order if rel.get(k)]
    return f'<div class="related"><b class="small muted">Related:</b> {" · ".join(parts)}</div>' if parts else ""


def _top_threads(dec) -> str:
    """Three busiest Reddit threads with clickable permalinks (no separate H2 — lives in Social)."""
    threads = getattr(dec, "top_threads", None) or []
    if not threads:
        return ""
    items = []
    for t in threads[:3]:
        sub = t.get("subreddit") or "?"
        title = t.get("title") or "thread"
        meta = []
        if t.get("comments"):
            meta.append(f'{t["comments"]} comments')
        if t.get("score"):
            meta.append(f'score {t["score"]}')
        bit = f' <span class="muted">({" · ".join(meta)})</span>' if meta else ""
        items.append(f'<li>r/{escape(sub)} — {_link(t.get("url") or "", title)}{bit}</li>')
    return (f'<p class="small muted" style="margin:10px 0 2px">Top Reddit threads</p>'
            f'<ul class="list small">{"".join(items)}</ul>')


def _social_attention(dec, ticker: str = "") -> str:
    """One loudness block: platforms, ApeWisdom boards, threads, related links."""
    plats = _platforms_table(dec)
    subs = _reddit_subs(dec)
    threads = _top_threads(dec)
    related = _related_strip(dec, ticker)
    if not (plats or subs or threads or related):
        return ""
    return (
        f'<div class="social">'
        f'<h2>Social attention</h2>'
        f'<p class="small muted" style="margin:0 0 6px">Loudness only — does not set Bullish/Bearish.</p>'
        f'{plats}{subs}{threads}{related}</div>'
    )


def _statements_block(dec) -> str:
    rows = getattr(dec, "statements", None) or []
    if not rows:
        return ""
    items = []
    for s in rows:
        arrow = "↑" if s.get("direction") == "up" else "↓" if s.get("direction") == "down" else "→"
        text = _link(s.get("url") or "", s.get("text") or s.get("source") or "statement")
        items.append(f'<li><b>{escape(s.get("tag") or s.get("source") or "Statement")}</b> {arrow} — {text}</li>')
    return f'<h2>Statements / policy</h2><ul class="list small">{"".join(items)}</ul>'


def _street_chip(st: dict) -> str:
    """Decision-box Street chip: consensus first, then target / recent tape."""
    if not (st.get("pill") or st.get("available")):
        return ""
    rec = st.get("recommendation_key") or ""
    n = st.get("n_analysts")
    if rec and n:
        headline = f"{rec} · {n} analysts"
    elif rec:
        headline = rec
    elif n:
        headline = f"{n} analysts"
    else:
        headline = st.get("pill") or st.get("label") or "Street"
    sub_bits = []
    if st.get("target_text") and st.get("target_text") != "—":
        sub_bits.append(f"mean {st['target_text']}")
    if st.get("upside_text") and st.get("upside_text") != "—":
        sub_bits.append(st["upside_text"])
    up_n, down_n = st.get("upgrades") or 0, st.get("downgrades") or 0
    if up_n or down_n:
        tape = []
        if up_n:
            tape.append(f"{up_n} upgrade{'s' if up_n != 1 else ''}")
        if down_n:
            tape.append(f"{down_n} cut{'s' if down_n != 1 else ''}")
        sub_bits.append(" / ".join(tape))
    sub = " · ".join(sub_bits) if sub_bits else (st.get("note") or "")
    return (
        f'<div class="stat"><div class="k">Street</div>'
        f'<div class="v">{escape(headline)}</div>'
        f'<div class="s">{escape(sub)}</div></div>')


def _street_block(dec) -> str:
    st = getattr(dec, "street", None) or {}
    if not st.get("available") and not st.get("actions") and not st.get("rating_news"):
        return ""
    rec = st.get("recommendation_key") or ""
    n = st.get("n_analysts")
    consensus_bits = []
    if rec:
        consensus_bits.append(f"<b>{escape(rec)}</b>")
    if n:
        consensus_bits.append(f"{n} analysts")
    if st.get("target_text") and st.get("target_text") != "—":
        up = f" ({escape(st['upside_text'])})" if st.get("upside_text") and st["upside_text"] != "—" else ""
        consensus_bits.append(f"mean target {escape(st['target_text'])}{up}")
    band = ""
    if st.get("target_high_text") or st.get("target_low_text"):
        lo = escape(st.get("target_low_text") or "—")
        hi = escape(st.get("target_high_text") or "—")
        band = f' <span class="muted small">band {lo}–{hi}</span>'
    consensus = " · ".join(consensus_bits) if consensus_bits else escape(st.get("pill") or "Street")
    up_n, down_n = st.get("upgrades") or 0, st.get("downgrades") or 0
    tape = ""
    if up_n or down_n:
        bits = []
        if up_n:
            bits.append(f"{up_n} upgrade{'s' if up_n != 1 else ''}")
        if down_n:
            bits.append(f"{down_n} cut{'s' if down_n != 1 else ''}")
        tape = f'<p class="small muted" style="margin:2px 0 6px">{" / ".join(bits)} (90d)</p>'
    head = f'<p style="margin:0 0 4px">{consensus}{band}</p>{tape}'
    actions = st.get("actions") or []
    body = ""
    if actions:
        rows_html = []
        for a in actions[:5]:
            firm = a.get("firm") or "—"
            action = a.get("action") or "—"
            frm, to = a.get("from") or "", a.get("to") or ""
            if frm and to:
                grade = f"{escape(frm)} → {escape(to)}"
            elif to:
                grade = escape(to)
            elif frm:
                grade = escape(frm)
            else:
                grade = "—"
            rows_html.append(
                f"<tr><td>{escape(a.get('date') or '—')}</td>"
                f"<td>{_link(a.get('url') or '', firm)}</td>"
                f"<td>{escape(action)}</td>"
                f"<td>{grade}</td></tr>")
        body = ("<table class=\"board\"><tr><td><b>Date</b></td><td><b>Firm</b></td>"
                f"<td><b>Action</b></td><td><b>From → To</b></td></tr>{''.join(rows_html)}</table>")
    news = st.get("rating_news") or []
    news_html = ""
    if news:
        news_html = "<p class=\"small muted\" style=\"margin:8px 0 2px\">Rating news</p><ul class=\"list small\">" + "".join(
            f"<li>{escape(n.get('date') or '')} · {_link(n.get('url') or '', n.get('title') or '')} "
            f"<span class=\"muted\">({escape(n.get('publisher') or '')})</span></li>"
            for n in news[:5]) + "</ul>"
    return f'<div class="street-box"><h2 style="margin-top:0">Street view</h2>{head}{body}{news_html}</div>'


def _fmt_si(n) -> str:
    if n is None:
        return "—"
    try:
        v = float(n)
    except (TypeError, ValueError):
        return "—"
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if v >= 1_000:
        return f"{v / 1_000:.0f}K"
    return f"{v:.0f}"


def _massive_rail(dossier) -> str:
    """Paid Massive surface: wire stories, deal tags, peers, short/float — no extra API calls."""
    from catalyst_desk.dataflows.sources import massive

    rail = massive.rail_from_dossier(dossier)
    if not rail.get("available"):
        return ""
    tone = rail.get("net_tone")
    tone_txt = f"{tone:+.2f}" if tone is not None else "—"
    days = rail.get("days") or 14
    vs5 = rail.get("vs_peers_5d_pts")
    vs5_txt = f"{vs5:+.1f} pts" if vs5 is not None else "—"
    med5 = rail.get("peer_median_5d_pct")
    med5_txt = f"{med5:+.1f}%" if med5 is not None else "—"
    spf = rail.get("short_pct_float")
    short_sub = f"{spf}% of float" if spf is not None else "shares short"
    if rail.get("days_to_cover") is not None:
        short_sub += f" · {rail['days_to_cover']} dtc"
    tape = (
        f'<div class="tape">'
        f'<div class="stat"><div class="k">Wire ({days}d)</div>'
        f'<div class="v">{rail.get("articles") or 0}</div>'
        f'<div class="s">{rail.get("wire_count") or 0} wire · {rail.get("media_count") or 0} media</div></div>'
        f'<div class="stat"><div class="k">Net tone</div><div class="v">{escape(tone_txt)}</div>'
        f'<div class="s">Massive per-ticker sentiment</div></div>'
        f'<div class="stat"><div class="k">Short / float</div>'
        f'<div class="v">{escape(_fmt_si(rail.get("short_interest")))}</div>'
        f'<div class="s">{escape(short_sub)}</div></div>'
        f'<div class="stat"><div class="k">Vs peers (5d)</div>'
        f'<div class="v">{escape(vs5_txt)}</div>'
        f'<div class="s">median peer {escape(med5_txt)}</div></div>'
        f'</div>'
    )
    deals = rail.get("deals") or []
    deals_html = ""
    if deals:
        items = []
        for s in deals[:6]:
            tags = "".join(f'<span class="tag">{escape(t)}</span>' for t in (s.get("tags") or []))
            items.append(
                f'<div class="story">{tags}'
                f'{_link(s.get("url") or "", s.get("title") or "story")}'
                f' <span class="meta">{escape(s.get("date") or "")} · {escape(s.get("publisher") or "")}'
                f' · {escape(s.get("tone") or "")}</span></div>')
        deals_html = f'<p class="small"><b>Deals & catalysts</b></p>{"".join(items)}'
    stories = [s for s in (rail.get("stories") or []) if not s.get("tags")][:6]
    if not stories:
        stories = (rail.get("stories") or [])[:6]
    stories_html = ""
    if stories:
        items = []
        for s in stories:
            desc = f' — {escape(s["description"])}' if s.get("description") else ""
            items.append(
                f'<li>{escape(s.get("date") or "")} · {_link(s.get("url") or "", s.get("title") or "story")}'
                f' <span class="muted">({escape(s.get("publisher") or "")} · {escape(s.get("tone") or "")})</span>'
                f'{desc}</li>')
        stories_html = f'<p class="small"><b>Recent wire</b></p><ul class="list small">{"".join(items)}</ul>'
    peers = rail.get("peers") or []
    peers_html = ""
    if peers:
        cells = []
        for p in peers[:8]:
            r5 = p.get("ret_5d_pct")
            r20 = p.get("ret_20d_pct")
            r5_txt = f"{r5:+.1f}%" if r5 is not None else "—"
            r20_txt = f"{r20:+.1f}%" if r20 is not None else "—"
            cells.append(
                f'<tr><td><b>{escape(p.get("ticker") or "?")}</b></td>'
                f'<td>{escape(r5_txt)}</td><td>{escape(r20_txt)}</td></tr>')
        peers_html = (f'<p class="small"><b>Peers</b></p><table class="board">'
                      f'<tr><td><b>Ticker</b></td><td><b>5d</b></td><td><b>20d</b></td></tr>'
                      f'{"".join(cells)}</table>')
    short_bits = []
    if rail.get("si_change_vs_prior_report_pct") is not None:
        short_bits.append(f'SI vs prior report {rail["si_change_vs_prior_report_pct"]:+.1f}%')
    if rail.get("short_vol_ratio_5d_pct") is not None:
        shift = rail.get("short_vol_ratio_shift_pts")
        bit = f'Short-vol ratio 5d {rail["short_vol_ratio_5d_pct"]:.0f}%'
        if shift is not None:
            bit += f' ({shift:+.1f} pts vs prior)'
        short_bits.append(bit)
    if rail.get("float_shares"):
        short_bits.append(f'Float {_fmt_si(rail["float_shares"])}')
    if rail.get("offering_filings"):
        short_bits.append(f'{rail["offering_filings"]} offering filing(s)')
    short_note = (f'<p class="small muted">{" · ".join(escape(b) for b in short_bits)}</p>'
                  if short_bits else "")
    return (f'<div class="massive"><h2 style="margin-top:0">Massive wire &amp; tape</h2>'
            f'{tape}{deals_html}{stories_html}{peers_html}{short_note}</div>')


def decision_box(dec, card) -> str:
    """The answer first: catalyst setup, two-week chance, hype read, horizons, and why."""
    cls = _SETUP_CLASS.get(dec.setup, "none")
    arrow = "↑" if dec.p_up >= 55 else "↓" if dec.p_up <= 45 else "→"
    if dec.target is not None:
        band = (f"${dec.target_low:,.2f}–${dec.target_high:,.2f}"
                if dec.target_low is not None and dec.target_high is not None else "—")
        typ = f" · typical {dec.typical:+.1f}%" if dec.typical is not None else ""
        tgt = (f'<div class="stat"><div class="k">Historical landing (~2w)</div>'
               f'<div class="v">{escape(dec.target_text())}</div>'
               f'<div class="s">this stock after similar weeks · band {escape(band)}{typ}</div></div>')
    else:
        tgt = ('<div class="stat"><div class="k">Historical landing (~2w)</div><div class="v">—</div>'
               '<div class="s">too little history for a dollar landing</div></div>')
    lean = "leans up" if dec.sentiment >= 15 else "leans down" if dec.sentiment <= -15 else "mixed"
    fors = "".join(f"<li>{escape(x)}</li>" for x in dec.reasons_for)
    against = "".join(f"<li>{escape(x)}</li>" for x in dec.reasons_against) or "<li>Nothing firm points the other way.</li>"
    change = f'<p class="small"><b>Would change it:</b> {escape(dec.changes_it)}</p>' if dec.changes_it else ""
    recipe = getattr(dec, "chance_recipe", "") or ""
    recipe_html = f'<div class="recipe">{escape(recipe)}</div>' if recipe else ""
    street_pill = _street_chip(getattr(dec, "street", None) or {})
    return f"""
  <div class="decision {cls}">
    <div class="setup">{arrow} {escape(dec.setup)}</div>
    <div class="stats">
      <div class="stat"><div class="k">Chance up in ~2 weeks</div>
        <div class="v">{escape(dec.chance_text())}</div>
        <div class="s">~10 trading days · {escape(dec.confidence)} confidence</div></div>
      {tgt}
      {_hype_box(dec)}
      {street_pill}
      <div class="stat"><div class="k">Sentiment</div><div class="v">{dec.sentiment:+d}</div>
        <div class="s">{lean} · {dec.agree_up} up, {dec.agree_down} down</div></div>
      <div class="stat"><div class="k">Evidence</div><div class="v">{escape(_REAL[card.level])}</div>
        <div class="s">{card.verified}/100 · {escape(CATALYST_TYPES.get(card.catalyst_type, "catalyst").lower())}</div></div>
    </div>
    {recipe_html}
    {_horizons_box(dec)}
    <div class="grid2"><div><b>Why</b><ul class="list small">{fors}</ul></div>
      <div><b>Against</b><ul class="list small">{against}</ul></div></div>
    {change}
  </div>"""


def board_table(dec, verification) -> str:
    """Every source in one place: which way it points and what it shows."""
    rows = "".join(
        f'<tr class="{"" if r.has_data else "off"}"><td class="arrow {"up" if r.direction > 0 else "down" if r.direction < 0 else ""}">'
        f'{r.arrow}</td><td><b>{escape(r.source)}</b></td><td>{escape(r.detail)}</td></tr>' for r in dec.board)
    flagged = ""
    if verification is not None:
        items = []
        for t in verification.triggers:
            label = t.headline
            items.append(f"<li><b>{escape(t.source)}</b>: {_link(getattr(t, 'url', '') or '', label)}</li>")
        flagged = ('<p class="small muted" style="margin:10px 0 2px">What flagged it in the scan:</p>'
                   f'<ul class="list small">{"".join(items)}</ul>')
    return f'<table class="board">{rows}</table>{flagged}'


def _timeline(card) -> str:
    if not card.timeline:
        return '<p class="muted small">No dated mentions.</p>'
    day = datetime.strptime(card.as_of, "%Y-%m-%d")
    rows = []
    for m in card.timeline:
        text = _link(getattr(m, "url", "") or "", m.text) if getattr(m, "url", "") else escape(m.text)
        rows.append(f'<li class="{"hard" if m.kind in _HARD else ""}"><span class="w">{escape(m.when(day, card.seen_until))}'
                    f'</span> <b>{escape(m.source)}</b> — {text}</li>')
    return f'<ul class="timeline small">{"".join(rows)}</ul>'


def _checks(card) -> str:
    rows = "".join(f'<div class="check"><span class="{"ok" if i.hit else "no"}">{"✓" if i.hit else "–"}</span>'
                   f'<span><b>{escape(i.label)}</b><br><span class="small muted">{escape(i.detail)}</span></span>'
                   f'<span class="small muted">{i.points}/{i.out_of}</span></div>' for i in card.verification)
    kind = CATALYST_TYPES.get(card.catalyst_type, "catalyst")
    return (f'<p><b>{escape(_REAL[card.level])}</b> — {card.verified}/100 for a {escape(kind.lower())}. '
            f'<span class="small muted">Scored on what this kind of catalyst needs.</span></p>{rows}')


def card_html(r, rank: int) -> str:
    card, d, k = r.outlook, r.dossier, r.derived
    dec = card.decision
    price = d.m("price")
    close = f"${price['close']:,.2f}" if price.get("close") else ""
    day = f"{price['ret_1d_pct']:+.1f}% last session" if price.get("ret_1d_pct") is not None else ""
    moved = (f"Last 5 days {price['ret_5d_pct']:+.1f}% · last month {price.get('ret_20d_pct', 0):+.1f}%"
             + (f" — {price['stage_text'].split(':', 1)[0]}" if price.get("stage_text") else "")) if price else ""
    watch = "".join(f"<li>{escape(w)}</li>" for w in card.watch[:4])
    watch_block = (
        f'<details class="watchbox" open><summary>Wrong if / what to watch</summary>'
        f'<p><b>Wrong if:</b> {escape(card.wrong_if)}</p>'
        f'<ul class="list small">{watch}</ul></details>'
        if card.wrong_if or card.watch else ""
    )
    hist = (f'{history_line(price, 5, "Next 5 trading days")}{history_line(price, 21, "Next month")}'
            f'<details><summary>Show the ranges</summary>'
            f'<div class="grid2">{range_bar(price, 5, "Next 5 trading days")}'
            f'{range_bar(price, 21, "Next month")}</div></details>')
    outlook = (
        f'<div class="outlook">'
        f'<p class="bridge small muted">History = what {escape(r.ticker)} usually did after similar weeks. '
        f'Catalyst = the desk\'s odds into {escape(card.by)}. These are not the same thing.</p>'
        f'<h2>What usually follows</h2>{hist}'
        f'<h2>Desk call into the catalyst — by {escape(card.by)}</h2>'
        f'{odds_bar(k, card.by)}{scenario_list(r.call, k)}</div>'
    )
    return f"""
<article class="card" id="{escape(r.ticker)}">
  <div class="head"><span class="t">{rank}. {escape(r.ticker)}</span><span class="n">{escape(d.name)}</span>
    <span class="p">{close} <span class="small muted">{day}</span></span></div>
  {decision_box(dec, card)}
  {_social_attention(dec, r.ticker)}
  {_street_block(dec)}
  {_massive_rail(d)}
  {_statements_block(dec)}
  <h2>What happened</h2>
  <p class="lead"><b>{escape(card.headline)}</b></p><p>{escape(card.happening)}</p>
  {f'<p class="muted"><b>Under the radar:</b> {escape(card.radar)}</p>' if card.radar else ''}
  {watch_block}
  <h2>Sentiment, source by source</h2>{board_table(dec, r.verification)}
  <div class="grid2">
    <div><h2>How solid is the evidence?</h2>{_checks(card)}</div>
    <div><h2>When it showed up (New York time)</h2>{_timeline(card)}</div>
  </div>
  <h2>What the price has done</h2><p class="small muted">{escape(moved)}</p>{price_chart(d.history, card.timeline)}
  {outlook}
</article>"""


def render(results, as_of: str, screened: list[tuple[str, str, str]] | None = None, record: str = "",
           lookback: str = "") -> str:
    """Call board first, then ticker stories, then lookback; track record collapsed at the end."""
    from .report import summary_rows

    rows = summary_rows(results)
    by_ticker = {r.ticker: r for r in results}
    summary, cards = [], []
    for row in rows:
        r = by_ticker[row["ticker"]]
        card = row["card"]
        if not card or not card.decision:
            continue
        dec = card.decision
        cls = _SETUP_CLASS.get(dec.setup, "none")
        hype_cls = _HYPE_CLASS.get(getattr(dec, "hype_short", "Quiet"), "none")
        bits = [dec.chance_text() + " in ~2 weeks",
                f"target {dec.target_text()}" if getattr(dec, "target", None) else "no target yet",
                f"hype {getattr(dec, 'hype_short', 'Quiet')}"
                + (f" {dec.velocity}×" if getattr(dec, "velocity", None) else "")]
        street = getattr(dec, "street", None) or {}
        if street.get("pill"):
            bits.append(street["pill"])
        if getattr(dec, "statements", None):
            bits.append(f"{len(dec.statements)} statement(s)")
        pills = [f'<span class="pill {cls}">{escape(dec.setup)}</span>',
                 f'<span class="pill {hype_cls}">{escape(getattr(dec, "hype_short", "Quiet"))}</span>']
        if street.get("label") in ("Bullish", "Bearish"):
            scls = "up" if street["label"] == "Bullish" else "down"
            pills.append(f'<span class="pill {scls}">Street {escape(street["label"])}</span>')
        summary.append(f'<a class="row" href="#{escape(r.ticker)}"><b>{escape(r.ticker)}</b>'
                       f'<span>{escape(card.headline)}<br><span class="small muted">{escape(" · ".join(bits))}'
                       f'</span></span>'
                       f'<span class="pills">{"".join(pills)}</span></a>')
        cards.append(card_html(r, row["rank"]))
    skipped = ""
    if screened:
        skipped = (
            '<details class="appendix"><summary>Also checked, not analysed</summary>'
            '<ul class="list small">' + "".join(
                f"<li><b>{escape(t)}</b> — {escape(what)}: <span class=\"muted\">{escape(why)}</span></li>"
                for t, what, why in screened) + "</ul></details>")
    prior = (f"<h2>Were our last Catalyst calls right?</h2>{lookback}" if lookback else "")
    track = (f'<details class="appendix"><summary>Track record</summary>{record}</details>'
             if record else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Catalyst Desk {escape(as_of)}</title>
<style>{_CSS}</style></head><body><main>
<h1>As of {escape(as_of)}</h1>
<p class="muted">Strongest catalyst call first. Chance up = will the price be higher (not how big the move).
Historical landing = where this stock typically landed after past weeks like this (not the Street target).
Hype is a second read for crowding. Research signal, not advice.</p>
<div class="summary">{"".join(summary)}</div>
{"".join(cards)}
{prior}
{track}
{skipped}
</main><script>{_JS}</script></body></html>"""
