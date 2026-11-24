"""Trade Researcher data: hard events around one ticker: SEC filings, earnings, insider trades, news, prediction markets.

Everything countable is counted here, in code: which filings landed when and
what their 8-K items mean, how many days to the next earnings report, the beat
rate and the average move after past reports, insider buying against selling.
The agents read these results; they do not recompute them.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf

from trade_researcher.dataflows.vendors import polymarket, sec_edgar
from trade_researcher.dataflows.vendors.yahoo.news import get_news_yfinance

logger = logging.getLogger(__name__)


@dataclass
class Block:
    """One source's findings: lines for the agents, metrics for the code, and gaps."""

    title: str
    available: bool
    metrics: dict = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    note: str = ""
    # Dated moments for the catalyst timeline: {"at": ISO time or date, "kind", "source", "text"}.
    timeline: list[dict] = field(default_factory=list)
    # Honest-card provenance (filled by desk.provenance.attach).
    source_id: str = ""
    status: str = ""  # ok | empty | unavailable | not_read

    def render(self) -> str:
        head = f"### {self.title}"
        if not self.available or self.status in {"unavailable", "not_read", "empty"}:
            label = self.status or ("unavailable" if not self.available else "empty")
            return f"{head}\n<{label}: {self.note}; this is not an absence of events>"
        body = [head] + ([f"_{self.note}_"] if self.note else [])
        if self.metrics:
            body.append("Computed metrics: " + "; ".join(f"{k}={v}" for k, v in self.metrics.items()))
        return "\n".join(body + self.lines)


def _date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


# ------------------------------------------------------------------ SEC filings

# What an 8-K item announces (sec.gov/about/forms/form8-k.pdf).
ITEMS_8K = {
    "1.01": "material agreement signed",
    "1.02": "material agreement terminated",
    "1.03": "bankruptcy or receivership",
    "1.05": "cybersecurity incident",
    "2.01": "acquisition or disposition completed",
    "2.02": "results of operations (earnings)",
    "2.03": "new debt obligation",
    "2.04": "debt acceleration triggered",
    "2.05": "exit or restructuring costs",
    "2.06": "material impairment",
    "3.01": "delisting notice or listing-rule failure",
    "3.02": "unregistered equity sale",
    "3.03": "change to shareholder rights",
    "4.01": "auditor changed",
    "4.02": "prior financials no longer reliable",
    "5.01": "change in control",
    "5.02": "director/officer departure or appointment",
    "5.03": "charter or bylaw amendment",
    "5.07": "shareholder vote results",
    "7.01": "Regulation FD disclosure",
    "8.01": "other material event",
    "9.01": "financial statements and exhibits",
}
# Items that usually move a price on their own, as against routine paperwork.
MATERIAL_ITEMS = {"1.01", "1.02", "1.03", "1.05", "2.01", "2.03", "2.04", "2.05", "2.06", "3.01", "3.02",
                  "4.01", "4.02", "5.01", "5.02", "8.01"}
# On the timeline an earnings 8-K is a primary source too, though the earnings block already scores it.
_PRIMARY_ITEMS = MATERIAL_ITEMS | {"2.02"}
_OFFERING_FORMS = ("S-1", "S-3", "F-1", "F-3", "424B")
_HOLDER_FORMS = ("SC 13D", "SC 13G", "SCHEDULE 13D", "SCHEDULE 13G")
_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
_ARCHIVES = "https://www.sec.gov/Archives/edgar/data"


def _filing_url(cik: str, accession: str, primary_doc: str = "") -> str:
    """Clickable EDGAR document (or index) URL when accession is present."""
    if not cik or not accession:
        return ""
    try:
        cik_n = str(int(str(cik).lstrip("0") or "0"))
    except ValueError:
        cik_n = str(cik).lstrip("0") or cik
    acc_nodash = accession.replace("-", "")
    if primary_doc:
        return f"{_ARCHIVES}/{cik_n}/{acc_nodash}/{primary_doc}"
    return f"{_ARCHIVES}/{cik_n}/{acc_nodash}/{accession}-index.html"
_FORM_MEANING = {"S-1": "registration of new shares", "S-3": "shelf registration of new shares",
                 "F-1": "registration of new shares", "F-3": "shelf registration of new shares",
                 "424B5": "prospectus: shares being sold now", "424B3": "prospectus: shares for resale",
                 "424B4": "prospectus: offering priced", "424B2": "prospectus supplement",
                 "SC 13D": "an investor crossed 5% with intent to influence", "SC 13G": "an investor crossed 5%",
                 "SCHEDULE 13D": "an investor crossed 5% with intent to influence",
                 "SCHEDULE 13G": "an investor crossed 5%"}


def sec_filings(ticker: str, as_of: str, days: int = 45) -> Block:
    """Filings in the ``days`` before ``as_of``, with each 8-K's items spelled out."""
    title = f"SEC filings, last {days} days"
    try:
        cik = sec_edgar.cik_for(ticker)
    except Exception as exc:  # noqa: BLE001 - an unreachable map is a gap, not a failure
        return Block(title, False, note=f"SEC ticker map unavailable ({type(exc).__name__})")
    if not cik:
        return Block(title, False, note=f"{ticker} is not an SEC filer (non-US listing, fund or crypto)")
    try:
        recent = sec_edgar._fetch_json(_SUBMISSIONS.format(cik=cik))["filings"]["recent"]
    except Exception as exc:  # noqa: BLE001
        return Block(title, False, note=f"SEC submissions unavailable ({type(exc).__name__})")

    end, start = _date(as_of), _date(as_of) - timedelta(days=days)

    def _at(key, i, default=""):
        vals = recent.get(key) or []
        return vals[i] if i < len(vals) and vals[i] else default

    rows = []
    for i, form in enumerate(recent["form"]):
        filed = _date(recent["filingDate"][i])
        if start <= filed <= end:
            rows.append({
                "date": recent["filingDate"][i],
                "form": form,
                "items": _at("items", i),
                "desc": _at("primaryDocDescription", i),
                "accepted": _at("acceptanceDateTime", i, recent["filingDate"][i]),
                "accession": _at("accessionNumber", i),
                "primary_doc": _at("primaryDocument", i),
                "url": _filing_url(cik, _at("accessionNumber", i), _at("primaryDocument", i)),
            })

    def count(match, within=days):
        cut = end - timedelta(days=within)
        return sum(1 for r in rows if match(r["form"].upper()) and _date(r["date"]) >= cut)

    def starts(*prefixes):
        return lambda form: form.startswith(prefixes)

    def form4(form):
        return form in ("4", "4/A")

    material = sorted({it.strip() for r in rows if r["form"].startswith("8-K")
                       for it in r["items"].split(",") if it.strip() in MATERIAL_ITEMS})
    metrics = {
        "filings": len(rows),
        "8k_last_10d": count(starts("8-K"), 10),
        "8k_last_45d": count(starts("8-K")),
        "material_8k_items": [f"{it} {ITEMS_8K[it]}" for it in material] or "none",
        "form4_last_10d": count(form4, 10),
        "form4_last_45d": count(form4),
        "form144_last_45d": count(starts("144")),
        "offering_filings": count(starts(*_OFFERING_FORMS)),
        "holder_13d_13g": count(starts(*_HOLDER_FORMS)),
    }
    lines, timeline = [], []
    for r in rows:
        f, items, desc = r["form"], r["items"], r["desc"]
        if f in ("4", "4/A", "144"):
            continue  # counted above; one line each would bury the rest
        meaning = "; ".join(ITEMS_8K.get(it.strip(), it.strip()) for it in items.split(",") if it.strip())
        link = f" {r['url']}" if r["url"] else ""
        lines.append(f"- {r['date']} {f}" + (f": {meaning}" if meaning else "")
                     + (f" ({desc})" if desc and not meaning else "") + link)
        moving = f.startswith(("8-K", *_OFFERING_FORMS, *_HOLDER_FORMS)) and (
            not f.startswith("8-K") or any(it.strip() in _PRIMARY_ITEMS for it in items.split(",")))
        if moving and _date(r["date"]) >= end - timedelta(days=14):
            what = "; ".join(f"{it.strip()} {ITEMS_8K.get(it.strip(), '')}" for it in items.split(",")
                             if it.strip() in _PRIMARY_ITEMS) or _FORM_MEANING.get(f.split("/")[0], desc or "filed")
            timeline.append({"at": r["accepted"], "kind": "primary", "source": f"SEC {f}", "text": what,
                             "url": r["url"]})
    return Block(title, True, metrics, lines or ["- no filings beyond Forms 4/144 in the window"], timeline=timeline)


# --------------------------------------------------------------------- earnings

def earnings(ticker: str, as_of: str, prices: pd.DataFrame | None) -> Block:
    """The next report date and, from past reports, the beat rate and the move that followed."""
    title = "Earnings"
    try:
        dates = yf.Ticker(ticker).get_earnings_dates(limit=12)
    except Exception as exc:  # noqa: BLE001
        return Block(title, False, note=f"earnings calendar unavailable ({type(exc).__name__})")
    if dates is None or dates.empty:
        return Block(title, False, note="no earnings calendar for this symbol")

    dates = dates.copy()
    dates.index = pd.to_datetime(dates.index).tz_localize(None)
    as_of_ts = pd.Timestamp(as_of)
    upcoming = dates[dates.index.normalize() > as_of_ts].sort_index()
    past = dates[(dates.index.normalize() <= as_of_ts) & dates["Reported EPS"].notna()].sort_index(ascending=False)

    metrics: dict = {}
    if not upcoming.empty:
        nxt = upcoming.index[0]
        metrics["next_report"] = nxt.strftime("%Y-%m-%d %H:%M")
        metrics["days_to_report"] = (nxt.normalize() - as_of_ts).days
        est = upcoming["EPS Estimate"].iloc[0]
        if pd.notna(est):
            metrics["eps_estimate"] = round(float(est), 3)
    else:
        metrics["next_report"] = "not scheduled"
    timeline = []
    if not upcoming.empty:
        timeline.append({"at": upcoming.index[0].strftime("%Y-%m-%d"), "kind": "scheduled", "source": "Earnings",
                         "text": "next quarterly report" + (f", EPS estimate {metrics['eps_estimate']}"
                                                            if "eps_estimate" in metrics else "")})
    last = past.head(8)
    if not last.empty:
        surprises = last["Surprise(%)"].dropna()
        metrics["beats_last_8"] = f"{int((surprises > 0).sum())}/{len(surprises)}"
        metrics["avg_surprise_pct"] = round(float(surprises.mean()), 1) if len(surprises) else None
        moves = _post_report_moves(last.index, prices)
        if moves:
            metrics["avg_abs_move_after_report_pct"] = round(sum(abs(m) for m in moves) / len(moves), 1)
            metrics["moves_after_last_reports_pct"] = [round(m, 1) for m in moves]
    if past.empty:
        metrics["last_report"] = "none on record"
    else:
        days_since = (as_of_ts - past.index[0].normalize()).days
        metrics["last_report"] = f"{past.index[0]:%Y-%m-%d} ({days_since} days ago)"
    return Block(title, True, metrics, timeline=timeline)


def _post_report_moves(report_times, prices: pd.DataFrame | None) -> list[float]:
    """Close-to-close % move across each report: the close before it to the first close after.

    A report at or after 16:00 is priced the next session, one before the open the same session.
    """
    if prices is None or prices.empty:
        return []
    closes = prices.set_index(pd.to_datetime(prices["Date"]).dt.tz_localize(None).dt.normalize())["Close"]
    moves = []
    for t in report_times:
        day = t.normalize()
        reacts = day + pd.Timedelta(days=1) if t.hour >= 16 else day
        before = closes[closes.index < reacts]
        after = closes[closes.index >= reacts]
        if before.empty or after.empty or (after.index[0] - reacts).days > 4:
            continue
        moves.append(float(100 * (after.iloc[0] / before.iloc[-1] - 1)))
    return moves


# ----------------------------------------------------------------- insider flow

def sale_window(rows) -> dict:
    """Date span and price span of open-market sale rows. Prices come only from an "at price" clause."""
    dates, prices = [], []
    for row in rows:
        raw = row.get("Start Date")
        if hasattr(raw, "strftime"):
            dates.append(f"{raw:%Y-%m-%d}")
        elif raw:
            dates.append(str(raw)[:10])
        clause = re.search(r"at price ([0-9.]+(?:\s*-\s*[0-9.]+)?)", str(row.get("Text") or ""), re.I)
        if clause:
            prices += [float(n) for n in re.findall(r"\d+(?:\.\d+)?", clause.group(1))]
    out = {}
    if dates:
        out["sale_start"], out["sale_end"] = min(dates), max(dates)
    if prices:
        out["sale_price_low"], out["sale_price_high"] = min(prices), max(prices)
    return out


def insiders(ticker: str, as_of: str, days: int = 90) -> Block:
    """Open-market insider buys against sells over ``days``, in dollars (grants excluded)."""
    title = f"Insider transactions, last {days} days"
    try:
        table = yf.Ticker(ticker).insider_transactions
    except Exception as exc:  # noqa: BLE001
        return Block(title, False, note=f"insider data unavailable ({type(exc).__name__})")
    if table is None or table.empty:
        return Block(title, True, {"transactions": 0})
    table = table.copy()
    table["Start Date"] = pd.to_datetime(table["Start Date"], errors="coerce")
    end = pd.Timestamp(as_of)
    table = table[(table["Start Date"] <= end) & (table["Start Date"] > end - pd.Timedelta(days=days))]
    text = table["Text"].fillna("").str.lower()
    buys, sells = table[text.str.startswith("purchase")], table[text.str.startswith("sale")]
    metrics = {
        "open_market_buys": len(buys),
        "buy_value_usd": int(buys["Value"].fillna(0).sum()),
        "sales": len(sells),
        "sale_value_usd": int(sells["Value"].fillna(0).sum()),
        "distinct_buyers": buys["Insider"].nunique(),
        "distinct_sellers": sells["Insider"].nunique(),
        **sale_window(sells.to_dict("records")),
    }
    lines = [f"- {r['Start Date']:%Y-%m-%d} {r['Insider']} ({r['Position']}): {r['Text']} "
             f"${int(r['Value'] or 0):,}" for _, r in pd.concat([buys, sells]).sort_values("Start Date",
                                                                                           ascending=False).head(8).iterrows()]
    recent = table[table["Start Date"] > end - pd.Timedelta(days=14)]
    timeline = [{"at": f"{r['Start Date']:%Y-%m-%d}", "kind": "insider", "source": "Insider",
                 "text": f"{r['Insider']} ({r['Position']}): {r['Text'].split(' at ')[0]} ${int(r['Value'] or 0):,}"}
                for _, r in recent.iterrows()
                if str(r["Text"]).lower().startswith(("purchase", "sale")) and (r["Value"] or 0) >= 100_000][:4]
    return Block(title, True, metrics, lines, timeline=timeline)


# ------------------------------------------------------------- news and markets

def news(ticker: str, as_of: str, days: int = 7) -> Block:
    start = (_date(as_of) - timedelta(days=days)).strftime("%Y-%m-%d")
    try:
        text = get_news_yfinance(ticker, start, as_of)
    except Exception as exc:  # noqa: BLE001
        return Block("News", False, note=f"news unavailable ({type(exc).__name__})")
    if str(text).lstrip().startswith(("DATA_UNAVAILABLE", "NO_DATA_AVAILABLE")):
        return Block("News", False, note=str(text).split("\n", 1)[0])
    timeline = [{"at": f"{m.group(3)}T{m.group(4)}:00Z", "kind": "media", "source": m.group(2), "text": m.group(1)}
                for m in re.finditer(r"^### (.+) \(source: (.+?), (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) UTC\)$",
                                     str(text), re.MULTILINE)]
    # Yahoo has no sentiment score. The count lets the board say it looked.
    metrics = {"articles": len(timeline), "source": "yahoo"}
    return Block(f"News, {start} to {as_of}", True, metrics, lines=[str(text)], timeline=timeline)


def revenue(ticker: str, as_of: str) -> Block:
    """Quarterly revenue as filed with SEC by ``as_of``, and each quarter's change on the year before.

    The yardstick for a consumer trend: the report that would show it, and how
    large the business it has to move is. Fourth quarters are filed only inside
    the annual figure, so they are missing rather than derived.
    """
    title = "Quarterly revenue (SEC filings)"
    try:
        values, unit = sec_edgar.line_items("income_statement", ticker, "quarterly", as_of)["Revenue"]
    except Exception as exc:  # noqa: BLE001 - a non-filer or an unreachable SEC is a gap
        return Block(title, False, note=f"unavailable ({type(exc).__name__}: {str(exc)[:80]})")
    quarters = sorted((end, v) for (end, span), v in values.items() if span == 0)
    if not quarters or unit != "USD":
        return Block(title, False, note="no quarterly revenue filed")
    by_end = dict(quarters)

    def year_before(end: str) -> float | None:
        target = _date(end) - timedelta(days=365)
        return next((v for e, v in by_end.items() if abs((_date(e) - target).days) <= 10), None)

    rows = []
    for end, value in quarters[-6:]:
        prior = year_before(end)
        change = round(100 * (value / prior - 1), 1) if prior else None
        rows.append((end, value, change))
    last_end, last_value, last_change = rows[-1]
    metrics = {
        "last_quarter_end": last_end,
        "last_quarter_revenue_m": round(last_value / 1e6),
        "yoy_growth_pct": last_change,
        "growth_by_quarter_pct": [f"{e}:{c if c is not None else 'n/a'}" for e, _, c in rows],
    }
    lines = [f"- quarter to {e}: ${v / 1e6:,.0f}M" + (f" ({c:+.1f}% on a year earlier)" if c is not None else "")
             for e, v, c in rows]
    return Block(title, True, metrics, lines, note="fourth quarters sit inside the annual report and are not shown")


def prediction_markets(topic: str, as_of: str) -> Block:
    try:
        text = polymarket.get_prediction_markets(topic, 5, as_of)
    except Exception as exc:  # noqa: BLE001
        return Block("Prediction markets", False, note=f"unavailable ({type(exc).__name__})")
    return Block(f"Prediction markets matching '{topic}'", True, lines=[str(text)],
                 note="keyword match: a market may concern something else with the same name")
