"""Source ids, fetch-status labels, and batch run_settings for the honest card."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from trade_researcher import __version__

if TYPE_CHECKING:
    from trade_researcher.desk.runner import CatalystResult
    from trade_researcher.desk.signals import Dossier

Status = Literal["ok", "empty", "unavailable", "not_read"]

_NOT_READ_MARKERS = (
    "left out of a past-dated",
    "not read for this as-of",
    "live snapshot; left out",
)
_EMPTY_MARKERS = (
    "no listed",
    "no earnings",
    "no analyst",
    "no business",
    "no quarterly",
    "no posts",
    "no messages",
    "none found",
    "no article",
    "no form",
)
# Transport-ish notes that start with "no " but are failures, not empty looks.
_UNAVAILABLE_NO_PREFIX = ("no route", "no such host", "no connection", "no network")


def classify(*, available: bool, note: str = "", has_body: bool = True) -> Status:
    """Fixed vocabulary for a fetch: ok, empty, unavailable, or not_read."""
    n = (note or "").lower()
    if any(m in n for m in _NOT_READ_MARKERS):
        return "not_read"
    if not available:
        if any(m in n for m in _UNAVAILABLE_NO_PREFIX):
            return "unavailable"
        if any(m in n for m in _EMPTY_MARKERS) or n.startswith("no "):
            return "empty"
        return "unavailable"
    if not has_body:
        return "empty"
    return "ok"


def _metrics_have_payload(metrics: dict) -> bool:
    """True when metrics hold a non-zero / non-empty signal (not just ``{count: 0}``)."""
    if not metrics:
        return False
    for value in metrics.values():
        if isinstance(value, bool):
            if value:
                return True
            continue
        if isinstance(value, (int, float)) and value != 0:
            return True
        if isinstance(value, (str, list, tuple, set, dict)) and value:
            return True
        if value not in (None, 0, 0.0, "", [], {}, False):
            return True
    return False


def _has_feed_body(feed) -> bool:
    return bool(feed.posts) or _metrics_have_payload(feed.metrics)


def _has_block_body(block) -> bool:
    return bool(block.lines) or _metrics_have_payload(block.metrics)


def attach(dossier: Dossier) -> list[dict[str, str]]:
    """Assign ``s1…`` ids and status on every feed/block. Idempotent."""
    n = 0
    for feed in [*dossier.social.values(), *dossier.consumer.values()]:
        if not getattr(feed, "source_id", ""):
            n += 1
            feed.source_id = f"s{n}"
        if not getattr(feed, "status", ""):
            feed.status = classify(
                available=feed.available, note=feed.note, has_body=_has_feed_body(feed))
    for block in dossier.blocks.values():
        if not getattr(block, "source_id", ""):
            n += 1
            block.source_id = f"s{n}"
        if not getattr(block, "status", ""):
            block.status = classify(
                available=block.available, note=block.note, has_body=_has_block_body(block))
    return sources_list(dossier)


def sources_list(dossier: Dossier) -> list[dict[str, str]]:
    """Ordered provenance rows for Sources appendices."""
    rows: list[dict[str, str]] = []
    for feed in [*dossier.social.values(), *dossier.consumer.values()]:
        sid = getattr(feed, "source_id", "") or ""
        if not sid:
            continue
        rows.append({
            "id": sid,
            "name": feed.platform,
            "as_of": dossier.as_of,
            "status": getattr(feed, "status", "") or classify(
                available=feed.available, note=feed.note, has_body=_has_feed_body(feed)),
        })
    for block in dossier.blocks.values():
        sid = getattr(block, "source_id", "") or ""
        if not sid:
            continue
        rows.append({
            "id": sid,
            "name": block.title,
            "as_of": dossier.as_of,
            "status": getattr(block, "status", "") or classify(
                available=block.available, note=block.note, has_body=_has_block_body(block)),
        })
    rows.sort(key=lambda r: int(r["id"][1:]) if r["id"][1:].isdigit() else r["id"])
    return rows


def vendors_answered(results: list[CatalystResult]) -> list[str]:
    """Unique source names that answered (ok or empty) on any ticker — never keys."""
    names: set[str] = set()
    for r in results:
        d = r.dossier
        if d is None:
            continue
        if not any(getattr(x, "source_id", "") for x in
                   [*d.social.values(), *d.consumer.values(), *d.blocks.values()]):
            attach(d)
        for row in sources_list(d):
            if row["status"] in {"ok", "empty"}:
                names.add(row["name"])
    return sorted(names)


def run_settings(config: dict[str, Any], as_of: str, results: list[CatalystResult], *,
                 debate_rounds: int = 1) -> dict[str, Any]:
    """Batch provenance for ``run.json`` — names only, never secrets."""
    return {
        "as_of": as_of,
        "version": __version__,
        "llm_provider": str(config.get("llm_provider") or ""),
        "quick_think_llm": str(config.get("quick_think_llm") or ""),
        "deep_think_llm": str(config.get("deep_think_llm") or ""),
        "judge_samples": int(config.get("judge_samples") or 1),
        "debate_rounds": int(debate_rounds),
        "vendors": vendors_answered(results),
    }


def sources_markdown(dossier: Dossier) -> str:
    from html import escape

    rows = sources_list(dossier)
    if not rows:
        return ""
    lines = [
        f"- [{escape(r['id'])}] {escape(r['name'])} · as of {escape(r['as_of'])} · {escape(r['status'])}"
        for r in rows
    ]
    return "## Sources\n\n" + "\n".join(lines)


def provenance_strip_text(settings: dict[str, Any] | None) -> str:
    """One-line strip for the card; empty when settings are missing (legacy runs)."""
    if not settings:
        return ""
    vendors = settings.get("vendors") or []
    vendor_bit = ", ".join(str(v) for v in vendors[:12]) if vendors else "none"
    if len(vendors) > 12:
        vendor_bit += ", …"
    return (
        f"As of {settings.get('as_of') or '—'} · "
        f"{settings.get('llm_provider') or '—'} · "
        f"quick {settings.get('quick_think_llm') or '—'} · "
        f"deep {settings.get('deep_think_llm') or '—'} · "
        f"v{settings.get('version') or '—'} · "
        f"vendors: {vendor_bit}"
    )
