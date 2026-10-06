"""Catalyst Desk reports: one ranked summary for the batch and a full file per ticker."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from catalyst_desk.dataflows.symbols import safe_ticker_component

from .runner import CatalystResult


def _pct(v) -> str:
    return "—" if v is None else f"{v:+.1f}%"


def summary_rows(results: list[CatalystResult]) -> list[dict]:
    rows = []
    for rank, r in enumerate(results, 1):
        d, call, k = r.dossier, r.call, r.derived
        rows.append({
            "rank": rank,
            "ticker": r.ticker,
            "skew": k.get("skew") or ("FAILED" if r.error else "REVIEW"),
            "expected_move": _pct(k.get("expected_move_pct")) if k else "—",
            "p_up_down": f"{k['p_up_pct']}/{k['p_down_pct']}" if k else "—",
            "confidence": k.get("confidence", "—") if k else "—",
            "horizon": f"{call['horizon_days']}d" if call else "—",
            "catalyst": (f"{call['primary_catalyst']} ({call['catalyst_date']})" if call else
                         (r.error or "see report")),
            "attention": d.attention if d else "—",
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
    if s.get("call_text"):
        parts.append("## The call\n" + s["call_text"])
    if r.derived:
        k = r.derived
        lines = [f"- Skew: **{k['skew']}**; expected move {_pct(k['expected_move_pct'])}, expected size "
                 f"±{k['expected_size_pct']}%; P(up) {k['p_up_pct']}%, P(down) {k['p_down_pct']}%",
                 f"- Confidence {k['confidence']}/100 (judge conviction {r.call.get('conviction')} × data coverage "
                 f"{round(100 * d.coverage)}%)"]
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
    for title, key in (("Social Pulse", "social_report"), ("Event Scanner", "event_report"),
                       ("Flow Reader", "flow_report"), ("Radar: what is not being discussed", "radar_report")):
        if s.get(key):
            parts.append(f"## {title}\n{s[key]}")
    if (s.get("debate") or {}).get("history"):
        parts.append("## Bull / Bear debate\n" + s["debate"]["history"])
    if d:
        parts.append("## Raw data\n" + "\n\n".join([s.get("social_data", ""), s.get("event_data", ""),
                                                    s.get("flow_data", "")]))
    return "\n\n".join(parts) + "\n"


def write_reports(results: list[CatalystResult], as_of: str, results_dir: str, discovered: dict | None = None) -> Path:
    folder = Path(results_dir) / "catalyst" / f"{as_of}_{datetime.now():%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)
    rows = summary_rows(results)
    table = ["| # | Ticker | Skew | Exp. move | P up/down | Confidence | Horizon | Primary catalyst | Attention | "
             "Events | Flags |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    table += [f"| {r['rank']} | {r['ticker']} | {r['skew']} | {r['expected_move']} | {r['p_up_down']} | "
              f"{r['confidence']} | {r['horizon']} | {r['catalyst']} | {r['attention']} | {r['events']} | "
              f"{r['flags']} |" for r in rows]
    blips = [f"**{r['ticker']}** — {r['blip']}" for r in rows if r["blip"]]
    found = [f"- {t}: {why}" for t, why in (discovered or {}).items()]
    summary = [f"# Catalyst Desk — {as_of}", "Ranked by confidence-weighted expected move. Research signal, "
               "not advice; probabilities are the desk's judgment on the data shown in each report.",
               "\n".join(table), "## Blips\n" + "\n\n".join(blips)]
    if found:
        summary.append("## Discovered\n" + "\n".join(found))
    (folder / "summary.md").write_text("\n\n".join(summary) + "\n", encoding="utf-8")
    for r in results:
        (folder / f"{safe_ticker_component(r.ticker)}.md").write_text(_ticker_markdown(r), encoding="utf-8")
    payload = [{"ticker": r.ticker, "error": r.error, "seconds": r.seconds, "call": r.call, "derived": r.derived,
                "attention": r.dossier.attention if r.dossier else None,
                "event_score": r.dossier.event_score if r.dossier else None,
                "coverage": r.dossier.coverage if r.dossier else None,
                "signals": [vars(s) for s in r.dossier.signals] if r.dossier else [],
                "metrics": {k: v.metrics for k, v in {**r.dossier.social, **r.dossier.blocks}.items()}
                if r.dossier else {}} for r in results]
    (folder / "run.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return folder
