"""Catalyst Desk reports: one ranked summary for the batch and a full file per ticker."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from catalyst_desk.dataflows.symbols import safe_ticker_component

from .outlook import confidence, lean, move_range, story
from .runner import CatalystResult

LEGEND = ("Story real?: is the catalyst confirmed (an SEC filing or company release, independent outlets, the price reacting, the crowd), 0-100. Lean: how lopsided the odds are and how big the expected move is, 0-100 (60+ strong, 40+ moderate, under 25 none). Next few days: the direction, the move range and how sure. Into catalyst: the odds the stock ends higher or lower by the date in By.")


def _pct(v) -> str:
    return "—" if v is None else f"{v:+.1f}%"


def _next(near: dict, k: dict) -> str:
    """The next-sessions call in words: 'rise +1 to +6%, moderate (58%)'."""
    p = k.get("near_probability_pct") or near["probability_pct"]
    verb = {"up": "rise", "down": "fall", "flat": "flat"}.get(near["direction"], near["direction"])
    lo, hi = move_range(near)
    size = "" if near["direction"] == "flat" else f" {lo:+g} to {hi:+g}%"
    return f"{verb}{size}, {confidence(p).split(',')[0]} ({p}%)"


def summary_rows(results: list[CatalystResult]) -> list[dict]:
    rows = []
    for rank, r in enumerate(results, 1):
        d, call, k = r.dossier, r.call, r.derived
        card = r.outlook
        rows.append({
            "card": card,
            "rating": card.rating if card else "—",
            "verified": f"{story(card.level)} ({card.verified})" if card else "—",
            "edge": f"{lean(card.edge)} ({card.edge})" if card else "—",
            "next": _next(call["near_term"], k) if call and call.get("near_term") else "—",
            "headline": (call.get("headline") or call.get("primary_catalyst", "")) if call else "",
            "odds": f"{k['p_down_pct']}% down / {k['p_up_pct']}% up" if k else "—",
            "by": card.by if card else "—",
            "rank": rank,
            "ticker": r.ticker,
            "skew": k.get("skew") or ("FAILED" if r.error else "REVIEW"),
            "expected_move": _pct(k.get("expected_move_pct")) if k else "—",
            "p_up_down": f"{k['p_up_pct']}/{k['p_down_pct']}" if k else "—",
            "horizon": f"{call['horizon_days']}d" if call else "—",
            "catalyst": (f"{call['primary_catalyst']} ({call['catalyst_date']})" if call else
                         (r.error or "see report")),
            "attention": d.attention if d else "—",
            "consumer": d.consumer_score if d else "—",
            "events": d.event_score if d else "—",
            "flags": ", ".join(s.code for s in d.signals) if d else "",
            "blip": call.get("blip", "") if call else "",
        })
    return rows


def _ticker_markdown(r: CatalystResult) -> str:
    d, s = r.dossier, r.state
    parts = [f"# {r.ticker} — Catalyst Desk, {d.as_of if d else ''}"]
    if r.error:
        parts.append(f"**Run failed:** {r.error}")
    if d:
        parts.append(f"{d.name} · {d.sector}")
    card = r.outlook
    if card:
        parts.append("## Catalyst brief\n" + card.markdown())
    if s.get("call_text"):
        parts.append("## The call\n" + s["call_text"])
    if r.derived:
        k = r.derived
        lines = [f"- Skew: **{k['skew']}**; expected move {_pct(k['expected_move_pct'])}, expected size "
                 f"±{k['expected_size_pct']}%; P(up) {k['p_up_pct']}%, P(down) {k['p_down_pct']}%"]
        if card:
            lines.append(f"- {card.rating}: verified {card.verified}/100 ({card.level}), edge {card.edge}/100; "
                         f"rank score 0.4 × verified + 0.6 × edge = {card.score}")
        if k.get("options_implied_move_pct"):
            lines.append(f"- Options price ±{k['options_implied_move_pct']}% to the nearest expiry; the scenarios "
                         f"expect {k['size_vs_options']}x that")
        if k.get("probabilities_normalized"):
            lines.append("- The judge's probabilities did not sum to 100 and were scaled.")
        parts.append("## Computed from the call (code, not model)\n" + "\n".join(lines))
    if d:
        parts.append("## Signals computed in code\n" + d.render_signals())
        gaps = d.gaps()
        if gaps:
            parts.append("## Data gaps\n" + "\n".join(f"- {g}" for g in gaps))
    for title, key in (("Trend Spotter: consumer attention", "trend_report"), ("Social Pulse", "social_report"), ("Event Scanner", "event_report"),
                       ("Flow Reader", "flow_report"), ("Radar: what is not being discussed", "radar_report")):
        if s.get(key):
            parts.append(f"## {title}\n{s[key]}")
    if (s.get("debate") or {}).get("history"):
        parts.append("## Bull / Bear debate\n" + s["debate"]["history"])
    if d:
        parts.append("## Raw data\n" + "\n\n".join([s.get("consumer_data", ""), s.get("social_data", ""),
                                                    s.get("event_data", ""),
                                                    s.get("flow_data", "")]))
    return "\n\n".join(parts) + "\n"


def write_reports(results: list[CatalystResult], as_of: str, results_dir: str, discovered: dict | None = None) -> Path:
    folder = Path(results_dir) / "catalyst" / f"{as_of}_{datetime.now():%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)
    rows = summary_rows(results)
    table = ["| # | Ticker | Catalyst | Rating | Story real? | Lean | Next few days | Into catalyst | By |",
             "|---|---|---|---|---|---|---|---|---|"]
    table += [f"| {r['rank']} | {r['ticker']} | {r['headline']} | {r['rating']} | {r['verified']} | {r['edge']} | "
              f"{r['next']} | {r['skew']} {r['odds']} | {r['by']} |" for r in rows]
    cards = [r["card"].markdown() for r in rows if r["card"]]
    found = [f"- {t}: {why}" for t, why in (discovered or {}).items()]
    summary = [f"# Catalyst Desk — {as_of}", f"Best first. {LEGEND} Research signal, not advice.",
               "\n".join(table), "## Catalyst briefs\n" + "\n\n---\n\n".join(cards)]
    if found:
        summary.append("## Discovered\n" + "\n".join(found))
    (folder / "summary.md").write_text("\n\n".join(summary) + "\n", encoding="utf-8")
    for r in results:
        (folder / f"{safe_ticker_component(r.ticker)}.md").write_text(_ticker_markdown(r), encoding="utf-8")
    payload = [{"ticker": r.ticker, "error": r.error, "seconds": r.seconds, "call": r.call, "derived": r.derived,
                "rating": r.outlook.rating if r.outlook else None,
                "verified": r.outlook.verified if r.outlook else None,
                "edge": r.outlook.edge if r.outlook else None,
                "rank_score": r.outlook.score if r.outlook else None,
                "attention": r.dossier.attention if r.dossier else None,
                "consumer_score": r.dossier.consumer_score if r.dossier else None,
                "event_score": r.dossier.event_score if r.dossier else None,
                "coverage": r.dossier.coverage if r.dossier else None,
                "signals": [vars(s) for s in r.dossier.signals] if r.dossier else [],
                "metrics": {k: v.metrics for k, v in
                            {**r.dossier.social, **r.dossier.consumer, **r.dossier.blocks}.items()}
                if r.dossier else {}} for r in results]
    (folder / "run.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return folder
