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

from .outlook import _NY, _REAL, level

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
h1{font-size:24px;margin:0 0 4px}h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);
margin:22px 0 8px}.muted{color:var(--ink2)}.small{font-size:13px}a{color:var(--blue)}
.summary{display:grid;gap:8px;margin:16px 0 8px}.row{display:grid;grid-template-columns:70px 1fr auto;gap:12px;
align-items:center;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;
text-decoration:none;color:inherit}.row b{font-size:16px}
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
details{margin-top:10px}summary{cursor:pointer;color:var(--ink2)}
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


def _side(k: dict, tier: int) -> str:
    up, down = k.get("p_up_pct", 0), k.get("p_down_pct", 0)
    if abs(up - down) < 10:
        return "none"
    return "up" if up > down else "down"


def _call_sentence(card, k: dict) -> str:
    day = card.by.split(" (")[0]
    side = _side(k, card.tier)
    if side == "none":
        return f"No clear direction by {day}"
    word = "rise" if side == "up" else "fall"
    if not card.tier:
        return f"Leans toward a {word} by {day}, but too weak to call"
    return f"Likely to {word} by {day} — {('weak', 'moderate', 'strong')[card.tier - 1]} call"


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


def odds_bar(k: dict, by: str) -> str:
    """Fall / flat / rise as one bar, labelled in words."""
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
    return (f'<svg viewBox="0 0 600 16" width="100%" height="16" preserveAspectRatio="none" role="img" aria-label="{labels}">{"".join(parts)}'
            f'</svg><div class="legend">By {escape(by)}: {labels} (the desk\'s odds, averaged over its runs)</div>')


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


# ---------------------------------------------------------------- the card's parts

def _tile(key: str, value: str, sub: str, on: bool = True) -> str:
    return (f'<div class="tile{"" if on else " off"}"><div class="k">{escape(key)}</div><div class="v">{escape(value)}'
            f'</div><div class="s">{escape(sub)}</div></div>')


def showing_up(d, verification) -> str:
    """Where the story is showing up, platform by platform, with how loud it is on each."""
    tiles = []
    news = d.m("massive_news") or {}
    yahoo = d.blocks.get("news")
    count = news.get("articles") or (len(yahoo.timeline) if yahoo is not None and yahoo.available else 0)
    tone = news.get("net_tone")
    tiles.append(_tile("News", f"{count} article{'s' if count != 1 else ''}", (f"{news['publishers']} outlet{'s' if news['publishers'] != 1 else ''} · " if news.get("publishers")
                                                     else "") + (f"tone {tone:+.2f}" if tone is not None else "last 7 days"),
                       bool(count)))
    sec = d.m("sec")
    items = sec.get("material_8k_items")
    items = items if isinstance(items, list) else []
    n8k = sec.get("8k_last_45d", 0)
    tiles.append(_tile("SEC filings", f"{n8k} 8-K{'s' if n8k != 1 else ''} (45 days)" if n8k else "No 8-Ks (45 days)",
                       "; ".join(i.split(' ', 1)[1] for i in items[:2]) or
                       (f"{sec['offering_filings']} offering filing(s)" if sec.get("offering_filings") else "nothing material"),
                       bool(items or sec.get("offering_filings"))))
    st = d.m("stocktwits")
    if st:
        bull = st.get("bull_share_labelled")
        sub = [f"#{d.trending['rank']} trending" if d.trending else "not trending"]
        if bull is not None:
            sub.append(f"{round(100 * bull)}% bullish")
        if st.get("last_24h_vs_prior_daily"):
            sub.append(f"last 24h {st['last_24h_vs_prior_daily']}x usual")
        pace = st.get("msgs_per_day") or 0
        tiles.append(_tile("StockTwits", f"{pace:,.0f} msgs/day" if pace >= 10 else f"{pace:.1f} msgs/day",
                           " · ".join(sub),
                           bool(d.trending) or (st.get("msgs_per_day") or 0) >= 20))
    rd = d.m("reddit")
    if rd or d.social.get("reddit") is not None:
        tiles.append(_tile("Reddit", f"{rd.get('posts', 0)} posts",
                           (f"{rd['total_comments']:,} comments" if rd.get("total_comments") else "this week / hot posts"),
                           bool(rd.get("posts"))))
    x = d.m("x")
    tiles.append(_tile("X", f"{x.get('posts_per_day') or x.get('posts', 0)}/day" if x else "off",
                       f"{x.get('unique_authors')} accounts" if x.get("unique_authors") else "needs X_BEARER_TOKEN",
                       bool(x.get("posts"))))
    opt = d.m("options")
    if opt:
        total, calls = opt.get("unusual_premium_usd", 0), opt.get("unusual_call_premium_usd", 0)
        side = "mostly calls (bets on a rise)" if total and calls >= 0.65 * total else \
            "mostly puts (bets on a fall)" if total and calls <= 0.35 * total else "calls and puts mixed"
        tiles.append(_tile("Big option bets", _money(total) if total else "none",
                           f"{side}; largest {_money(opt.get('largest_unusual_premium_usd'))}" if total
                           else "no unusual new positions", total >= 250_000))
    wiki, app = d.m("wikipedia"), d.m("app_store")
    if wiki or app:
        parts = []
        if wiki.get("surge_7d"):
            parts.append(f"Wikipedia {wiki['surge_7d']}x usual views")
        if app.get("best_rank"):
            parts.append(f"App Store #{app['best_rank']}")
        tiles.append(_tile("Consumers", f"{d.consumer_score}/100", " · ".join(parts) or "no consumer pickup",
                           d.consumer_score >= 30))
    ins = d.m("insiders")
    if ins:
        tiles.append(_tile("Insiders", f"{ins.get('open_market_buys', 0)} buys · {ins.get('sales', 0)} sales",
                           f"bought {_money(ins.get('buy_value_usd'))}" if ins.get("buy_value_usd") else "last 90 days",
                           bool(ins.get("open_market_buys"))))
    flagged = ""
    if verification is not None:
        flagged = "<ul class=\"list small\">" + "".join(
            f"<li><b>{escape(t.source)}</b>: {escape(t.headline)}</li>" for t in verification.triggers) + "</ul>"
        flagged = f'<p class="small muted" style="margin:10px 0 2px">What flagged it in the scan:</p>{flagged}'
    return f'<div class="tiles">{"".join(tiles)}</div>{flagged}'


def _timeline(card) -> str:
    if not card.timeline:
        return '<p class="muted small">No dated mentions.</p>'
    day = datetime.strptime(card.as_of, "%Y-%m-%d")
    rows = "".join(f'<li class="{"hard" if m.kind in _HARD else ""}"><span class="w">{escape(m.when(day, card.seen_until))}'
                   f'</span> <b>{escape(m.source)}</b> — {escape(m.text)}</li>' for m in card.timeline)
    return f'<ul class="timeline small">{rows}</ul>'


_RUNG = {"Primary source": "An SEC filing or the company's own release",
         "Independent coverage": "Independent news outlets writing about it",
         "Market reaction": "The price, volume or option bets reacting",
         "Crowd and consumers": "Traders talking about it, or consumers noticing"}


def _checks(card) -> str:
    rows = "".join(f'<div class="check"><span class="{"ok" if i.hit else "no"}">{"✓" if i.hit else "–"}</span>'
                   f'<span><b>{escape(_RUNG.get(i.label, i.label))}</b><br><span class="small muted">'
                   f'{escape(i.detail)}</span></span><span class="small muted">{i.points}/{i.out_of}</span></div>'
                   for i in card.verification)
    return (f'<p><b>{escape(_REAL[level(card.verified)])}</b> — {card.verified}/100</p>{rows}')


def card_html(r, rank: int) -> str:
    card, d, k = r.outlook, r.dossier, r.derived
    price = d.m("price")
    side = _side(k, card.tier)
    close = f"${price['close']:,.2f}" if price.get("close") else ""
    day = f"{price['ret_1d_pct']:+.1f}% last session" if price.get("ret_1d_pct") is not None else ""
    moved = (f"Last 5 days {price['ret_5d_pct']:+.1f}% · last month {price.get('ret_20d_pct', 0):+.1f}%"
             + (f" — {price['stage_text'].split(':', 1)[0]}" if price.get("stage_text") else "")) if price else ""
    scen = "".join(f"<li>{escape(s)}</li>" for s in card.scenarios)
    watch = "".join(f"<li>{escape(w)}</li>" for w in card.watch[:4])
    return f"""
<article class="card" id="{escape(r.ticker)}">
  <div class="head"><span class="t">{rank}. {escape(r.ticker)}</span><span class="n">{escape(d.name)}</span>
    <span class="p">{close} <span class="small muted">{day}</span></span></div>
  <div class="call"><span class="pill {side}">{"↑" if side == "up" else "↓" if side == "down" else "→"}
    {escape(_call_sentence(card, k))}</span></div>
  {odds_bar(k, card.by)}
  <p class="lead"><b>{escape(card.headline)}</b></p>
  <p>{escape(card.happening)}</p>
  {f'<p class="muted"><b>Under the radar:</b> {escape(card.radar)}</p>' if card.radar else ''}
  <h2>Where it's showing up</h2>{showing_up(d, r.verification)}
  <div class="grid2">
    <div><h2>When it showed up (New York time)</h2>{_timeline(card)}</div>
    <div><h2>Is the story real?</h2>{_checks(card)}</div>
  </div>
  <h2>What the price has done</h2><p class="small muted">{escape(moved)}</p>{price_chart(d.history, card.timeline)}
  <h2>What to expect</h2>
  <div class="grid2">{range_bar(price, 5, "Next 5 trading days (its history)")}{range_bar(price, 21, "Next month (its history)")}</div>
  <p class="small muted">From the stock's own past weeks like this one — what usually followed, not a forecast.</p>
  <h2>How it could play out by {escape(card.by)}</h2><ul class="list">{scen}</ul>
  <details><summary>What to watch, and what would prove this wrong</summary>
    <ul class="list">{watch}</ul><p><b>Wrong if:</b> {escape(card.wrong_if)}</p></details>
</article>"""


def render(results, as_of: str, screened: list[tuple[str, str, str]] | None = None) -> str:
    """The whole page: a ranked summary at the top, one story card per ticker below, then what was screened out."""
    from .report import summary_rows

    rows = summary_rows(results)
    by_ticker = {r.ticker: r for r in results}
    summary, cards = [], []
    for row in rows:
        r = by_ticker[row["ticker"]]
        if not row["card"]:
            continue
        k, card = r.derived, row["card"]
        side = _side(k, card.tier)
        odds = f"{k['p_down_pct']}% fall · {k['p_up_pct']}% rise"
        summary.append(f'<a class="row" href="#{escape(r.ticker)}"><b>{escape(r.ticker)}</b>'
                       f'<span>{escape(card.headline)}<br><span class="small muted">{escape(odds)} · story real? '
                       f'{escape(_REAL[level(card.verified)].lower())}</span></span>'
                       f'<span class="pill {side}">{escape(_call_sentence(card, k))}</span></a>')
        cards.append(card_html(r, row["rank"]))
    skipped = ""
    if screened:
        skipped = ("<h2>Also checked, not analysed</h2><ul class=\"list small\">" + "".join(
            f"<li><b>{escape(t)}</b> — {escape(what)}: <span class=\"muted\">{escape(why)}</span></li>"
            for t, what, why in screened) + "</ul>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Catalyst Desk {escape(as_of)}</title>
<style>{_CSS}</style></head><body><main>
<h1>Catalyst Desk — {escape(as_of)}</h1>
<p class="muted">What is in play, strongest call first. Each card: what happened, where it is showing up, whether it is
real, what the price has done, and what to expect. Research signal, not advice.</p>
<div class="summary">{"".join(summary)}</div>
{"".join(cards)}
{skipped}
</main><script>{_JS}</script></body></html>"""
