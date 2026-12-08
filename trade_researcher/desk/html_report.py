"""The run as a page to read: one story card per ticker, opened in the browser.

Each card tells the catalyst the way a person would: what happened, where it is
showing up (news, filings, StockTwits, Reddit, X, options, consumers) and how
loudly, when it showed up, whether it is real, what the price has done (a chart
with the news days marked), and what to expect. Every number comes from the run;
the page only arranges it. Self-contained: no scripts or fonts from elsewhere.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from html import escape
from urllib.parse import urlparse

from trade_researcher.dataflows.symbols import safe_ticker_component

from .desk_css import REFERENCE_LAYOUT, SHARED_DARK, SHARED_ROOT, TYPE_BASE
from .outlook import _MT, _REAL, CATALYST_TYPES, scenario_line

# Desk iframe (?embed=1): use the full pane width instead of the centered reading column.
EMBED_LAYOUT_CSS = (
    "html.embed main{max-width:none;width:100%;margin:0;padding:10px 16px 40px}"
    "html.embed .card-story{max-width:none}"
    "html.embed .card{margin:4px 0;padding:0 0 20px}"
    "html.embed main>p.muted.small{display:none}"
)

_CSS = SHARED_ROOT + "\n" + SHARED_DARK + "\n" + TYPE_BASE + "\n" + REFERENCE_LAYOUT + """
body{font-size:16px;line-height:1.55}main{max-width:1080px;margin:0 auto;padding:28px 20px 72px}
main > .desk-masthead{margin-bottom:20px}
.report-panel{padding:clamp(12px,3vw,26px);min-width:0}
.report-panel .card{margin-top:0}
.report-panel .card-nav{background:var(--card)}
.card-story .call-lead{margin-bottom:16px}
.call-title .expect{margin:0}
.card-story .call-lead .setup{font-size:clamp(1.8rem,4vw,3.1rem);line-height:1.1}
.card-story .call-lead .call-title + .setup{font-size:1.25rem;line-height:1.25}
.card-story .workspace-scenarios{margin:8px 0 18px}
.card-story .workspace-scenarios + .scenario{margin-top:14px}
h1{font-family:var(--font-call);font-size:28px;line-height:1.2;margin:0 0 6px;font-weight:650;color:var(--ink);text-wrap:balance}
h2{font-size:20px;font-weight:650;letter-spacing:0;text-transform:none;color:var(--ink);margin:28px 0 10px;text-wrap:balance}
.muted{color:var(--ink-muted)}.small{font-size:14px;line-height:1.45}a{color:var(--up)}
.summary{display:none}.row{display:grid;grid-template-columns:70px 1fr auto;gap:12px;
align-items:center;background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:10px 14px;
text-decoration:none;color:inherit}.row b{font-size:16px}
.row .pills{display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end;align-items:center}
#board-view{margin:16px 0 8px}#detail-view{display:none}
#desk-foot{margin:28px 0 8px}#desk-foot h2{margin-top:18px}
body.show-detail #desk-foot{opacity:.92}
.callboard-scroll{overflow:auto}
.callboard-scroll:focus-visible{outline:2px solid var(--up);outline-offset:-2px}
table.callboard{min-width:760px;width:100%;table-layout:fixed;border-collapse:collapse;background:transparent;border:0;
font-size:15px;line-height:1.45}
table.callboard th,table.callboard td{padding:12px 12px;border-bottom:1px solid var(--line);text-align:left;
vertical-align:baseline}table.callboard th{font-size:13px;text-transform:none;letter-spacing:0;color:var(--ink-muted);
background:transparent;font-weight:650}table.callboard th.num,table.callboard td.num{text-align:right}
table.callboard tr.pick{cursor:pointer}table.callboard tr.pick:hover{background:var(--accent-soft)}
table.callboard .t{font-weight:700;color:var(--ink);font-size:15px}
table.callboard th:nth-child(1),table.callboard td:nth-child(1){width:3rem}
table.callboard th:nth-child(2),table.callboard td:nth-child(2){width:5.5rem}
table.callboard th:nth-child(3),table.callboard td:nth-child(3){width:6.5rem}
table.callboard th:nth-child(4),table.callboard td:nth-child(4){width:5rem}
table.callboard th:nth-child(5),table.callboard td:nth-child(5){width:14rem}
table.callboard th:nth-child(6),table.callboard td:nth-child(6){width:10.5rem}
table.callboard td.num{white-space:nowrap}
table.callboard td.setup{font-size:17px;line-height:1.3}
table.callboard td.why{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-family:var(--font-ui)}
main>p.muted{max-width:42rem;line-height:1.5}
.report-intro > p{max-width:42rem;line-height:1.5}
td.up{color:var(--up)}td.down{color:var(--down)}
.jump{scroll-margin-top:64px}
.card-nav{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 12px;padding:8px 0;
border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);color:var(--ink);z-index:5}
.card-nav button{font:inherit;font-size:14px;font-weight:600;padding:7px 12px;border:1px solid var(--line);
border-radius:var(--radius);background:var(--card);color:var(--ink);cursor:pointer}
.card-nav button:hover{border-color:var(--blue)}.card-nav button:disabled{opacity:.4;cursor:default}
.card-nav button.is-active{border-color:var(--up);color:var(--up);
background:color-mix(in srgb,var(--up) 8%,var(--card))}
.card-nav .pos{margin-left:auto;color:var(--ink2);font-size:13px}
.call-metrics{font-family:var(--font-num);font-variant-numeric:tabular-nums;font-size:15px;font-weight:650;
margin:0 0 8px;color:var(--ink)}
.kill-line{display:block;margin:0 0 10px;color:var(--ink-muted);font-size:14px;line-height:1.4}
.kill-line b{color:var(--down);font-weight:650}
details.story-section{margin:10px 0;border:1px solid var(--line);border-radius:var(--radius);
padding:8px 12px;background:var(--card);color:var(--ink)}
details.story-section>summary{font-size:15px;letter-spacing:0;text-transform:none;
color:var(--ink);font-weight:650;cursor:pointer;list-style:none}
details.story-section>summary::-webkit-details-marker{display:none}
details.story-section>summary::before{content:"▸ ";color:var(--ink3)}
details.story-section[open]>summary::before{content:"▾ "}
details.story-section .street-box,details.story-section .social{border:0;padding:0;margin:8px 0 0}
.card{display:none;margin:12px 0}
body.show-detail #board-view,body.show-detail .report-intro{display:none}
body.show-detail #detail-view{display:block}
body.show-detail .card.is-open{display:block}
.card.is-open .full{display:block}
.call-marks .verdict{font-family:var(--font-ui);font-size:15px;font-weight:650;margin:0;color:var(--ink)}
.call-marks .expect,.call-marks .target{font-size:14px;color:var(--ink-muted);margin:4px 0}
button{font:inherit;font-size:14px;padding:7px 12px;border:1px solid var(--line);
border-radius:var(--radius);background:var(--card);color:var(--ink);cursor:pointer}
button:hover{border-color:var(--up)}
details.appendix{margin:28px 0 8px;border:1px solid var(--line);border-radius:var(--radius);padding:10px 14px;
background:var(--card)}details.appendix>summary{font-weight:600;color:var(--ink);list-style:none}
details.appendix>summary::-webkit-details-marker{display:none}
details.appendix>summary::before{content:"▸ ";color:var(--ink3)}
details.appendix[open]>summary::before{content:"▾ "}
.watchbox{margin:12px 0 4px;border:0;border-top:1px solid var(--line);border-radius:0;padding:12px 0;background:transparent}
.watchbox summary{color:var(--ink);font-weight:600}
.recipe .inval-line,.recipe .kill-line{display:block;margin-top:6px;color:var(--ink-muted)}
.recipe .inval-line b,.recipe .kill-line b{color:var(--down);font-weight:650}
.related{display:flex;flex-wrap:wrap;gap:8px 14px;margin:8px 0 4px;font-size:13px}
.related a{text-decoration:none}.related a:hover{text-decoration:underline}
.recipe{font-size:12px;color:var(--ink2);margin:2px 0 8px}
.pill{display:inline-block;border-radius:var(--radius);padding:1px 0;font-size:14px;font-weight:650;background:transparent}
.pill.down{color:var(--red)}.pill.up{color:var(--blue)}.pill.none{color:var(--ink2)}
.card{background:transparent;border:0;border-radius:0;padding:8px 0 28px;margin:8px 0}
.head{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline}.head .t{font-family:var(--font-call);font-size:34px;font-weight:650;color:var(--ink);line-height:1.1}
.head .n{color:var(--ink-muted);font-size:15px}.head .p{font-size:22px;font-weight:600;margin-left:auto}
.call{font-size:22px;font-weight:650;line-height:1.3;margin:14px 0 8px;max-width:40rem}
.lead{font-size:17px;line-height:1.5;margin:8px 0;max-width:42rem}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px}
.tile{border:1px solid var(--line);border-radius:var(--radius);padding:10px 12px}.tile.off{opacity:.55}
.tile .k{font-size:13px;color:var(--ink-muted);text-transform:none;letter-spacing:0}
.tile .v{font-size:20px;font-weight:650;margin:2px 0}.tile .s{font-size:13px;color:var(--ink2)}
ul.list{margin:0;padding-left:18px}ul.list li{margin:3px 0}
.timeline{list-style:none;margin:0;padding:0;border-left:2px solid var(--line)}.timeline li{position:relative;
padding:3px 0 3px 16px}.timeline li:before{content:"";position:absolute;left:-6px;top:11px;width:10px;height:10px;
border-radius:50%;background:var(--card);border:2px solid var(--ink3)}.timeline li.hard:before{border-color:var(--blue)}
.timeline .w{color:var(--ink2);font-size:13px;display:inline-block;min-width:140px}
.check{display:grid;grid-template-columns:22px 1fr auto;gap:8px;padding:4px 0;border-bottom:1px solid var(--line)}
.check .ok{color:var(--good);font-weight:700}.check .no{color:var(--ink3)}
.card-story{max-width:46rem;overflow-wrap:anywhere}
.card-story .head{margin:0 0 6px}
.card-story h2.jump,.card-story .jump[data-chapter]{margin-top:8px}
.card-story details.story-section{margin:14px 0}
.card-story.researcher-points .card-sec{margin:0 0 22px;padding:0 0 12px;border-bottom:1px solid var(--line)}
.card-story.researcher-points .sec-label{font-size:15px;font-weight:650;margin:0 0 10px;color:var(--ink);
text-transform:none;letter-spacing:0}
.card-story.researcher-points .call-points,.card-story.researcher-points .watch-points{
margin:0;padding-left:1.15rem}
.card-story.researcher-points .call-lead .call-points{padding-left:0}
.card-story.researcher-points .watch-points .kill-line{margin:0}
.card-story .horizon-targets{font-family:var(--font-num);font-size:15px;margin:0 0 6px}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px;min-width:0}
@media (max-width:720px){.grid2{grid-template-columns:1fr}
.head .p{margin-left:0}.row{grid-template-columns:60px 1fr}.row .pill{grid-column:2}}
svg text{fill:var(--ink2);font-size:11px}.chart{position:relative}.tip{position:absolute;pointer-events:none;
background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:6px 9px;font-size:12px;
box-shadow:var(--shadow-tip);display:none;max-width:260px}.tip b{font-size:13px}
.legend{font-size:12px;color:var(--ink2);margin-top:4px}.sw{display:inline-block;width:10px;height:10px;
border-radius:2px;vertical-align:-1px;margin:0 4px 0 10px}
.hist{margin:4px 0;font-size:14px}.hist b{font-weight:650}.call-line{margin:8px 0 4px;font-size:15px}
ul.scen{margin:8px 0 0;padding-left:18px}ul.scen li{margin:6px 0;line-height:1.4}
.outlook{margin:12px 0 0;padding:4px 0 4px 16px;border:0;border-left:2px solid var(--line);border-radius:0;background:transparent}
.outlook>p.bridge{margin:0 0 10px}.outlook h2{margin-top:14px}.outlook h2:first-of-type{margin-top:0}
details{margin-top:10px}summary{cursor:pointer;color:var(--ink2)}
.decision{border:0;border-left:2px solid var(--ink3);border-radius:0;padding:4px 0 4px 16px;
margin:16px 0}.decision.up{border-left-color:var(--up)}.decision.down{border-left-color:var(--down)}
.decision .setup{font-size:28px;font-weight:650;line-height:1.2;margin-bottom:8px;color:var(--ink)}
.decision.up .setup,.decision.down .setup{color:var(--ink)}
.gates{display:flex;flex-direction:column;align-items:stretch;gap:0;margin:0 0 12px;font-size:15px;line-height:1.45}
.gate{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px;background:transparent;border:0;border-bottom:1px solid var(--line);border-radius:0;padding:6px 0;font-size:15px}
.gate.ok{border-color:color-mix(in srgb,var(--good) 45%,var(--line))}
.gate.bad{border-color:color-mix(in srgb,var(--red) 45%,var(--line));opacity:.92}
.gate .mark{font-weight:700;margin-right:4px}.gate.ok .mark{color:var(--good)}.gate.bad .mark{color:var(--red)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
gap:10px;margin-bottom:10px}.stat .k{font-size:13px;color:var(--ink-muted);text-transform:none;letter-spacing:0}
.stat .v{font-size:20px;font-weight:650}.stat .s{font-size:12px;color:var(--ink2)}
table.board{width:100%;border-collapse:collapse}table.board td{padding:6px 8px;border-bottom:1px solid var(--line);
vertical-align:top}table.board tr.off{opacity:.55}td.arrow{width:28px;font-size:18px;font-weight:700;color:var(--ink3)}
td.arrow.up{color:var(--blue)}td.arrow.down{color:var(--red)}
.recipe{font-size:15px;background:transparent;border:0;border-radius:0;padding:0;margin:8px 0 4px;color:var(--ink-muted);line-height:1.5;max-width:42rem}
.subs{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 2px}.sub{background:transparent;border:0;border-radius:0;padding:0;font-size:14px;font-weight:650}.sub b{font-weight:700}
.related{display:flex;flex-wrap:wrap;gap:10px 14px;margin:8px 0 2px;font-size:13px}
.related a{font-weight:600}.street-box,.statements{border:0;border-top:1px solid var(--line);border-radius:0;padding:12px 0;
margin:12px 0;background:transparent}.street-box .v,.statements .v{font-size:16px;font-weight:650;margin:2px 0 4px}
.statements li{margin:4px 0}.na{color:var(--ink3)}
.social{border:0;border-top:1px solid var(--line);border-radius:0;padding:16px 0;margin:16px 0;background:transparent}
.social h2{margin-top:0}.social .related{margin-top:10px}
.massive{border:0;border-top:1px solid var(--line);border-radius:0;padding:16px 0;margin:16px 0;background:transparent}
.massive .tape{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin:8px 0 10px}
.massive .tag{display:inline;background:transparent;border:0;border-radius:0;
padding:0;font-size:13px;font-weight:650;margin-right:6px;color:var(--ink-muted)}
.massive .story{margin:6px 0;font-size:15px;line-height:1.45}.massive .story .meta{color:var(--ink3);font-size:13px}
.tick{display:inline-block;width:1.1em;font-weight:700;text-align:center}
.tick.ok{color:var(--good)}.tick.mix{color:var(--ink3)}.tick.bad{color:var(--red)}
.massive .overall{font-size:15px;line-height:1.45;margin:0 0 8px}.massive .stat .tick{margin-right:4px;font-size:16px}
.loud-line{font-size:15px;line-height:1.45;margin:4px 0 8px}
""" + EMBED_LAYOUT_CSS


def apply_embed_layout(html: str) -> str:
    """Mark + widen a ticker card for the dashboard iframe (?embed=1).

    Stamped runs keep their original CSS; this injects widen rules and
    ``class="embed"`` so older cards fill the pane without a re-run.
    """
    out = html

    def _add_embed_class(match: re.Match[str]) -> str:
        tag = match.group(0)
        # Real `class=` only — not `data-class` / `ng-class` (\\b alone matches those).
        if re.search(r"(?<![\w-])class\s*=", tag, flags=re.I):
            return re.sub(
                r'(?<![\w-])class\s*=\s*(["\'])',
                lambda m: f"class={m.group(1)}embed ",
                tag,
                count=1,
                flags=re.I,
            )
        return f'{tag[:-1]} class="embed">'

    out, n = re.subn(r"<html\b[^>]*>", _add_embed_class, out, count=1, flags=re.I)
    if not n:
        out = f'<html class="embed">{out}</html>'
    if "html.embedmain{" not in out.replace(" ", ""):
        style = f'<style id="desk-embed-layout">{EMBED_LAYOUT_CSS}</style>'
        idx = out.lower().rfind("</head>")
        out = out[:idx] + style + out[idx:] if idx >= 0 else style + out
    return out


_CHAPTER_NAV_JS = """
    function jumpToChapter(button, name){
      var card=button.closest('.card');
      var target=card&&document.getElementById(card.id+'-'+name);
      if(!target) return;
      var nav=button.closest('.card-nav');
      target.style.scrollMarginTop=(nav.offsetHeight+8)+'px';
      markChapter(card, name);
      target.scrollIntoView({block:'start'});
    }
    function markChapter(card, nav){
      if(!card) return;
      card.querySelectorAll('.card-nav [data-nav]').forEach(function(btn){
        var n=btn.getAttribute('data-nav');
        btn.classList.toggle('is-active', n===nav);
      });
    }
    function chapterSpy(){
      var names=['decision','evidence','chatter','price'];
      var nodes=[];
      names.forEach(function(n){
        document.querySelectorAll('[data-chapter="'+n+'"]').forEach(function(el){ nodes.push(el); });
      });
      if(!nodes.length || !window.IntersectionObserver) return;
      var obs=new IntersectionObserver(function(entries){
        entries.forEach(function(en){
          if(!en.isIntersecting) return;
          var ch=en.target.getAttribute('data-chapter');
          var card=en.target.closest('.card');
          if(!card || !card.classList.contains('is-open')) return;
          markChapter(card, ch);
        });
      }, {rootMargin:'-20% 0px -55% 0px', threshold:0});
      nodes.forEach(function(n){ obs.observe(n); });
    }
"""

_CHART_JS = """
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

_JS = _CHART_JS + """
(function(){
  var order=[], i=-1;
  function cards(){return order.map(function(id){return document.getElementById(id)}).filter(Boolean)}
  function showBoard(){
    document.body.classList.remove('show-detail');
    document.querySelectorAll('.card').forEach(function(c){c.classList.remove('is-open')});
    i=-1;
    window.scrollTo(0,0);
  }
  function showAt(idx){
    var list=cards(); if(!list.length) return;
    idx=(idx+list.length)%list.length; i=idx;
    document.body.classList.add('show-detail');
    list.forEach(function(c,n){
      c.classList.toggle('is-open', n===idx);
      if(n===idx) c.classList.add('show-full'); else c.classList.remove('show-full');
    });
    var t=list[idx].id;
    document.querySelectorAll('.card-nav .pos').forEach(function(el){
      el.textContent=(idx+1)+' / '+list.length+' · '+t;
    });
    document.querySelectorAll('.card-nav [data-nav=prev]').forEach(function(b){b.disabled=list.length<2});
    document.querySelectorAll('.card-nav [data-nav=next]').forEach(function(b){b.disabled=list.length<2});
    window.scrollTo(0,0);
  }
  function navigate(idx){
    var hash=idx<0 ? '' : '#'+order[idx];
    if(location.hash!==hash) history.pushState(null,'',hash || location.pathname+location.search);
    fromHash();
  }
  function fromHash(){
    var h=(location.hash||'').replace(/^#/, '');
    if(!h){showBoard(); return}
    var idx=order.indexOf(h);
    if(idx>=0) showAt(idx); else showBoard();
  }
""" + _CHAPTER_NAV_JS + """
  document.addEventListener('DOMContentLoaded', function(){
    order=Array.prototype.map.call(document.querySelectorAll('.card[id]'), function(c){return c.id});
    document.querySelectorAll('tr.pick[data-ticker]').forEach(function(tr){
      tr.addEventListener('click', function(e){
        if(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || window.getSelection().toString()) return;
        var idx=order.indexOf(tr.getAttribute('data-ticker'));
        if(idx>=0){e.preventDefault();navigate(idx);}
      });
    });
    document.body.addEventListener('click', function(e){
      var b=e.target.closest('[data-nav]'); if(!b) return;
      var nav=b.getAttribute('data-nav');
      if(nav==='board') navigate(-1);
      else if(nav==='prev') navigate((i+order.length-1)%order.length);
      else if(nav==='next') navigate((i+1)%order.length);
      else if(nav==='decision'||nav==='evidence'||nav==='chatter'||nav==='price'){
        jumpToChapter(b, nav);
      }
    });
    chapterSpy();
    window.addEventListener('hashchange', fromHash);
    fromHash();
  });
})();
"""

_HARD = {"primary", "wire", "flag"}


def _money(v) -> str:
    v = float(v or 0)
    return f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K" if v >= 1e3 else f"${v:,.0f}"


# ---------------------------------------------------------------- charts

def price_chart(history: list, moments: list, width: int = 640, height: int = 210) -> str:
    """The last 3 months' closes, with the days the story showed up marked; volume underneath, on its own axis."""
    if len(history) < 5:
        return '<p class="muted small chart-gap">No price history to chart.</p>'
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
        day = (m.at.astimezone(_MT).date() if m.timed else m.at.date()).isoformat()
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
            marks.append(
                f'<circle class="story-mark" cx="{x(i):.1f}" cy="{y(c):.1f}" r="4.5" '
                f'fill="var(--ink)" stroke="var(--card)" stroke-width="2"/>'
            )
    # Events after the last bar (today, before the close) sit on the last point.
    late = [e for d, evs in events.items() if d > dates[-1] for e in evs]
    if late:
        points[-1]["ev"] = (points[-1]["ev"] + late)[:3]
        marks.append(
            f'<circle class="story-mark" cx="{x(len(history) - 1):.1f}" cy="{y(closes[-1]):.1f}" r="4.5" '
            f'fill="var(--ink)" stroke="var(--card)" stroke-width="2"/>'
        )
    path = "M" + " L".join(f"{x(i):.1f},{y(c):.1f}" for i, c in enumerate(closes))
    grid = "".join(f'<line x1="{left}" x2="{left + w}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--line)"/>'
                   f'<text x="{left + w + 6}" y="{y(v) + 4:.1f}">${v:,.2f}</text>'
                   for v in (lo + pad, (lo + hi) / 2, hi - pad))
    ticks = "".join(f'<text x="{x(i):.1f}" y="{height - 6}" text-anchor="{a}">{dates[i][5:]}</text>'
                    for i, a in ((0, "start"), (len(dates) // 2, "middle"), (len(dates) - 1, "end")))
    price_svg = (
        f'<svg class="price-chart" viewBox="0 0 {width} {height}" width="100%" role="img" '
        f'aria-label="Closing price, last {len(history)} sessions">{grid}{ticks}'
        f'<path d="{path}" fill="none" stroke="var(--up)" stroke-width="2" stroke-linejoin="round"/>'
        f'{"".join(marks)}'
        f'<line class="hair" y1="{top}" y2="{top + h}" stroke="var(--ink3)" style="display:none"/>'
        f'<circle class="hov" r="4" fill="var(--up)" stroke="var(--card)" stroke-width="2" '
        f'style="display:none"/></svg>'
    )
    vols = [v for _, _, v in history]
    vmax = max(vols) or 1
    vh = 46
    bw = max(step - 2, 1)
    bars = "".join(f'<rect x="{x(i) - bw / 2:.1f}" y="{vh - vh * v / vmax:.1f}" width="{bw:.1f}" '
                   f'height="{max(vh * v / vmax, 1):.1f}" rx="1" fill="var(--vol)"/>' for i, v in enumerate(vols))
    vol_svg = (
        f'<svg class="volume-chart" viewBox="0 0 {width} {vh + 4}" width="100%" role="img" '
        f'aria-label="Volume">{bars}'
        f'<text x="{left + w + 6}" y="12">Volume</text></svg>'
    )
    return (
        f'<div class="chart" data-points="{escape(json.dumps(points))}">{price_svg}'
        f'<div class="tip"></div>{vol_svg}'
        f'<div class="legend">Closing price. '
        f'<span class="sw" style="background:var(--ink);border-radius:50%"></span>'
        f'Story day (hover for what). Volume.</div></div>'
    )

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


def _base_rate_bit(price: dict, h: int, label: str) -> str:
    """Compact similar-week bit for the footer (no second forecast)."""
    if not price.get(f"similar_{h}d_n"):
        why = ("too new" if price.get("similar_short_history_days")
               else "no similar week" if price.get("similar_history_years") else "thin history")
        return f'{escape(label)}: {why}'
    med = price[f"similar_{h}d_median_pct"]
    up = price[f"similar_{h}d_up_pct"]
    typ = f"~{med:+.1f}%" if abs(med) >= 0.5 else "about flat"
    return f'{escape(label)} usually {typ} (up {up}%)'


def _meaningful_trigger(trigger: str, name: str) -> str:
    """Drop stub triggers (a/b/c) and triggers that only repeat the name."""
    t = (trigger or "").strip()
    if not t or len(t) <= 2:
        return ""
    n = (name or "").strip().lower()
    if n and t.lower() in n:
        return ""
    if n and n in t.lower():
        return ""
    return t


def scenario_list(call: dict, k: dict) -> str:
    """Named paths: label → move (prob). Drivers and real trigger as muted notes."""
    scenarios = call.get("scenarios") or []
    if not scenarios:
        return ""
    probs = k.get("scenario_probabilities") or [s.get("probability_pct", 0) for s in scenarios]
    items = []
    for s, p in sorted(zip(scenarios, probs, strict=False), key=lambda x: -x[1]):
        name = (s.get("name") or "").strip() or "Path"
        move = float(s.get("move_pct") or 0)
        drivers = (s.get("drivers") or "").strip()
        trig = _meaningful_trigger(s.get("trigger") or "", name)
        bits = []
        if drivers:
            bits.append(f"drivers {escape(drivers)}")
        if trig:
            bits.append(f"if {escape(trig)}")
        note = f' <span class="muted">— {"; ".join(bits)}</span>' if bits else ""
        items.append(f'<li><b>{escape(name)}</b> → about {move:+g}% ({p}%){note}</li>')
    return f'<ul class="list scen">{"".join(items)}</ul>'


def _provenance_strip_html(settings: dict | None) -> str:
    from .provenance import provenance_strip_text

    text = provenance_strip_text(settings)
    if not text:
        return ""
    return f'<p class="muted small provenance-strip">{escape(text)}</p>'


def _sources_html(dossier) -> str:
    from .provenance import sources_list

    if dossier is None:
        return ""
    rows = sources_list(dossier)
    if not rows:
        return ""
    items = [
        f'<li><b>[{escape(r["id"])}]</b> {escape(r["name"])}, as of {escape(r["as_of"])}, '
        f'{escape(r["status"])}</li>' for r in rows
    ]
    return (
        '<section class="card-sec" data-sec="sources">'
        '<h2 class="sec-label">Sources</h2>'
        f'<ul class="list small sources">{"".join(items)}</ul></section>'
    )


def _data_gaps_html(dossier) -> str:
    """Status-word gaps on the full card (empty / unavailable / not_read), escaped."""
    if dossier is None or not hasattr(dossier, "gaps"):
        return ""
    gaps = dossier.gaps()
    if not gaps:
        return ""
    items = "".join(f"<li>{escape(g)}</li>" for g in gaps)
    return f'<ul class="list small data-gaps">{items}</ul>'


def _paths_and_base_rate(r, card, k, price: dict, dec=None) -> str:
    """Footer: similar-week base rate + named paths + longer history landings."""
    bits = [_base_rate_bit(price, 5, "next 5d"), _base_rate_bit(price, 21, "next month")]
    base = (f'<p class="hist"><b>Base rate</b> (similar weeks): '
            f'{", ".join(bits)}</p>')
    longer = _longer_landings(dec) if dec is not None else ""
    paths = scenario_list(getattr(r, "call", None) or {}, k)
    paths_html = ""
    if paths:
        paths_html = (f'<p class="small muted" style="margin:8px 0 2px">'
                      f'Into {escape(card.by)}: paths (not a second call)</p>{paths}')
    ranges = (f'<details><summary>Show the ranges</summary>'
              f'<div class="grid2">{range_bar(price, 5, "Next 5 trading days")}'
              f'{range_bar(price, 21, "Next month")}</div></details>')
    return f'<div class="outlook"><h2>Paths &amp; base rate</h2>{base}{longer}{paths_html}{ranges}</div>'


# ---------------------------------------------------------------- the card's parts

_SETUP_CLASS = {
    "Up / Setup": "up", "Up / Wait": "up", "Up / Crowded": "up", "Up / No edge": "up",
    "Down / Setup": "down", "Down / Wait": "down", "Down / Crowded": "down", "Down / No edge": "down",
    "Up · Setup": "up", "Up · Wait": "up", "Up · Crowded": "up", "Up · No edge": "up",
    "Down · Setup": "down", "Down · Wait": "down", "Down · Crowded": "down", "Down · No edge": "down",
}
_HYPE_CLASS = {
    "Building": "up", "Emerging": "up", "Peaking": "down", "Fading": "down",
    "Thin": "none", "Pump": "down", "Quiet": "none", "Real": "up",
}


def _link(url: str, text: str) -> str:
    """Anchor only for http(s). Other schemes (javascript:, data:, …) render as text."""
    if not url:
        return escape(text)
    try:
        scheme = (urlparse(url.strip()).scheme or "").lower()
    except ValueError:
        return escape(text)
    if scheme not in ("http", "https"):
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


def _intensity_tick(r: dict) -> str:
    """Loudness intensity: ✓ elevated, ~ present, – missing."""
    if not r.get("available"):
        return '<span class="tick mix">–</span>'
    if r.get("elevated"):
        return _tick_html("support")
    return _tick_html("mixed")


def _boards_bit(dec) -> str:
    """ApeWisdom per-board counts folded into the platforms row sample."""
    subs = getattr(dec, "reddit_subs", None) or {}
    if not subs:
        return ""
    order = ("WSB", "stocks", "investing", "StockMarket", "Daytrading", "options", "4chan")
    bits = [f"{k} {int(subs[k])}" for k in order if subs.get(k)]
    bits += [f"{k} {int(n)}" for k, n in sorted(subs.items()) if k not in order and n]
    return " · ".join(bits)


def _platform_href(name: str, dec) -> str:
    rel = getattr(dec, "related", None) or {}
    key = {"StockTwits": "stocktwits", "ApeWisdom": "apewisdom", "Reddit": "reddit",
           "X": "x_search", "YouTube": "x_search"}.get(name)
    return rel.get(key) or ""


def _platforms_table(dec, *, skip: frozenset[str] | None = None) -> str:
    """Where talk is happening. Skip News by default — Wire & tape owns coverage volume."""
    skip = skip if skip is not None else frozenset({"News"})
    rows = [r for r in (getattr(dec, "platforms", None) or []) if r.get("platform") not in skip]
    if not rows:
        return ""
    boards = _boards_bit(dec)
    body_parts = []
    for r in rows:
        mult = "—" if r.get("multiple") is None else f'{r["multiple"]}×'
        elev = " ↑" if r.get("elevated") else ""
        cls = "" if r.get("available") else "off"
        sample = r.get("sample") or ""
        if r.get("platform") == "ApeWisdom" and boards:
            sample = f"{boards}" + (f" · {sample}" if sample else "")
        name = r["platform"]
        name_html = _link(_platform_href(name, dec), name) if _platform_href(name, dec) else f'<b>{escape(name)}</b>'
        if _platform_href(name, dec):
            name_html = f'<b>{name_html}</b>'
        body_parts.append(
            f'<tr class="{cls}"><td>{_intensity_tick(r)}</td>'
            f'<td>{name_html}</td>'
            f'<td>{r["now"]:g} {escape(r["unit"])}</td><td>{r["normal"]:g}</td>'
            f'<td>{mult}{elev}</td><td>{_fmt_voices(r)}</td>'
            f'<td class="small muted">{escape(sample)}</td></tr>')
    body = "".join(body_parts)
    return (f'<table class="board"><tr><td></td><td><b>Platform</b></td><td><b>Now</b></td>'
            f'<td><b>Normal</b></td><td><b>Talk vs usual</b></td><td><b>Voices / upvotes</b></td>'
            f'<td><b>Sample / boards</b></td></tr>{body}</table>')


def _judge_hype(dec) -> str:
    """✓ real/building hype behind a directional setup; ✗ pump/peak risk; ~ quiet/thin."""
    verdict = (getattr(dec, "hype_verdict", "") or "").lower()
    short = getattr(dec, "hype_short", "Quiet")
    lean = _call_lean(getattr(dec, "setup", "") or "", getattr(dec, "p_up", None),
                      getattr(dec, "bias", "") or "")
    if "pump" in verdict or short == "Peaking":
        return "fight"
    if short in ("Quiet", "Thin") or "no hype" in verdict or "thin hype" in verdict:
        return "mixed"
    if lean == 0:
        return "mixed"
    if short in ("Building", "Emerging", "Real") or "real hype" in verdict:
        return "support"
    return "mixed"


def _judge_street(st: dict, lean: int) -> str:
    if not st or not (st.get("available") or st.get("pill")):
        return "mixed"
    label = st.get("label") or ""
    sdir = 1 if label == "Bullish" else -1 if label == "Bearish" else 0
    rec = (st.get("recommendation_key") or "").lower()
    if sdir == 0:
        if any(w in rec for w in ("buy", "outperform", "overweight", "strong buy")):
            sdir = 1
        elif any(w in rec for w in ("sell", "underperform", "underweight", "strong sell")):
            sdir = -1
    if sdir == 0 or lean == 0:
        return "mixed"
    return "support" if sdir == lean else "fight"


def _judge_evidence(card) -> str:
    """Strong evidence supports trusting the setup; thin evidence fights conviction."""
    lvl = getattr(card, "level", "") or ""
    v = int(getattr(card, "verified", 0) or 0)
    if lvl == "VERIFIED" or v >= 70:
        return "support"
    if lvl in ("UNCONFIRMED", "CHATTER") or v < 30:
        return "fight"
    return "mixed"


def _judge_horizon(h, lean: int) -> str:
    if lean == 0:
        return "mixed"
    if h.p_up >= 55:
        return "support" if lean > 0 else "fight"
    if h.p_up <= 45:
        return "support" if lean < 0 else "fight"
    return "mixed"


def _longer_landings(dec) -> str:
    """~2m / ~6m as history landing bands only — no second/third chance-up % (option A)."""
    bits = []
    for h in getattr(dec, "horizons", []) or []:
        if getattr(h, "sessions", 0) == 10:
            continue
        landing = h.target_text() if h.target is not None else h.range_text()
        if not landing or landing == "—":
            bit = f'~{escape(h.label)}: thin history'
        else:
            prior = f", history higher {h.prior}%" if getattr(h, "prior", None) is not None else ""
            bit = f'~{escape(h.label)} usual {escape(landing)}{escape(prior)}'
        bits.append(bit)
    if not bits:
        return ""
    return (f'<p class="small muted" style="margin:6px 0 0"><b>Longer range</b> (history only, not a second call): '
            f'{", ".join(bits)}</p>')


def _hype_box(dec) -> str:
    """Compact hype read under the catalyst call — tick vs setup."""
    short = getattr(dec, "hype_short", "Quiet")
    vel = f"{dec.velocity}×" if getattr(dec, "velocity", None) else "—"
    cls = _HYPE_CLASS.get(short, "none")
    kind = _judge_hype(dec)
    return (
        f'<div class="stat"><div class="k">{_tick_html(kind)} Hype</div>'
        f'<div class="v"><span class="pill {cls}">{escape(short)}</span></div>'
        f'<div class="s">{escape(getattr(dec, "hype_verdict", "No hype"))}, score '
        f'{getattr(dec, "hype_score", 0)}/100, {vel} usual, '
        f'{getattr(dec, "breadth", 0)} platform(s)</div></div>'
    )


def _related_strip(dec, ticker: str = "") -> str:
    """Click-outs under the call. Prefer full related_links; overlay any dec.related URLs."""
    from trade_researcher.dataflows.sources.street import related_links
    rel: dict = {}
    if ticker:
        rel.update(related_links(ticker))
    rel.update(getattr(dec, "related", None) or {})
    if not rel and not ticker:
        return ""
    order = (("stocktwits", "StockTwits"), ("reddit", "Reddit"), ("apewisdom", "ApeWisdom"),
             ("x_search", "X search"), ("yahoo", "Yahoo analysis"))
    parts = [_link(rel[k], label) for k, label in order if rel.get(k)]
    return f'<div class="related"><b class="small muted">Related:</b> {", ".join(parts)}</div>' if parts else ""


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


def _where_talked(dec, ticker: str = "", *, include_related: bool = False) -> str:
    """Loudness: platforms + threads. Related lives under the call (R2); optional here."""
    plats = _platforms_table(dec)
    threads = _top_threads(dec)
    related = _related_strip(dec, ticker) if include_related else ""
    if not (plats or threads or related):
        return ""
    short = getattr(dec, "hype_short", "Quiet")
    vel = f"{dec.velocity}× usual" if getattr(dec, "velocity", None) else "—"
    breadth = getattr(dec, "breadth", 0)
    note = (f'<p class="small muted" style="margin:0 0 6px">'
            f'Hype: {escape(short)}, {escape(vel)}, {breadth} platform(s) hot</p>')
    return (f'<div class="social"><h2>Where it\'s talked about</h2>{note}'
            f'{plats}{threads}{related}</div>')


def _reading_vs_setup(direction: int, has_data: bool, lean: int) -> str:
    """Map a board reading to support / fight / mixed vs the catalyst setup."""
    if not has_data or direction == 0 or lean == 0:
        return "mixed"
    return "support" if direction == lean else "fight"


def _leans_the_call(dec, verification=None) -> str:
    """Judgment board: ✓/✗/~ vs setup. No Street; no loudness-only sources."""
    from trade_researcher.desk.decision import WEIGHTS
    skip = {"Street", "Reddit", "ApeWisdom", "X", "YouTube"}
    lean = _call_lean(getattr(dec, "setup", "") or "", getattr(dec, "p_up", None),
                      getattr(dec, "bias", "") or "")
    rows = [r for r in (getattr(dec, "board", None) or [])
            if WEIGHTS.get(r.source, 0) > 0 and r.source not in skip]
    if not rows and not (verification and getattr(verification, "triggers", None)):
        return ""
    body = ""
    if rows:
        parts = []
        for r in rows:
            kind = _reading_vs_setup(r.direction, r.has_data, lean)
            cls = "" if r.has_data else "off"
            parts.append(
                f'<tr class="{cls}"><td>{_tick_html(kind)}</td>'
                f'<td><b>{escape(r.source)}</b></td><td>{escape(r.detail)}</td></tr>')
        body = (f'<table class="board"><tr><td></td><td><b>Source</b></td><td><b>What it shows</b></td></tr>'
                f'{"".join(parts)}</table>')
    flagged = ""
    if verification is not None and verification.triggers:
        items = []
        for t in verification.triggers:
            items.append(f"<li><b>{escape(t.source)}</b>: {_link(getattr(t, 'url', '') or '', t.headline)}</li>")
        flagged = ('<p class="small muted" style="margin:10px 0 2px">What flagged it in the scan:</p>'
                   f'<ul class="list small">{"".join(items)}</ul>')
    return f'<div class="social"><h2>What leans the call</h2>{body}{flagged}</div>'


def _sources_and_talk(dec, verification, ticker: str = "") -> str:
    """Two jobs: where talk is (loudness) + what leans the call (judgment ticks)."""
    return _where_talked(dec, ticker) + _leans_the_call(dec, verification)


def _statements_block(dec) -> str:
    rows = getattr(dec, "statements", None) or []
    if not rows:
        return ""
    lean = _call_lean(getattr(dec, "setup", "") or "", getattr(dec, "p_up", None),
                      getattr(dec, "bias", "") or "")
    items = []
    for s in rows:
        d = s.get("direction")
        sdir = 1 if d == "up" else -1 if d == "down" else 0
        kind = _reading_vs_setup(sdir, True, lean)
        text = _link(s.get("url") or "", s.get("text") or s.get("source") or "statement")
        items.append(
            f'<li>{_tick_html(kind)} <b>{escape(s.get("tag") or s.get("source") or "Statement")}</b> — {text}</li>')
    return f'<h2>Statements / policy</h2><ul class="list small">{"".join(items)}</ul>'


def _invalidation_line(card, dec) -> str:
    """Muted kill line under chance · bias · action — first-viewport story beat."""
    wrong = (getattr(card, "wrong_if", None) or getattr(dec, "changes_it", None) or "").strip()
    if not wrong:
        return ""
    # Keep short: first clause / ~120 chars.
    short = wrong.split(";")[0].split(".")[0].strip()
    if len(short) > 120:
        short = short[:117].rstrip() + "…"
    return f'<p class="inval-line kill-line"><b>Invalidated if</b> {escape(short)}</p>'


def _story_section(title: str, body: str, *, open_: bool = True) -> str:
    """Collapsible dense chapter: visible summary + optional open body."""
    if not (body or "").strip():
        return ""
    open_attr = " open" if open_ else ""
    return (
        f'<details class="story-section"{open_attr}>'
        f'<summary>{escape(title)}</summary>{body}</details>'
    )


def _why_against(dec) -> str:
    """Evidence-style checklist for reasons for / against the call."""
    def rows(items: list[str], kind: str) -> str:
        parts = []
        for text in items:
            if ": " in text:
                label, detail = text.split(": ", 1)
            else:
                label, detail = text, ""
            detail_html = f'<br><span class="small muted">{escape(detail)}</span>' if detail else ""
            parts.append(
                f'<div class="check">{_tick_html(kind)}'
                f'<span><b>{escape(label)}</b>{detail_html}</span></div>')
        return "".join(parts)

    fors = list(getattr(dec, "reasons_for", None) or [])
    against = list(getattr(dec, "reasons_against", None) or [])
    for_html = rows(fors, "support") or (
        f'<div class="check">{_tick_html("mixed")}<span class="muted">No strong for-reasons.</span></div>')
    against_html = rows(against, "fight") or (
        f'<div class="check">{_tick_html("mixed")}'
        f'<span class="muted">Nothing firm the other way.</span></div>')
    return (f'<div class="grid2">'
            f'<div><h2>Why this call</h2>{for_html}</div>'
            f'<div><h2>Against</h2>{against_html}</div></div>')


def _street_chip(st: dict, lean: int = 0) -> str:
    """Decision-box Street chip: consensus first, tick vs setup."""
    if not (st.get("pill") or st.get("available")):
        return ""
    rec = st.get("recommendation_key") or ""
    n = st.get("n_analysts")
    if rec and n:
        headline = f"{rec}, {n} analysts"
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
    sub = ", ".join(sub_bits) if sub_bits else (st.get("note") or "")
    kind = _judge_street(st, lean)
    return (
        f'<div class="stat"><div class="k">{_tick_html(kind)} Street</div>'
        f'<div class="v">{escape(headline)}</div>'
        f'<div class="s">{escape(sub)}</div></div>')


def _street_pt_cell(action: dict) -> str:
    """Per-firm target: Raises $1,419 → $1,430 / Maintains $1,250 / $X / —."""
    pt = action.get("price_target")
    prior = action.get("prior_target")
    verb = (action.get("pt_action") or "").strip()
    if isinstance(pt, (int, float)) and isinstance(prior, (int, float)) and prior != pt:
        move = verb or ("Raises" if pt > prior else "Lowers")
        return f"{escape(move)} ${prior:,.2f} → ${pt:,.2f}"
    if isinstance(pt, (int, float)):
        if verb and verb.lower() not in ("", "nan", "none"):
            return f"{escape(verb)} ${pt:,.2f}"
        return f"${pt:,.2f}"
    if verb and verb.lower() not in ("", "nan", "none"):
        return escape(verb)
    return "—"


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
    consensus = ", ".join(consensus_bits) if consensus_bits else escape(st.get("pill") or "Street")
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
            firm_url = a.get("url") or (getattr(dec, "related", None) or {}).get("yahoo") or ""
            firm_html = _link(firm_url, firm) if firm_url else escape(firm)
            rows_html.append(
                f"<tr><td>{escape(a.get('date') or '—')}</td>"
                f"<td>{firm_html}</td>"
                f"<td>{escape(action)}</td>"
                f"<td>{grade}</td>"
                f"<td>{_street_pt_cell(a)}</td></tr>")
        body = ("<table class=\"board\"><tr><td><b>Date</b></td><td><b>Firm</b></td>"
                "<td><b>Action</b></td><td><b>From → To</b></td><td><b>Target</b></td></tr>"
                f"{''.join(rows_html)}</table>")
    news = st.get("rating_news") or []
    news_html = ""
    if news:
        news_html = "<p class=\"small muted\" style=\"margin:8px 0 2px\">Rating news</p><ul class=\"list small\">" + "".join(
            f"<li>{escape(n.get('date') or '')} · {_link(n.get('url') or '', n.get('title') or '')} "
            f"<span class=\"muted\">({escape(n.get('publisher') or '')})</span></li>"
            for n in news[:5]) + "</ul>"
    return f'<div class="street-box">{head}{body}{news_html}</div>'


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


def _call_lean(setup: str = "", p_up: int | None = None, bias: str = "") -> int:
    """+1 bullish lean, −1 bearish, 0 flat — used to judge whether tape supports the call."""
    if bias == "Up" or setup.startswith("Up"):
        return 1
    if bias == "Down" or setup.startswith("Down"):
        return -1
    # Legacy labels from older reports / tests
    if setup == "Bullish setup":
        return 1
    if setup == "Bearish setup":
        return -1
    if p_up is not None:
        if p_up >= 55:
            return 1
        if p_up <= 45:
            return -1
    return 0


def _tick_html(kind: str) -> str:
    """kind: support | mixed | fight."""
    mark, cls = {"support": ("✓", "ok"), "fight": ("✗", "bad")}.get(kind, ("~", "mix"))
    return f'<span class="tick {cls}" title="{escape(kind)}">{mark}</span>'


def _judge_coverage(n: int) -> tuple[str, str, str]:
    if n >= 6:
        return "support", f"{n} stories", "busy wire — the story is live"
    if n >= 1:
        return "mixed", f"{n} stories", "some coverage — thin but not silent"
    return "mixed", "Quiet", "no named articles — not a fight, just empty tape"


def _judge_tone(rail: dict, lean: int) -> tuple[str, str, str]:
    tone = rail.get("net_tone")
    pos, neg, neu = rail.get("positive"), rail.get("negative"), rail.get("neutral")
    counts = ""
    if pos is not None or neg is not None:
        counts = f"{pos or 0} pos, {neu or 0} neu, {neg or 0} neg, "
    if tone is None:
        return "mixed", "—", "no Massive sentiment tags"
    if tone >= 0.15:
        bias, bias_dir = "leans up", 1
    elif tone <= -0.15:
        bias, bias_dir = "leans down", -1
    else:
        return "mixed", "mixed", f"{counts}coverage bias unclear (not a buy/sell)"
    if lean == 0:
        return "mixed", bias, f"{counts}no clear setup to compare against"
    if bias_dir == lean:
        return "support", bias, f"{counts}coverage skew matches the call"
    return "fight", bias, f"{counts}coverage skew fights the call"


def _judge_shorts(rail: dict, lean: int) -> tuple[str, str, str]:
    spf = rail.get("short_pct_float")
    si = rail.get("short_interest")
    dtc = rail.get("days_to_cover")
    chg = rail.get("si_change_vs_prior_report_pct")
    head = f"{spf:g}% of float" if spf is not None else (_fmt_si(si) if si is not None else "—")
    bits = []
    if dtc is not None:
        bits.append(f"{dtc} days to cover")
    kind = "mixed"
    if chg is not None:
        if chg >= 10:
            bits.append(f"SI rising {chg:+.0f}% — more crowded short")
            if lean > 0:
                kind = "fight"  # building shorts into bullish lean
            elif lean < 0:
                kind = "support"
        elif chg <= -10:
            bits.append(f"SI falling {chg:+.0f}% — shorts covering")
            if lean > 0:
                kind = "support"
            elif lean < 0:
                kind = "fight"
        else:
            bits.append(f"SI {chg:+.0f}% vs prior")
    shift = rail.get("short_vol_ratio_shift_pts")
    if shift is not None and abs(shift) >= 3:
        bits.append("fresh shorting pressure" if shift > 0 else "shorting pressure easing")
        if kind == "mixed":
            if lean > 0 and shift > 0:
                kind = "fight"
            elif (lean > 0 and shift < 0) or (lean < 0 and shift > 0):
                kind = "support"
            elif lean < 0 and shift < 0:
                kind = "fight"
    return kind, head, ", ".join(bits) if bits else "short structure from FINRA"


def _judge_peers(rail: dict, lean: int) -> tuple[str, str, str]:
    vs5 = rail.get("vs_peers_5d_pts")
    mine = rail.get("ret_5d_pct")
    med = rail.get("peer_median_5d_pct")
    if vs5 is None:
        return "mixed", "—", "no related-company moves"
    mine_txt = f"{mine:+.1f}%" if mine is not None else "—"
    med_txt = f"{med:+.1f}%" if med is not None else "—"
    head = f"{vs5:+.1f} pts (5d)"
    if abs(vs5) < 2:
        return "mixed", head, f"you {mine_txt}, peers {med_txt}, moving with the group"
    leading = vs5 >= 2
    if lean == 0:
        story = "leading the group" if leading else "lagging the group (company-specific)"
        return "mixed", head, f"you {mine_txt}, peers {med_txt}, {story}"
    if lean > 0:
        if leading:
            return "support", head, f"you {mine_txt}, peers {med_txt}, idiosyncratic strength"
        return "fight", head, f"you {mine_txt}, peers {med_txt}, lagging (not a sector lift)"
    if leading:
        return "fight", head, f"you {mine_txt}, peers {med_txt}, leading vs a bearish lean"
    return "support", head, f"you {mine_txt}, peers {med_txt}, lagging supports a bearish lean"


def _deal_tick(tags: list, lean: int) -> str:
    """Judgment mark for a catalyst headline vs the call lean."""
    tags_l = {t.lower() for t in (tags or [])}
    # Dilution / offering fights bullish, supports bearish.
    if tags_l & {"offering"}:
        kind = "fight" if lean > 0 else "support" if lean < 0 else "mixed"
    elif tags_l & {"fda", "guidance", "contract", "m&a"}:
        kind = "support" if lean > 0 else "fight" if lean < 0 else "mixed"
    else:
        kind = "mixed"
    return _tick_html(kind)


def _overall_tick(kinds: list[str]) -> tuple[str, str]:
    support = sum(1 for k in kinds if k == "support")
    fight = sum(1 for k in kinds if k == "fight")
    if support > fight:
        return "support", "supports the call"
    if fight > support:
        return "fight", "fights the call"
    return "mixed", "mixed with the call"


def _massive_rail(dossier, setup: str = "", p_up: int | None = None, bias: str = "") -> str:
    """Wire & tape with ✓/~ /✗ judgment vs the catalyst setup."""
    from trade_researcher.dataflows.sources import massive

    rail = massive.rail_from_dossier(dossier)
    if not rail.get("available"):
        return ""
    news_m = dossier.m("massive_news") if hasattr(dossier, "m") else {}
    for k in ("positive", "negative", "neutral"):
        if news_m.get(k) is not None:
            rail[k] = news_m[k]

    lean = _call_lean(setup, p_up, bias)
    days = rail.get("days") or 14
    n = rail.get("articles") or 0
    wire_n, media_n = rail.get("wire_count") or 0, rail.get("media_count") or 0

    cov_k, cov_h, cov_s = _judge_coverage(n)
    if n:
        cov_s = f"{cov_s}, {wire_n} PR, {media_n} media, {days}d"
    tone_k, tone_h, tone_s = _judge_tone(rail, lean)
    short_k, short_h, short_s = _judge_shorts(rail, lean)
    peer_k, peer_h, peer_s = _judge_peers(rail, lean)

    overall_k, _overall_label = _overall_tick([cov_k, tone_k, short_k, peer_k])
    meaning = {
        "support": "Tape mostly lines up with the setup: confirmation, not a reason to size up alone.",
        "fight": "Tape mostly fights the setup: treat as caution until coverage, shorts, or peers flip.",
        "mixed": "Tape is split: live story but not a clean confirm or deny of the call.",
    }[overall_k]
    overall = (f'<p class="overall">{_tick_html(overall_k)} <b>Overall</b> '
               f'<span class="small">{escape(meaning)}</span></p>')

    def chip(label, kind, head, sub):
        return (f'<div class="stat"><div class="k">{_tick_html(kind)} {escape(label)}</div>'
                f'<div class="v">{escape(str(head))}</div><div class="s">{escape(sub)}</div></div>')

    tape = (
        f'<div class="tape">'
        f'{chip("Coverage", cov_k, cov_h, cov_s)}'
        f'{chip("Coverage bias", tone_k, tone_h, tone_s)}'
        f'{chip("Short pressure", short_k, short_h, short_s)}'
        f'{chip("Stock vs peers", peer_k, peer_h, peer_s)}'
        f'</div>'
    )

    deals = [s for s in (rail.get("deals") or []) if "Rating" not in (s.get("tags") or [])][:6]
    deals_html = ""
    if deals:
        items = []
        for s in deals:
            tags = s.get("tags") or []
            tag_html = "".join(f'<span class="tag">{escape(t)}</span>' for t in tags)
            reason = f': {escape(s["reason"])}' if s.get("reason") else ""
            items.append(
                f'<div class="story">{_deal_tick(tags, lean)} {tag_html}'
                f'{_link(s.get("url") or "", s.get("title") or "story")}'
                f' <span class="meta">{escape(s.get("date") or "")}, {escape(s.get("publisher") or "")}'
                f', {escape(s.get("tone") or "")}</span>{reason}</div>')
        deals_html = f'<p class="small"><b>Headlines</b></p>{"".join(items)}'

    deal_urls = {s.get("url") for s in deals if s.get("url")}
    deal_titles = {s.get("title") for s in deals if s.get("title")}
    rest = [s for s in (rail.get("stories") or [])
            if s.get("title") not in deal_titles and (not s.get("url") or s.get("url") not in deal_urls)]
    rest = sorted(rest, key=lambda s: 0 if s.get("kind") == "wire" else 1)[:3]
    stories_html = ""
    if rest:
        items = []
        for s in rest:
            kind = "PR" if s.get("kind") == "wire" else "media"
            tone = (s.get("tone") or "").lower()
            sdir = 1 if tone in ("positive", "bullish") else -1 if tone in ("negative", "bearish") else 0
            tick = _tick_html(_reading_vs_setup(sdir, bool(tone), lean))
            reason = f': {escape(s["reason"])}' if s.get("reason") else ""
            items.append(
                f'<li>{tick} {escape(s.get("date") or "")}, <span class="tag">{kind}</span> '
                f'{_link(s.get("url") or "", s.get("title") or "story")}'
                f' <span class="muted">({escape(s.get("publisher") or "")}, {escape(s.get("tone") or "")})</span>'
                f'{reason}</li>')
        stories_html = (f'<p class="small"><b>Recent tape</b> '
                        f'<span class="muted">(top 3, tick vs setup)</span></p>'
                        f'<ul class="list small">{"".join(items)}</ul>')

    peers = rail.get("peers") or []
    peers_html = ""
    if peers:
        cells = []
        for p in peers[:6]:
            r5, r20 = p.get("ret_5d_pct"), p.get("ret_20d_pct")
            r5_txt = f"{r5:+.1f}%" if r5 is not None else "—"
            r20_txt = f"{r20:+.1f}%" if r20 is not None else "—"
            cells.append(
                f'<tr><td><b>{escape(p.get("ticker") or "?")}</b></td>'
                f'<td>{escape(r5_txt)}</td><td>{escape(r20_txt)}</td></tr>')
        peers_html = (f'<p class="small"><b>Related names</b></p><table class="board">'
                      f'<tr><td><b>Ticker</b></td><td><b>5d</b></td><td><b>20d</b></td></tr>'
                      f'{"".join(cells)}</table>')

    return (f'<div class="massive"><h2 style="margin-top:0">Wire &amp; tape (Massive)</h2>'
            f'{overall}{tape}{deals_html}{stories_html}{peers_html}</div>')


def _gates_html(dec) -> str:
    """Chance / Evidence / Sources checklist under the Bias · Action headline."""
    gates = getattr(dec, "gates", None) or []
    if not gates:
        return ""
    chips = []
    for g in gates:
        cls = "ok" if g.passed else "bad"
        chips.append(
            f'<span class="gate {cls}"><span class="mark">{g.mark}</span>'
            f'<b>{escape(g.name)}</b> {escape(g.detail)}</span>')
    score = getattr(dec, "gate_score", None)
    label = f"{score}/3" if score is not None else ""
    return (f'<div class="gates" title="Tradability: 3/3 Setup · 2/3 Wait · 0–1/3 No edge">'
            f'<span class="muted small" style="align-self:center">{escape(label)}</span>'
            f'{"".join(chips)}</div>')


def decision_box(dec, card, *, include_kill: bool = True, scenarios: str = "") -> str:
    """Setup, chance · bias · action, kill, then gates/stats/recipes (story-first)."""
    cls = _SETUP_CLASS.get(dec.setup, "none")
    bias = getattr(dec, "bias", "") or ""
    action = getattr(dec, "action", "") or ""
    arrow = ("↑" if bias == "Up" or dec.side == "up"
             else "↓" if bias == "Down" or dec.side == "down" else "→")
    lean = _call_lean(dec.setup, dec.p_up, bias)
    label = getattr(dec, "display_setup", None) or dec.setup
    usable = getattr(dec, "act_up", None)
    if usable is None:
        usable = dec.p_up
    raw = dec.p_up
    conv = getattr(dec, "conviction", 0) or 0
    tape = getattr(dec, "tape_vs_lean", "mixed") or "mixed"
    if dec.target is not None:
        band = (f"${dec.target_low:,.2f}–${dec.target_high:,.2f}"
                if dec.target_low is not None and dec.target_high is not None else "—")
        typ = f", typical {dec.typical:+.1f}%" if dec.typical is not None else ""
        call_v = f'{usable}% usable, {escape(dec.target_text())}'
        call_s = (f'raw {raw}%, conviction {conv}/100, tape {escape(tape)}, '
                  f'~10d, usual {escape(band)}{typ}, {escape(dec.confidence)} confidence')
    else:
        call_v = f'{usable}% usable up'
        call_s = (f'raw {raw}%, conviction {conv}/100, tape {escape(tape)}, '
                  f'~10d, {escape(dec.confidence)} confidence')
    call = (f'<div class="stat"><div class="k">Act on (~2 weeks)</div>'
            f'<div class="v">{call_v}</div><div class="s">{call_s}</div></div>')
    metrics = (
        f'<ul class="call-points">'
        f'<li class="call-metrics call-highlight">'
        f'<span class="m">usable {usable}%</span>'
        f'<span class="m">raw {raw}%</span>'
        f'<span class="m">bias {escape(bias or "—")}</span>'
        f'<span class="m">action {escape(action or "—")}</span></li></ul>'
    )
    scenario = scenario_line(card)
    scenario_html = f'<p class="scenario">{escape(scenario)}</p>' if scenario else ""
    gap = getattr(card, "news_gap", "") or ""
    gap_html = f'<p class="gap">{escape(gap)}</p>' if gap else ""
    kill = _invalidation_line(card, dec) if include_kill else ""
    usable_line = getattr(dec, "usable_recipe", "") or ""
    recipe = getattr(dec, "chance_recipe", "") or ""
    recipe_bits = []
    if usable_line:
        recipe_bits.append(escape(usable_line))
    if recipe:
        recipe_bits.append(escape(recipe))
    recipe_html = (f'<div class="recipe">{"<br>".join(recipe_bits)}</div>'
                   if recipe_bits else "")
    street_pill = _street_chip(getattr(dec, "street", None) or {}, lean)
    ev_kind = _judge_evidence(card)
    headline = (getattr(card, "headline", None) or "").strip()
    heading = f'<div class="call-title"><p class="expect">{escape(headline)}</p></div>' if headline else ""
    return f"""
  <div class="decision {cls}">
    <div class="call-lead">
    {heading}
    <div class="setup">{arrow} {escape(label)}</div>
    {metrics}
    {kill}
    </div>
    {scenarios}
    {scenario_html}
    {gap_html}
    {_gates_html(dec)}
    <div class="stats">
      {call}
      {_hype_box(dec)}
      {street_pill}
      <div class="stat"><div class="k">{_tick_html(ev_kind)} Evidence</div>
        <div class="v">{escape(_REAL[card.level])}</div>
        <div class="s">{card.verified}/100, {escape(CATALYST_TYPES.get(card.catalyst_type, "catalyst").lower())}</div></div>
    </div>
    {recipe_html}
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
    # Prefer linking the first hard timeline URL as justification when present.
    justify = next((getattr(m, "url", "") for m in (card.timeline or [])
                    if getattr(m, "url", "") and m.kind in _HARD), "")
    parts = []
    for i in card.verification:
        label = _link(justify, i.label) if (i.hit and justify) else escape(i.label)
        label = f"<b>{label}</b>"
        parts.append(
            f'<div class="check"><span class="{"ok" if i.hit else "no"}">{"✓" if i.hit else "–"}</span>'
            f'<span>{label}<br><span class="small muted">{escape(i.detail)}</span></span>'
            f'<span class="small muted">{i.points}/{i.out_of}</span></div>')
    kind = CATALYST_TYPES.get(card.catalyst_type, "catalyst")
    return (f'<p><b>{escape(_REAL[card.level])}</b> — {card.verified}/100 for a {escape(kind.lower())}. '
            f'<span class="small muted">Scored on what this kind of catalyst needs.</span></p>{"".join(parts)}')


def _card_nav(ticker: str) -> str:
    jumps = "".join(
        f'<button type="button" data-nav="{name}">{label}</button>'
        for name, label in (
            ("decision", "Decision"), ("evidence", "Evidence"),
            ("chatter", "Chatter"), ("price", "Price"),
        ))
    return (f'<div class="card-nav" data-ticker="{escape(ticker)}">'
            '<button type="button" data-nav="board">← Board</button>'
            '<button type="button" data-nav="prev">Previous</button>'
            '<button type="button" data-nav="next">Next</button>'
            f'{jumps}<span class="pos"></span></div>')


def _watch_kill_list(card, kill_html: str) -> str:
    """WATCH checklist plus the invalidation / kill line (kill_html already escaped)."""
    items = [f"<li>{escape(str(w))}</li>" for w in (getattr(card, "watch", None) or [])[:8]]
    watch = f'<ul class="watch-points">{"".join(items)}</ul>' if items else ""
    parts = [p for p in (watch, kill_html or "") if p]
    if not parts:
        return '<p class="muted small">No watch items.</p>'
    return "".join(parts)

def _call_narrative_html(card) -> str:
    """Blip / near-term lean / what's happening — the MD call prose that was missing."""
    bits: list[str] = []
    blip = (getattr(card, "blip", None) or "").strip()
    if blip:
        bits.append(f'<p class="lead"><b>Near-term:</b> {escape(blip)}</p>')
    near = (getattr(card, "near", None) or "").strip()
    near_why = (getattr(card, "near_why", None) or "").strip()
    if near:
        why = f" — {escape(near_why)}" if near_why else ""
        bits.append(f'<p class="small">{escape(near)}{why}</p>')
    happening = (getattr(card, "happening", None) or "").strip()
    headline = (getattr(card, "headline", None) or "").strip()
    if happening and happening != headline:
        bits.append(
            f'<p class="muted small"><b>What\'s happening:</b> {escape(happening)}</p>'
        )
    return "".join(bits)


def _signals_html(dossier) -> str:
    signals = getattr(dossier, "signals", None) or []
    if not signals:
        return ""
    rows = "".join(
        f'<li><b>{escape(s.code)}</b> — {escape(s.meaning)}'
        f' <span class="small muted">({escape(s.evidence)})</span></li>'
        for s in signals
    )
    return _story_section("Code signals", f'<ul class="list small">{rows}</ul>', open_=False)


def _prose_block(title: str, text: str, *, open_: bool = True, limit: int = 4000) -> str:
    """Escaped multi-line model/vendor prose in a collapsible section."""
    body = (text or "").strip()
    if not body:
        return ""
    if len(body) > limit:
        body = body[:limit].rstrip() + "…"
    lines = "<br>".join(escape(line) for line in body.splitlines())
    return _story_section(title, f'<div class="small">{lines}</div>', open_=open_)


def _debate_html(state: dict | None) -> str:
    hist = ((state or {}).get("debate") or {}).get("history") or ""
    return _prose_block("Bull / Bear debate", hist, open_=False)


def _radar_findings_html(state: dict | None) -> str:
    report = (state or {}).get("radar_report") or ""
    return _prose_block(
        "Radar: what is not being discussed", report, open_=False, limit=2000
    )


def _call_quiet_marks(dec) -> str:
    """Go/No, usable/raw chance, headline expect, and ~2w target — quiet marks under the call."""
    verdict = "Go" if getattr(dec, "action", "") == "Setup" else "No"
    act = getattr(dec, "act_up", None)
    if act is None:
        act = getattr(dec, "p_up", None)
    raw = getattr(dec, "p_up", None)
    if act is None and raw is None:
        chance_line = "—"
    elif act is None:
        chance_line = f"raw {raw}%"
    elif raw is None:
        chance_line = f"usable {act}%"
    else:
        chance_line = f"usable {act}% / raw {raw}%"
    target = dec.target_text() if hasattr(dec, "target_text") else "—"
    return (
        f'<div class="call-marks">'
        f'<p class="verdict">{verdict}</p>'
        f'<p class="small muted">{escape(chance_line)}</p>'
        f'<p class="target">{escape(target)}</p>'
        f'</div>'
    )


def card_html(r, rank: int, *, run_settings: dict | None = None) -> str:
    from .desk_home import _scenario_diagram_html, _scenario_paths

    card, d, k = r.outlook, r.dossier, r.derived
    dec = card.decision
    price = d.m("price")
    close = f"${price['close']:,.2f}" if price.get("close") else ""
    day = f"{price['ret_1d_pct']:+.1f}% last session" if price.get("ret_1d_pct") is not None else ""
    moved = (f"Last 5 days {price['ret_5d_pct']:+.1f}%, last month {price.get('ret_20d_pct', 0):+.1f}%"
             + (f" ({price['stage_text'].split(':', 1)[0]})" if price.get("stage_text") else "")) if price else ""
    radar = (f'<p class="muted small" style="margin:2px 0 0"><b>Under the radar:</b> {escape(card.radar)}</p>'
             if card.radar else "")
    tid = escape(r.ticker)
    horizons = ", ".join(
        f"{label} {escape(_horizon_target(dec, sessions))}"
        for label, sessions in (("~2w", 10), ("~2m", 42), ("~6m", 126)))
    prov = _provenance_strip_html(run_settings)
    scenarios = _scenario_diagram_html(_scenario_paths(r))
    decision = decision_box(dec, card, include_kill=True, scenarios=scenarios)
    return f"""
<article class="card" id="{tid}">
  <div class="full">
  {_card_nav(r.ticker)}
  <div class="card-story researcher-points">
  <div class="head"><span class="t">{rank}. {escape(r.ticker)}</span><span class="n">{escape(d.name)}</span>
    <span class="p">{close} <span class="small muted">{day}</span></span></div>
  <section class="card-sec" data-sec="call">
    <div id="{tid}-decision" class="jump" data-chapter="decision">{decision}</div>
    {_call_quiet_marks(dec)}
    {_related_strip(dec, r.ticker)}
  </section>
  <section class="card-sec" data-sec="why">
    {radar}
    {_call_narrative_html(card)}
    {_statements_block(dec)}
    {_why_against(dec)}
  </section>
  <section class="card-sec" data-sec="watch">
    {_watch_kill_list(card, "")}
  </section>
  <section class="card-sec" data-sec="evidence">
    <div class="grid2">
      <div id="{tid}-evidence" class="jump" data-chapter="evidence">{_story_section("How solid is the evidence?", _checks(card), open_=False)}{_data_gaps_html(d)}</div>
      <div>{_story_section("When it showed up (Mountain Time)", _timeline(card), open_=False)}</div>
    </div>
  </section>
  <section class="card-sec" data-sec="chatter">
    {_story_section("Street view", _street_block(dec), open_=False)}
    <div id="{tid}-chatter" class="jump" data-chapter="chatter">{_sources_and_talk(dec, r.verification, r.ticker)}</div>
    {_massive_rail(d, setup=getattr(dec, "setup", "") or "", p_up=getattr(dec, "p_up", None),
                   bias=getattr(dec, "bias", "") or "")}
    {_debate_html(r.state)}
    {_signals_html(d)}
    {_radar_findings_html(r.state)}
  </section>
  <section class="card-sec" data-sec="price">
    <h2 id="{tid}-price" class="jump" data-chapter="price">What the price has done</h2>
    <p class="horizon-targets">{horizons}</p>
    <p class="small muted">{escape(moved)}</p>{price_chart(d.history, card.timeline)}
    {_paths_and_base_rate(r, card, k, price, dec)}
  </section>
  {_sources_html(d)}
  {prov}
  </div>
  </div>
</article>"""

def _horizon_target(dec, sessions: int) -> str:
    """Dollar landing for a horizon row, or — when none."""
    h = dec.horizon(sessions) if hasattr(dec, "horizon") else None
    if h is not None and getattr(h, "target", None) is not None:
        return f"${h.target:,.2f}"
    if sessions == 10 and getattr(dec, "target", None) is not None:
        return f"${dec.target:,.2f}"
    return "—"


_SCREENED_SHOW = 5  # Also checked: a few best skipped, not the whole scan


def _screened_top(screened: list[tuple[str, str, str]], n: int = _SCREENED_SHOW) -> list[tuple[str, str, str]]:
    """Prefer qualified-but-capped finds over chatter-only when trimming the appendix."""
    def rank(item: tuple[str, str, str]) -> int:
        why = (item[2] or "").lower()
        if "only the best" in why or "--deep" in why or "--top" in why or "qualified" in why:
            return 0
        if "chatter" in why or "rumor" in why:
            return 2
        return 1
    return sorted(screened, key=rank)[:n]


def _ticker_filename(ticker: str) -> str:
    """Per-ticker report name. Raises ValueError when the ticker is not a safe path segment."""
    return f"{safe_ticker_component(ticker)}.html"


_TICKER_PAGE_JS = _CHART_JS + _CHAPTER_NAV_JS + """
document.addEventListener('DOMContentLoaded', function(){
  function isEmbed(){
    return new URLSearchParams(location.search).get('embed')==='1'
      && window.parent !== window;
  }
  function runId(){
    var m=location.pathname.match(/\\/run\\/([^/]+)\\//);
    return m ? decodeURIComponent(m[1]) : null;
  }
  function tickerFromHref(h){
    if(!h) return null;
    var base=h.split('/').pop().split('?')[0];
    if(base.slice(-5)==='.html') base=base.slice(0,-5);
    return base || null;
  }
  function parentDesk(ticker){
    var id=runId(); if(!id) return;
    var url='/dashboard?run='+encodeURIComponent(id);
    if(ticker) url+='&ticker='+encodeURIComponent(ticker);
    parent.location.href=url;
  }
  document.querySelectorAll('.card-nav [data-nav=prev]').forEach(function(b){
    b.disabled=!document.body.dataset.prev; });
  document.querySelectorAll('.card-nav [data-nav=next]').forEach(function(b){
    b.disabled=!document.body.dataset.next; });
  if(isEmbed()){
    document.documentElement.classList.add('embed');
    document.querySelectorAll('main > p.muted.small a').forEach(function(a){
      a.addEventListener('click', function(e){
        e.preventDefault();
        var href=a.getAttribute('href')||'';
        if(href==='report.html' || href.slice(-11)==='report.html'){ parentDesk(null); return; }
        var t=tickerFromHref(href); if(t) parentDesk(t);
      });
    });
  }
  document.body.addEventListener('click', function(e){
    var b=e.target.closest('[data-nav]'); if(!b) return;
    var nav=b.getAttribute('data-nav');
    if(nav==='board'){
      if(isEmbed()){ parentDesk(null); return; }
      location.href='report.html'; return;
    }
    if(nav==='prev' && document.body.dataset.prev){
      if(isEmbed()){ parentDesk(tickerFromHref(document.body.dataset.prev)); return; }
      location.href=document.body.dataset.prev; return;
    }
    if(nav==='next' && document.body.dataset.next){
      if(isEmbed()){ parentDesk(tickerFromHref(document.body.dataset.next)); return; }
      location.href=document.body.dataset.next; return;
    }
    if(nav==='decision'||nav==='evidence'||nav==='chatter'||nav==='price'){
      jumpToChapter(b, nav);
    }
  });
  chapterSpy();
});
"""


def _ticker_file_nav(prev_href: str | None, next_href: str | None) -> str:
    bits = ['<a href="report.html">Board</a>']
    if prev_href:
        bits.append(f'<a href="{escape(prev_href)}">Previous</a>')
    if next_href:
        bits.append(f'<a href="{escape(next_href)}">Next</a>')
    return '<p class="muted small">' + ", ".join(bits) + "</p>"


def _report_masthead() -> str:
    return '<header class="desk-masthead"><p class="brand">Trade <span>Researcher</span></p></header>'


def _ticker_page(title: str, body: str, prev_href: str | None, next_href: str | None) -> str:
    attrs = ""
    if prev_href:
        attrs += f' data-prev="{escape(prev_href)}"'
    if next_href:
        attrs += f' data-next="{escape(next_href)}"'
    return f"""<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Trade Researcher catalyst card: chance, bias, and action for one ticker.">
<title>{title}</title>
<style>{_CSS}</style></head><body class="show-detail"{attrs}><main>
{_report_masthead()}
{_ticker_file_nav(prev_href, next_href)}
<div class="report-panel paper-panel">{body}</div>
</main><script>{_TICKER_PAGE_JS}</script></body></html>"""


def _failed_ticker_page(result, as_of: str, prev_href: str | None, next_href: str | None) -> str:
    """A name with no decision. No chance, bias, action, or price."""
    ticker = escape(result.ticker) if isinstance(result.ticker, str) else ""
    if result.error:
        lead = f"<p><b>Run failed.</b> {escape(result.error)}</p>"
    else:
        lead = "<p><b>No call.</b></p>"
    body = f"<h1>{ticker}</h1>{lead}<p class=\"muted\">No chance, bias, or action for this name.</p>"
    title = f"{ticker}: Catalyst Desk {escape(as_of)}"
    return _ticker_page(title, body, prev_href, next_href)


def render_ticker(result, as_of: str, rank: int, *,
                  prev_href: str | None = None, next_href: str | None = None,
                  run_settings: dict | None = None) -> str:
    """One ticker's catalyst card, full card open, with links back to the batch and its neighbors."""
    card = result.outlook
    if card is None or card.decision is None or result.dossier is None:
        return _failed_ticker_page(result, as_of, prev_href, next_href)
    article = card_html(result, rank, run_settings=run_settings).replace(
        '<article class="card"', '<article class="card is-open show-full"', 1)
    title = f"{escape(result.ticker)}: Catalyst Desk {escape(as_of)}"
    return _ticker_page(title, article, prev_href, next_href)


def _move_class(value: object) -> str:
    """Right-aligned number, colored only when the session move has a sign."""
    text = "" if value is None else str(value).strip()
    if text.startswith("+"):
        return "num up"
    if text.startswith("-") and text != "—":
        return "num down"
    return "num"


def _board_table_html(rows_data: list[tuple]) -> str:
    """Landing: # Ticker Price Today Decision Usable Why."""
    body = []
    for rank, r, card, dec in rows_data:
        price, today = "—", "—"
        if r.dossier:
            p = r.dossier.m("price")
            if p.get("close"):
                price = f"${p['close']:,.2f}"
            if p.get("ret_1d_pct") is not None:
                today = f"{p['ret_1d_pct']:+.1f}%"
        headline = (getattr(card, "headline", None) or "").strip()
        why = escape(headline) if headline else "—"
        usable = dec.usable_text() if hasattr(dec, "usable_text") else dec.chance_text()
        body.append(
            f'<tr class="pick" data-ticker="{escape(r.ticker)}">'
            f'<td class="num">{rank}</td><td class="t"><a href="{escape(_ticker_filename(r.ticker))}">{escape(r.ticker)}</a></td>'
            f'<td class="num">{escape(price)}</td>'
            f'<td class="{_move_class(today)}">{escape(today)}</td>'
            f'<td class="setup">{escape(getattr(dec, "display_setup", None) or dec.setup)}</td>'
            f'<td class="num">{escape(usable)}</td>'
            f'<td class="why">{why}</td></tr>')
    if not body:
        return '<p class="muted">No catalyst cards in this run.</p>'
    return (
        '<div class="callboard-scroll" tabindex="0" role="region" aria-label="Ticker comparisons">'
        '<table class="callboard"><thead><tr>'
        '<th class="num">#</th><th>Ticker</th><th class="num">Price</th><th class="num">Today</th>'
        '<th>Decision</th><th class="num">Usable</th><th>Why</th></tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table></div>')


def render(results, as_of: str, screened: list[tuple[str, str, str]] | None = None, record: str = "",
           lookback: str = "", run_settings: dict | None = None) -> str:
    """Seven-column board first; one ticker card at a time (Board / Previous / Next)."""
    from .report import summary_rows

    rows = summary_rows(results)
    by_ticker = {r.ticker: r for r in results}
    board_rows, cards = [], []
    for row in rows:
        r = by_ticker[row["ticker"]]
        card = row["card"]
        if not card or not card.decision:
            continue
        dec = card.decision
        board_rows.append((row["rank"], r, card, dec))
        cards.append(card_html(r, row["rank"], run_settings=run_settings))
    if screened:
        shown = _screened_top(screened)
        more = len(screened) - len(shown)
        more_note = (f'<p class="muted small">+{more} more screened this run '
                     f'(showing the {_SCREENED_SHOW} strongest skips).</p>' if more > 0 else "")
        skipped = (
            '<details class="appendix" open><summary>Also checked, not analysed '
            f'({len(screened)})</summary>'
            '<ul class="list small">' + "".join(
                f"<li><b>{escape(t)}</b>: {escape(what)}: <span class=\"muted\">{escape(why)}</span></li>"
                for t, what, why in shown) + f"</ul>{more_note}</details>")
    else:
        skipped = (
            '<details class="appendix"><summary>Also checked, not analysed</summary>'
            '<p class="muted">Nothing else was screened this run '
            '(tickers were requested by name, or every find went deep).</p></details>')
    prior_body = lookback or '<p class="muted">No earlier calls for these tickers yet.</p>'
    prior = f"<h2>Were our last calls right?</h2>{prior_body}"
    track_body = record or '<p class="muted">No track record yet.</p>'
    track = f'<details class="appendix" open><summary>Track record</summary>{track_body}</details>'
    return f"""<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Trade Researcher desk board: ranked catalyst calls with chance, bias, and action.">
<title>Trade Researcher {escape(as_of)}</title>
<style>{_CSS}</style></head><body><main>
{_report_masthead()}
<div class="report-panel paper-panel">
<div class="report-intro">
<h1>As of {escape(as_of)}</h1>
<p class="muted">Strongest catalyst call first. Click a row for the call-first card (Board / Previous / Next, or jump to Decision, Evidence, Chatter, and Price).
Decision = Bias / Action (stance from ~2w/~2m horizons; Action is tradability now: Setup / Wait / Crowded / No edge).
~2w / ~2m / ~6m targets are on the card: where similar weeks usually landed (not the Street target).
Times are Mountain. Research signal, not advice.</p>
</div>
<div id="board-view">{_board_table_html(board_rows)}</div>
<div id="detail-view">{"".join(cards)}</div>
<div id="desk-foot">
{prior}
{track}
{skipped}
</div>
</div>
</main><script>{_JS}</script></body></html>"""
