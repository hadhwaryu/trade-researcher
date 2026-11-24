"""The catalyst brief: what happened, where it showed up and when, how well it is verified, and what to expect.

Everything here is computed from the dossier, the judge's call and (in watch
mode) the cross-verification; the model's words appear only as quoted text.

Two scores answer two different questions, each itemized so a reader can check it:

* **Verified** (0-100): is the catalyst real? A ladder of source quality:
  a primary source (an SEC filing, the company's own release, a statement) up
  to 40; independent outlets up to 25; the market's reaction (price, volume,
  new option positions) up to 20; the crowd and consumers up to 15. Levels:
  VERIFIED 70+, CORROBORATED 50+, REPORTED 30+, CHATTER 15+, else UNCONFIRMED.
* **Edge** (0-100): is there a lean worth acting on? How one-sided the odds
  into the catalyst are, up to 40; the size of the expected move, up to 20;
  how sure the next-sessions call is, up to 20; whether this stock's own
  history after big days agrees with it, 10; the judge's conviction,
  discounted by missing data, up to 10. The judge answers more than once
  (``judge_samples``) and the odds are averaged; when the runs lean opposite
  ways the edge is halved, since the evidence does not settle the direction.

The rating reads both: a strong or good setup needs the story verified (50+)
and an edge (60+ or 40+); an edge on an unverified story is speculative; a
verified story with no lean is a real catalyst with no clear edge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from trade_researcher.dataflows.date_window import get_current_date

from .decision import board_lines, decide, lines as decision_lines

_NY = ZoneInfo("America/New_York")
_MT = ZoneInfo("America/Denver")  # display stamps (Mountain); market-day cutoffs stay NY


@dataclass
class Item:
    """One scored line: what it is, the points it earned out of its maximum, and the evidence."""

    label: str
    points: int
    out_of: int
    detail: str

    @property
    def hit(self) -> bool:
        return self.points > 0


@dataclass
class Moment:
    at: datetime
    timed: bool
    kind: str
    source: str
    text: str
    url: str = ""

    def when(self, as_of: datetime, seen_until: datetime | None = None) -> str:
        """Mountain Time stamp, marked "(ahead)" when it is after the analysis date.

        Cutoffs still use New York calendar days (US market). Display is America/Denver.
        Anything already seen by ``seen_until`` has happened, whatever its date.
        """
        local = self.at.astimezone(_MT) if self.timed else self.at
        if self.timed:
            hour = local.strftime("%I").lstrip("0") or "12"
            stamp = f"{local:%b %-d} {hour}:{local:%M %p}"
            cutoff = datetime.combine(as_of.date() + timedelta(days=1), datetime.min.time(), tzinfo=_NY)
            ahead = self.at > max(cutoff, seen_until or cutoff)
        else:
            stamp = f"{local:%b %-d}"
            ahead = local.date() > as_of.date()
        return stamp + (" (ahead)" if ahead else "")


def news_gap_line(d) -> str:
    """The general news feed failed. Say so beside the news claim; do not treat it as silence."""
    block = d.blocks.get("news") if getattr(d, "blocks", None) is not None else None
    if block is None or block.available:
        return ""
    return f"General news is a gap: {block.note or 'unavailable'}"


def _odds_math(odds: str) -> str:
    """Strip the catalyst suffix from an odds line (comma or middle-dot form)."""
    text = odds or ""
    for sep in (", catalyst:", " · catalyst:"):
        if sep in text:
            return text.split(sep)[0].strip()
    return text.strip()


def scenario_line(card) -> str:
    """Scenario percents and the edge phrase, without recomputing them."""
    math = _odds_math(getattr(card, "odds", "") or "")
    phrase = getattr(card, "rating", "") or ""
    if math and phrase:
        return f"{math}. {phrase}."
    return math or phrase


@dataclass
class Brief:
    ticker: str
    name: str = ""
    as_of: str = ""
    # When a live brief was built; None for a past-dated run.
    seen_until: datetime | None = None
    headline: str = ""
    direction: str = ""
    rating: str = ""
    score: int = 0
    verified: int = 0
    level: str = ""
    edge: int = 0
    happening: str = ""
    radar: str = ""
    timeline: list[Moment] = field(default_factory=list)
    verification: list[Item] = field(default_factory=list)
    edge_items: list[Item] = field(default_factory=list)
    edge_notes: list[str] = field(default_factory=list)
    # What kind of catalyst it is (a key of CATALYST_TYPES); the evidence checklist is the one for that kind.
    catalyst_type: str = ""
    # The final call: the sentiment board, the two-week chance and the setup (``decision.Decision``).
    decision: object = None
    # Set when the general news feed failed. Massive stories are not a substitute.
    news_gap: str = ""
    # The one-phrase answer ("Moderate bearish", "No clear trade") and its tier for sorting, 3 strongest.
    signal: str = ""
    tier: int = 0
    # The summary table's cells and the plain-words paragraph.
    cells: dict = field(default_factory=dict)
    plain: str = ""
    next_week: str = ""
    market: list[str] = field(default_factory=list)
    near: str = ""
    near_why: str = ""
    base_rate: str = ""
    odds: str = ""
    by: str = ""
    scenarios: list[str] = field(default_factory=list)
    watch: list[str] = field(default_factory=list)
    wrong_if: str = ""
    blip: str = ""

    @property
    def strength(self) -> int:
        """The rank: edge weighs more, but an unverified story cannot rank high."""
        return self.score

    def title(self) -> str:
        name = f" · {self.name}" if self.name and self.name != self.ticker else ""
        dec = self.decision
        label = getattr(dec, "display_setup", None) or dec.setup
        usable = getattr(dec, "usable_text", None)
        chance = usable() if callable(usable) else dec.chance_text()
        call = (f"{label} · {chance}"
                + (f" · raw {dec.p_up}%" if getattr(dec, "usable_up", None) is not None else "")
                + (f" · conv {dec.conviction}" if getattr(dec, "conviction", None) else "")
                + (f" · target {dec.target_text()}" if getattr(dec, "target", None) else "")) if dec else self.signal
        return f"{self.ticker}{name} · {call} · evidence {_REAL[self.level].lower()} ({self.verified})"

    def sections(self) -> list[tuple[str, list[str]]]:
        """(heading, lines), the same in the terminal and in Markdown."""
        day = datetime.strptime(self.as_of, "%Y-%m-%d")
        timeline = [f"{m.when(day, self.seen_until):<22} {m.source}: {m.text}" for m in self.timeline]
        dec = self.decision
        decision = decision_lines(dec) if dec else []
        scenario = scenario_line(self)
        if scenario:
            decision = [decision[0], scenario, *decision[1:]] if decision else [scenario]
        board = board_lines(dec) if dec else []
        if self.news_gap:
            board.append(self.news_gap)
        out = [
            ("DECISION", decision),
            ("SENTIMENT BOARD", board),
            ("WHAT HAPPENED", [self.headline, self.happening] + ([f"Under the radar: {self.radar}"] if self.radar else [])),
            (f"EVIDENCE: {_REAL[self.level]} ({self.verified}/100) for a "
             f"{CATALYST_TYPES.get(self.catalyst_type, 'catalyst').lower()}",
             [f"{'✔' if i.hit else '✘'} {i.label} +{i.points}/{i.out_of}: {i.detail}" for i in self.verification]),
            ("WHEN IT SHOWED UP (Mountain Time, oldest first)", timeline or ["no dated mentions in the data"]),
            ("MARKET SO FAR", self.market),
            (f"INTO THE CATALYST — by {self.by}", [self.odds, *self.scenarios]),
            ("WATCH", self.watch[:4]),
            ("WRONG IF", [self.wrong_if]),
        ]
        return [(h, [x for x in lines if x]) for h, lines in out if any(lines)]

    def markdown(self) -> str:
        parts = [f"### {self.title()}"]
        for heading, lines in self.sections():
            if heading.startswith("WHERE"):
                parts.append(f"**{heading}**\n\n```\n" + "\n".join(lines) + "\n```")
            else:
                parts.append(f"**{heading}**\n\n" + "\n".join(f"- {x}" for x in lines))
        return "\n\n".join(parts)


# ------------------------------------------------------------------ timeline

def _parse(at: str) -> tuple[datetime, bool] | None:
    if not at:
        return None
    try:
        if "T" in at:
            moment = datetime.fromisoformat(at.replace("Z", "+00:00"))
            return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)), True
        return datetime.strptime(at[:10], "%Y-%m-%d"), False
    except ValueError:
        return None


def timeline(d, verification=None, days_back: int = 10, days_ahead: int = 60, media_cap: int = 4) -> list[Moment]:
    """Every dated mention in the dossier, oldest first: filings, releases, coverage, chatter, the tape, the calendar.

    Coverage is capped at the ``media_cap`` latest articles so filings and the
    tape are not buried; a release from the company's own wire always shows.
    """
    as_of = datetime.strptime(d.as_of, "%Y-%m-%d")
    start, end = as_of - timedelta(days=days_back), as_of + timedelta(days=days_ahead)
    sources = [*d.social.values(), *d.consumer.values(), *d.blocks.values()]
    raw = [e for s in sources if s is not None and s.available for e in getattr(s, "timeline", [])]
    if verification is not None:
        raw += [{"at": t.at.isoformat(), "kind": "flag", "source": f"Flagged by {t.source}",
                 "text": t.headline, "url": getattr(t, "url", "") or ""} for t in verification.triggers]
    moments = []
    for e in raw:
        parsed = _parse(e.get("at", ""))
        # Coverage and wire releases count only when they name the company: a release tagged with a dozen
        # tickers (a law firm's notice, a roundup) is about someone else.
        if parsed is None or (e.get("kind") in ("media", "wire")
                              and not names_company(e.get("text", ""), d.ticker, d.name)):
            continue
        at, timed = parsed
        naive = at.astimezone(_NY).replace(tzinfo=None) if timed else at
        if not start <= naive <= end:
            continue
        moments.append(Moment(at, timed, e.get("kind", ""), e.get("source", ""), e.get("text", ""),
                              url=e.get("url") or ""))
    unique = {}
    for m in moments:  # the same headline from two feeds, or two copies of one filing, show once
        unique.setdefault((m.source.lower()[:12], m.text.lower()[:60], _key(m).date()), m)
    moments = list(unique.values())
    media = sorted((m for m in moments if m.kind == "media"), key=_key)[-media_cap:]
    kept = [m for m in moments if m.kind != "media"] + media
    return sorted(kept, key=_key)


def names_company(text: str, ticker: str, name: str) -> bool:
    """Whether a headline is about this company: it names the ticker or the company, not just its sector."""
    core = _core(name)
    return bool(re.search(rf"(?<![A-Za-z]){re.escape(ticker)}(?![A-Za-z])", text)) or \
        (len(core) >= 3 and re.search(rf"\b{re.escape(core)}", text.lower()) is not None)


def _article_rows(d) -> list[dict] | None:
    """Per-article titles, or None when the block only has an aggregate tone.

    A missing list keeps today's net-tone vote. A present list is judged story
    by story, including when every tone is unrated.
    """
    block = d.blocks.get("massive_news")
    if block is None or not block.available:
        return None
    stories = block.metrics.get("stories")
    # Only an explicit story list is judged one by one. A missing or empty list
    # keeps the stored net tone (or Yahoo, when Massive has no articles).
    if not stories:
        return None
    return [{"title": s.get("title") or "", "date": str(s.get("date") or "")[:10],
             "tone": s.get("tone") or ""} for s in stories]


def _on_date(d, date: str) -> bool:
    try:
        day = datetime.strptime(date[:10], "%Y-%m-%d")
    except ValueError:
        return False
    as_of = datetime.strptime(d.as_of, "%Y-%m-%d")
    return as_of - timedelta(days=7) <= day <= as_of


def _move_sign(price: dict) -> int | None:
    """Sign of the move an article would have to agree with, or None when price is quiet."""
    ret5 = price.get("ret_5d_pct")
    if isinstance(ret5, (int, float)) and abs(ret5) >= 3:
        return 1 if ret5 > 0 else -1
    big = price.get("last_big_move_pct")
    if isinstance(big, (int, float)) and big != 0:
        return 1 if big > 0 else -1
    return None


def explaining_articles(d) -> list[dict]:
    """On-subject articles in the last 7 days whose tone matches the move."""
    rows = _article_rows(d)
    sign = _move_sign(d.m("price"))
    if not rows or sign is None:
        return []
    want = "positive" if sign > 0 else "negative"
    return [row for row in rows
            if row["tone"] == want and _on_date(d, row["date"])
            and names_company(row["title"], d.ticker, d.name)]


def _tone_vote(rows: list[dict], prefix: str, min_count: int) -> tuple[int, float, str]:
    pos = sum(row["tone"] == "positive" for row in rows)
    neg = sum(row["tone"] == "negative" for row in rows)
    rated = pos + neg + sum(row["tone"] == "neutral" for row in rows)
    tone = (pos - neg) / rated if rated else 0.0
    direction = (1 if tone > 0 else -1) if abs(tone) >= 0.2 and len(rows) >= min_count else 0
    label = "mostly positive" if tone >= 0.2 else "mostly negative" if tone <= -0.2 else "mixed"
    strength = min(1.0, abs(tone)) * min(1.0, len(rows) / 8)
    return direction, strength, f"{prefix}, tone {tone:+.2f} ({label})"


def scored_news(d) -> tuple[int, float, str] | None:
    """News direction from stories that qualify, or None to keep the aggregate tone.

    When a move is on, only articles about this company whose tone matches it
    can vote. None of them means the row stays up, at strength 0.
    """
    rows = _article_rows(d)
    if rows is None:
        return None
    n = d.m("massive_news").get("articles") or len(rows)
    if _move_sign(d.m("price")) is not None:
        matched = explaining_articles(d)
        if not matched:
            return 0, 0.0, f"{n} articles this week, none match the move"
        return _tone_vote(matched, f"{len(matched)} of {n} articles match the move", 1)
    named = [row for row in rows if _on_date(d, row["date"])
             and names_company(row["title"], d.ticker, d.name)]
    if not named:
        return 0, 0.0, f"{n} articles this week, none name the company"
    return _tone_vote(named, f"{len(named)} of {n} articles name the company", 2)


def _local(m: Moment) -> datetime:
    """New York wall-clock time, naive, to compare with an analysis date."""
    return m.at.astimezone(_NY).replace(tzinfo=None) if m.timed else m.at


def _key(m: Moment) -> datetime:
    return m.at.astimezone(UTC).replace(tzinfo=None) if m.timed else m.at + timedelta(hours=12)


# -------------------------------------------------------------- verification

def _core(name: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9.&'-]+", (name or "").lower())
             if w.strip(".") not in {"inc", "corp", "corporation", "co", "ltd", "plc", "holdings", "the", "group"}]
    return words[0].strip(".") if words else ""


def verify_story(d, moments: list[Moment], verification=None) -> list[Item]:
    as_of = datetime.strptime(d.as_of, "%Y-%m-%d")
    core = _core(d.name)
    items = []

    # A primary source: the company's filing, its own release, or a market-moving statement.
    primary = [m for m in moments if m.kind == "primary" and _local(m) < as_of + timedelta(days=1)]
    # The company's own release opens with its name ("Astrana Health Announces ..."); another company's
    # release that names it ("Alignment Health ... Adds Astrana") is someone else's news.
    own = [m for m in moments if m.kind == "wire" and core and m.text.lower().startswith(core)]
    flags = verification.triggers if verification is not None else []
    statements = [t for t in flags if t.source.startswith(("Trump", "X @"))]
    # The 8-K the watch loop caught on EDGAR's live feed, when the filings index has not caught up.
    filed = [t for t in flags if t.source == "SEC 8-K"]
    if primary:
        items.append(Item("Primary source", 40, 40, "; ".join(f"{m.source} {m.text}" for m in primary[-2:])))
    elif filed:
        items.append(Item("Primary source", 40, 40, filed[-1].headline))
    elif own:
        items.append(Item("Primary source", 35, 40, f"the company's own release: {own[-1].text}"))
    elif statements:
        items.append(Item("Primary source", 25, 40, f"{statements[0].source}: {statements[0].headline[:120]}"))
    else:
        items.append(Item("Primary source", 0, 40, "no filing, company release or statement in the window"))

    # Independent coverage: distinct outlets writing about this company (not roundups).
    # Massive tags how many companies an article names (a roundup is about none of them); Yahoo's search
    # feed is per company already. Outlets are counted once across both.
    outlets = set()
    for key in ("massive_news", "news"):
        block = d.blocks.get(key)
        if block is not None and block.available:
            outlets |= {_outlet(e["source"]) for e in block.timeline
                        if e.get("kind") == "media" and (e.get("tickers") or 1) <= 4
                        and names_company(e.get("text", ""), d.ticker, d.name)}
    points = {0: 0, 1: 8, 2: 15, 3: 20}.get(len(outlets), 25)
    shown = ", ".join(sorted(outlets)[:6]) + ("…" if len(outlets) > 6 else "")
    items.append(Item("Independent coverage", points, 25,
                      f"{len(outlets)} outlet{'s' if len(outlets) != 1 else ''} in 7 days" +
                      (f" ({shown})" if outlets else "")))

    # The market's reaction: the tape and new option positions.
    price, opt = d.m("price"), d.m("options")
    moved = price.get("last_big_move_pct") is not None or abs(price.get("ret_1d_pct") or 0) >= 3 or \
        (price.get("volume_z_20d") or 0) >= 2
    whale = (opt.get("largest_unusual_premium_usd") or 0) >= 250_000 or (opt.get("unusual_premium_usd") or 0) >= 1e6
    detail = []
    if price:
        big = price.get("last_big_move_pct")
        detail.append(f"{big:+.1f}% big day {price['last_big_move_sessions_ago']} session(s) ago" if big is not None
                      else f"{price.get('ret_1d_pct', 0):+.1f}% last session")
        detail.append(f"volume {price.get('volume_vs_20d_avg')}x average")
    if opt:
        detail.append(f"${opt.get('unusual_premium_usd', 0):,} in new option positions")
    items.append(Item("Market reaction", 12 * moved + 8 * whale, 20, "; ".join(detail) or "no market data"))

    # The crowd and consumers.
    st = d.m("stocktwits")
    crowd = bool(d.trending) or d.attention >= 35
    accel = (st.get("last_24h_vs_prior_daily") or 0) >= 2
    consumers = d.consumer_score >= 30
    parts = [f"#{d.trending['rank']} trending" if d.trending else "not trending",
             f"attention {d.attention}/100"]
    if st.get("msgs_per_day") is not None:
        pace = st["msgs_per_day"]
        parts.append(f"{pace:.0f} StockTwits msgs/day" if pace >= 10 else f"{pace:.1f} StockTwits msgs/day")
    if accel:
        parts.append(f"last 24h {st['last_24h_vs_prior_daily']}x the days before")
    parts.append(f"consumer score {d.consumer_score}")
    items.append(Item("Crowd and consumers", min(15, 8 * crowd + 4 * accel + 3 * consumers), 15, ", ".join(parts)))
    return items


# ---------------------------------------------------------- evidence by catalyst type

CATALYST_TYPES = {"filing": "Filing or company event", "news": "News story", "social": "Social buzz",
                  "consumer": "Consumer trend", "scheduled": "Scheduled event (earnings)", "price": "Price move"}
_SOCIAL = ("StockTwits trending", "Reddit hot posts")
_STATEMENT = ("Trump", "X @")


def classify(d, moments: list[Moment], verification=None) -> str:
    """What kind of catalyst this is: from what flagged it in a scan, else from the data."""
    sources = [t.source for t in (verification.triggers if verification is not None else [])]
    if any(s in ("App Store climb", "Wikipedia spike") for s in sources):
        return "consumer"
    as_of = datetime.strptime(d.as_of, "%Y-%m-%d")
    recent = [m for m in moments if m.kind == "primary" and _local(m) >= as_of - timedelta(days=7)]
    if "SEC 8-K" in sources or (not sources and recent):
        return "filing"
    if "Massive news" in sources or any(s.startswith(_STATEMENT) for s in sources):
        return "news"
    if any(s in _SOCIAL for s in sources):
        return "social"
    if "Massive movers" in sources:
        return "price"
    price, earn = d.m("price"), d.m("earnings")
    if recent:
        return "filing"
    if _outlet_count(d) >= 3:
        return "news"
    if price.get("stage") in ("started", "extended"):
        return "price"
    if 0 <= (earn.get("days_to_report") or 999) <= 45:
        return "scheduled"
    return "social"


def _outlet_count(d) -> int:
    outlets = set()
    for key in ("massive_news", "news"):
        block = d.blocks.get(key)
        if block is not None and block.available:
            outlets |= {_outlet(e["source"]) for e in block.timeline
                        if e.get("kind") == "media" and (e.get("tickers") or 1) <= 4
                        and names_company(e.get("text", ""), d.ticker, d.name)}
    return len(outlets)


def evidence(d, moments: list[Moment], verification=None) -> tuple[str, list[Item]]:
    """(catalyst type, checklist): how solid the evidence is, judged by what this kind of catalyst needs.

    A filing needs the filing; a social story needs breadth and real voices; a consumer
    trend needs consumer signals that last; a scheduled event needs a confirmed date and
    a record of reactions; a price move needs volume and an explanation.
    """
    kind = classify(d, moments, verification)
    base = verify_story(d, moments, verification)
    if kind == "filing":
        return kind, base
    rung = {i.label: i for i in base}
    reaction, crowd, coverage = rung["Market reaction"], rung["Crowd and consumers"], rung["Independent coverage"]
    outlets, backed = _outlet_count(d), rung["Primary source"].points > 0 or _outlet_count(d) > 0
    price, st, rd, x = d.m("price"), d.m("stocktwits"), d.m("reddit"), d.m("x")
    if kind == "news":
        src = rung["Primary source"]
        if src.points < 40 and outlets >= 3:
            src = Item("Primary source", 40, 40, f"{outlets} independent outlets carry it")
        elif not src.points and outlets:
            src = Item("Primary source", 20, 40, f"{outlets} outlet{'s' if outlets > 1 else ''}, no company release")
        return kind, [Item("Company release, filing or 3+ outlets", src.points, 40, src.detail),
                      Item("Independent coverage", coverage.points, 25, coverage.detail), reaction, crowd]
    if kind == "social":
        loud = [name for name, on in (("StockTwits", bool(d.trending) or (st.get("msgs_per_day") or 0) >= 50
                                       or (st.get("last_24h_vs_prior_daily") or 0) >= 2),
                                      ("Reddit", (rd.get("posts") or 0) >= 3),
                                      ("X", (x.get("posts_per_day") or 0) >= 20)) if on]
        top5 = st.get("top5_author_share")
        voices = 20 if top5 is not None and top5 <= 0.4 else 10 if top5 is not None and top5 <= 0.6 else 0
        accel = st.get("last_24h_vs_prior_daily") or 0
        return kind, [
            Item("Talked about on several platforms", {0: 0, 1: 20, 2: 32}.get(len(loud), 40), 40,
                 ", ".join(loud) or "no platform is busy"),
            Item("Many voices, not a few accounts", voices, 20,
                 f"the top 5 accounts wrote {round(100 * top5)}% of messages" if top5 is not None else "unknown"),
            Item("Building, not fading", 20 if accel >= 2 else 10 if d.trending else 0, 20,
                 f"last 24h {accel}x the days before" if accel else "no pick-up in the last day"),
            Item("News or a filing behind it", 20 if backed else 0, 20,
                 f"{outlets} outlet(s); {rung['Primary source'].detail}" if backed else "chatter only so far"),
        ]
    if kind == "consumer":
        wiki, app = d.m("wikipedia"), d.m("app_store")
        signals = [name for name, on in (("Wikipedia views", (wiki.get("surge_7d") or 0) >= 1.5),
                                         ("App Store", (app.get("apps_in_top100") or 0) > 0),
                                         ("consumer score", d.consumer_score >= 30)) if on]
        trend = wiki.get("trend_4w") or 0
        return kind, [
            Item("Consumer signals up", {0: 0, 1: 25}.get(len(signals), 40), 40, ", ".join(signals) or "none up"),
            Item("Lasting two weeks or more", 30 if trend >= 1.3 else 15 if trend >= 1.1 else 0, 30,
                 f"4-week views {trend}x the 8 weeks before" if trend else "no multi-week trend"),
            Item("Traders not on it yet", 15 if d.attention < 35 else 0, 15, f"attention {d.attention}/100"),
            Item("Price has not moved yet", 15 if price.get("stage") in ("quiet", "moving") else 0, 15,
                 price.get("stage_text", "no price data")),
        ]
    if kind == "scheduled":
        earn, opt = d.m("earnings"), d.m("options")
        moves = earn.get("moves_after_last_reports_pct") or []
        dated = str(earn.get("next_report", ""))[:1].isdigit()
        return kind, [
            Item("Date confirmed", 40 if dated else 0, 40, f"next report {earn.get('next_report', 'unknown')}"),
            Item("Past reactions to learn from", 30 if len(moves) >= 4 else 15 if moves else 0, 30,
                 f"{len(moves)} past reports on record"),
            Item("Options pricing the event", 30 if opt.get("implied_move_through_earnings_pct") else 0, 30,
                 f"±{opt['implied_move_through_earnings_pct']}% through the report"
                 if opt.get("implied_move_through_earnings_pct") else "no event priced"),
        ]
    vol = price.get("volume_vs_20d_avg") or 0
    held = price.get("stage") in ("moving", "extended") and \
        (price.get("ret_5d_pct") or 0) * (price.get("ret_1d_pct") or 0) >= 0
    if _article_rows(d) is not None:
        matched = explaining_articles(d)
        if matched:
            explanation = Item("An explanation found", 30, 30, f"{len(matched)} article(s) match the move")
        elif rung["Primary source"].points > 0:
            explanation = Item("An explanation found", 30, 30, rung["Primary source"].detail)
        else:
            explanation = Item("An explanation found", 0, 30, "nothing explains it yet")
    else:
        explanation = Item(
            "An explanation found", 30 if backed else 0, 30,
            f"{outlets} outlet(s); {rung['Primary source'].detail}" if backed else "nothing explains it yet")
    return kind, [
        Item("Volume confirms the move", 40 if vol >= 2 else 20 if vol >= 1.3 else 0, 40, f"volume {vol}x average"),
        Item("Held over several days", 30 if held else 15 if price.get("stage") == "started" else 0, 30,
             price.get("stage_text", "no price data")),
        explanation,
    ]


def _outlet(name: str) -> str:
    """One name per outlet across feeds: 'Zacks Investment Research' and 'Zacks' are one."""
    return re.sub(r"\s+(?:Inc\.?|LLC|Investment Research)$", "", name.strip())


def level(points: int) -> str:
    return next(name for floor, name in ((70, "VERIFIED"), (50, "CORROBORATED"), (30, "REPORTED"),
                                         (15, "CHATTER"), (0, "UNCONFIRMED")) if points >= floor)


# ---------------------------------------------------------------------- edge

def edge_items(call: dict, k: dict, d) -> list[Item]:
    lean = abs(k["p_up_pct"] - k["p_down_pct"])
    favoured = "down" if k["p_down_pct"] > k["p_up_pct"] else "up"
    items = [Item("Odds lean", round(40 * min(lean / 50, 1)), 40,
                  f"{k['p_down_pct']}% down vs {k['p_up_pct']}% up: {lean} points toward {favoured}"),
             Item("Expected move", round(20 * min(abs(k["expected_move_pct"]) / 5, 1)), 20,
                  f"{k['expected_move_pct']:+.1f}% probability-weighted (full marks at 5%)")]
    near = call.get("near_term")
    if near:
        p = k.get("near_probability_pct") or near.get("probability_pct") or 0
        items.append(Item("Next-sessions call", round(20 * max(0, min((p - 50) / 30, 1))), 20,
                          f"{near['direction']} at {p}% (full marks at 80%)"))
        items.append(_base_rate_item(near, d.m("price")))
    else:
        items.append(Item("Next-sessions call", 0, 20, "not given"))
    conviction = (call.get("conviction") or 0) * d.coverage
    items.append(Item("Conviction", round(10 * conviction / 100), 10,
                      f"judge {call.get('conviction')} × data coverage {round(100 * d.coverage)}%"))
    return items


def _base_rate_item(near: dict, price: dict) -> Item:
    """Does this stock's own record after big days agree with the next-sessions call?"""
    big = price.get("last_big_move_pct")
    if big is None:
        return Item("Base rate agrees", 0, 10, "no big day in the last five sessions to compare")
    side = "up" if big > 0 else "down"
    n, same = price.get(f"after_big_{side}_n"), price.get(f"after_big_{side}_3d_same_pct")
    if not n:
        return Item("Base rate agrees", 0, 10, f"fewer than 4 past big {side} days to compare")
    continues = near.get("direction") == side
    agrees = (continues and same >= 55) or (near.get("direction") not in (side, "flat") and same <= 45)
    return Item("Base rate agrees", 10 if agrees else 0, 10,
                f"after {n} past big {side} days it kept going {same}% of the time over 3 sessions; the call says "
                f"{'continue' if continues else 'reverse' if near.get('direction') != 'flat' else 'stall'}")


# ------------------------------------------------------------ plain words

def confidence(p: int) -> str:
    """How sure a probability is, in words."""
    return ("low, close to a coin flip" if p < 55 else "moderate" if p < 65 else "fairly high" if p < 75
            else "high")


_STORY = {"VERIFIED": "Yes", "CORROBORATED": "Probably", "REPORTED": "Partly", "CHATTER": "Mostly chatter",
          "UNCONFIRMED": "Not confirmed"}
def story(level_: str) -> str:
    return _STORY.get(level_, level_)


def lean(edge: int) -> str:
    return "none" if edge < 25 else "weak" if edge < 40 else "moderate" if edge < 60 else "strong"


# What each rung of the verification ladder checks, in words.
_STAGE = {"extended": "Already moved", "started": "Just started", "moving": "Moving", "quiet": "Nothing unusual yet"}


_SIZE = {"extended": "very big for it", "started": "a big move in the last day", "moving": "big for it",
         "quiet": "normal for it"}


def _no_history(price: dict) -> str:
    if price.get("similar_short_history_days"):
        return f"too new to tell ({price['similar_short_history_days']} days listed)"
    if price.get("similar_history_years"):
        return f"no week like this in {price['similar_history_years']:g} years"
    return "no price history"


def history(price: dict, h: int) -> str:
    """'up 56% of the time · median +0.8% (-3.7 to +5.2%)', from the stock's past weeks like this one."""
    if not price.get(f"similar_{h}d_n"):
        return _no_history(price)
    return (f"up {price[f'similar_{h}d_up_pct']}% of the time · median {price[f'similar_{h}d_median_pct']:+.1f}% "
            f"({price[f'similar_{h}d_p25_pct']:+.1f} to {price[f'similar_{h}d_p75_pct']:+.1f}%)")


# ---- the summary table's cells: short, numeric, one idea each

def call_cell(k: dict, by: str, tier: int) -> str:
    """'↓ Fall by Nov 6 (moderate)', or '→ No clear call'."""
    up, down = k["p_up_pct"], k["p_down_pct"]
    if not tier:
        return "→ No clear call" if abs(up - down) < 10 else f"→ Leans {'up' if up > down else 'down'}, too weak to call"
    return f"{'↑ Rise' if up > down else '↓ Fall'} by {by.split(' (')[0]} ({('weak', 'moderate', 'strong')[tier - 1]})"


def chance_cell(k: dict) -> str:
    """'52% fall · 22% rise', the likelier side first."""
    up, down = k["p_up_pct"], k["p_down_pct"]
    return f"{up}% rise · {down}% fall" if up > down else f"{down}% fall · {up}% rise"


def moved_cell(price: dict) -> str:
    """'+7.8% (normal for it)': the last 5 days against the stock's own normal week."""
    if price.get("ret_5d_pct") is None:
        return "—"
    return f"{price['ret_5d_pct']:+.1f}%" + (f" ({_SIZE[price['stage']]})" if price.get("stage") else "")


def next_cell(price: dict, h: int) -> str:
    """'-1.5% (-6.6 to +1.2)': the typical move after past weeks like this one, and its middle half."""
    if not price.get(f"similar_{h}d_n"):
        return "too new" if price.get("similar_short_history_days") else "no precedent" \
            if price.get("similar_history_years") else "—"
    return (f"{price[f'similar_{h}d_median_pct']:+.1f}% ({price[f'similar_{h}d_p25_pct']:+.1f} to "
            f"{price[f'similar_{h}d_p75_pct']:+.1f})")


_REAL = {"VERIFIED": "Solid", "CORROBORATED": "Fairly solid", "REPORTED": "Partial",
         "CHATTER": "Thin", "UNCONFIRMED": "Unconfirmed"}


def plain(ticker: str, price: dict, dec, verified: int, kind: str, why: str) -> str:
    """The whole call in a few sentences anyone can read."""
    close = f" (${price['close']:,.2f})" if price.get("close") else ""
    label = (getattr(dec, "display_setup", None) or dec.setup).lower()
    usable = getattr(dec, "usable_text", None)
    chance = usable() if callable(usable) else dec.odds_line()
    parts = [f"{ticker}{close}: {label}. {chance}"
             + (f" (raw {dec.p_up}%, conviction {getattr(dec, 'conviction', 0)}/100)"
                if getattr(dec, "usable_up", None) is not None else "")
             + f". Its history alone says {dec.prior}% of the time it was higher."]
    if getattr(dec, "usable_recipe", None):
        parts.append(dec.usable_recipe.rstrip(".") + ".")
    if getattr(dec, "target", None) is not None:
        parts.append(f"About-two-week target {dec.target_band_text()}.")
    elif dec.low is not None:
        parts.append(f"Over two weeks it usually lands between {dec.low:+.1f}% and {dec.high:+.1f}%.")
    if getattr(dec, "hype_score", None) is not None:
        vel = f", {dec.velocity}× usual" if getattr(dec, "velocity", None) else ""
        parts.append(f"Hype: {dec.hype_short.lower()} ({dec.hype_verdict.lower()}, score {dec.hype_score}/100"
                     f"{vel}, {dec.breadth} platform(s) elevated).")
    for h in getattr(dec, "horizons", []) or []:
        if h.sessions == 10:
            continue  # already covered by the two-week line
        parts.append(f"Next {h.label}: {h.chance_text()}"
                     + (f", target {h.target_text()}" if h.target is not None else "")
                     + f" — {h.hype_outlook}.")
    lean = "leans up" if dec.sentiment >= 15 else "leans down" if dec.sentiment <= -15 else "is mixed"
    parts.append(f"Sentiment {lean} ({dec.agree_up} source(s) up, {dec.agree_down} down); the evidence for this "
                 f"{CATALYST_TYPES.get(kind, 'catalyst').lower()} is {_REAL[level(verified)].lower()} ({verified}/100).")
    if why:
        parts.append(f"What happened: {why.rstrip('.')}.")
    return " ".join(parts)


def signal(verified: int, edge: int, up: int, down: int) -> tuple[int, str]:
    """(tier, phrase): is there a trade worth considering, and which way. Tier 3 strongest, 0 none."""
    if abs(up - down) < 10 or edge < 25:
        return 0, "No clear trade"
    tier = 3 if edge >= 60 and verified >= 50 else 2 if edge >= 40 else 1
    phrase = f"{('Weak', 'Moderate', 'Strong')[tier - 1]} {'bullish' if up > down else 'bearish'}"
    return tier, phrase + (" (unconfirmed story)" if verified < 30 else "")


def rating(verified: int, edge: int) -> str:
    if verified >= 50 and edge >= 60:
        return "Strong setup"
    if verified >= 50 and edge >= 40:
        return "Good setup"
    if edge >= 40:
        return "Speculative"
    if verified >= 50:
        return "Real catalyst, no clear edge"
    return "Weak"


# --------------------------------------------------------------------- build

def _when(as_of: str, days: int | None) -> str:
    if not days:
        return "—"
    end = datetime.strptime(as_of, "%Y-%m-%d") + timedelta(days=days)
    return f"{end:%b %-d} ({days} days)"


def _catalyst(call: dict) -> str:
    text, date = call.get("primary_catalyst", ""), call.get("catalyst_date", "")
    return text if not date or date in text else f"{text} ({date})"


def build(result, verification=None) -> Brief | None:
    """The brief for one desk result; ``verification`` adds where the watch loop first saw it."""
    d, call, k = result.dossier, result.call, result.derived
    if d is None or not call or not k:
        return None
    moments = timeline(d, verification)
    kind, checks = evidence(d, moments, verification)
    verified = sum(i.points for i in checks)
    edges = edge_items(call, k, d)
    edge = sum(i.points for i in edges)
    notes = []
    runs = k.get("judge_runs", 1)
    if runs > 1:
        notes.append(f"Odds averaged over {runs} judge runs ({', '.join(k.get('judge_skews', []))}; lean spread "
                     f"{k.get('lean_spread_pts')} pts); text and scenarios from the run closest to the average")
        if k.get("split"):
            edge //= 2
            notes.append("✘ Judges split: the runs lean opposite ways, so the edge is halved")

    price, opt, short = d.m("price"), d.m("options"), d.m("short")
    market = []
    if price:
        market.append(f"${price.get('close')}: {price.get('ret_1d_pct', 0):+.1f}% last session, "
                      f"{price.get('ret_5d_pct', 0):+.1f}% in 5, {price.get('ret_20d_pct', 0):+.1f}% in 20; "
                      f"volume {price.get('volume_vs_20d_avg')}x average; {price.get('from_52w_high_pct')}% from "
                      f"the 52-week high")
    if opt.get("implied_move_nearest_pct"):
        line = (f"Options price ±{opt['implied_move_nearest_pct']}% by the nearest expiry "
                f"({opt.get('implied_move_nearest_days')}d)")
        if opt.get("implied_move_through_earnings_pct"):
            line += f", ±{opt['implied_move_through_earnings_pct']}% through earnings"
        market.append(line + f"; put/call volume {opt.get('put_call_volume_ratio')}")
    if short.get("short_pct_float"):
        market.append(f"Short interest {short['short_pct_float']}% of float, {short.get('days_to_cover')} days to cover")

    near = call.get("near_term")
    near_line = near_why = base = ""
    if near:
        near_line = (f"{near['direction'].upper()} over the next {near['sessions']} sessions "
                     f"({k.get('near_probability_pct') or near['probability_pct']}%): {near['move_low_pct']:+g}% to "
                     f"{near['move_high_pct']:+g}%")
        if len(set(k.get("near_directions", [])) - {"flat"}) > 1:
            near_line += f" — the judge runs disagreed ({' vs '.join(k['near_directions'])})"
        near_why = near.get("why", "")
    big = price.get("last_big_move_pct")
    if big is not None:
        side = "up" if big > 0 else "down"
        if price.get(f"after_big_{side}_n"):
            base = (f"Base rate: after its {price[f'after_big_{side}_n']} past big {side} days, the next 3 sessions "
                    f"went the same way {price[f'after_big_{side}_3d_same_pct']}% of the time "
                    f"(average {price[f'after_big_{side}_3d_avg_pct']:+.1f}%; 5 sessions "
                    f"{price[f'after_big_{side}_5d_avg_pct']:+.1f}%)")

    probs = k.get("scenario_probabilities") or [s.get("probability_pct", 0) for s in call.get("scenarios") or []]
    scenarios = []
    for s, p in sorted(zip(call.get("scenarios") or [], probs, strict=False), key=lambda x: -x[1]):
        line = f"{p}% · {s['direction']} {s['move_pct']:+g}% · {s['name']}"
        drivers = (s.get("drivers") or "").strip()
        trig = (s.get("trigger") or "").strip()
        bits = []
        if drivers:
            bits.append(f"drivers {drivers}")
        if trig:
            bits.append(f"if {trig}")
        if bits:
            line += " — " + "; ".join(bits)
        scenarios.append(line)
    flat = max(100 - k["p_up_pct"] - k["p_down_pct"], 0)
    tier, phrase = signal(verified, edge, k["p_up_pct"], k["p_down_pct"])
    by = _when(d.as_of, call.get("horizon_days"))
    dec = decide(d, call, k, verified, verification)
    return Brief(
        ticker=result.ticker, name=d.name, as_of=d.as_of,
        seen_until=datetime.now(UTC) if d.as_of == get_current_date() else None, headline=call.get("headline") or _catalyst(call),
        direction=k["skew"], rating=rating(verified, edge), score=round(0.4 * verified + 0.6 * edge),
        verified=verified, level=level(verified), edge=edge, happening=call.get("whats_happening", ""),
        radar=call.get("under_the_radar", "") if "nothing material" not in call.get("under_the_radar", "").lower()
        else "", timeline=moments, verification=checks, edge_items=edges, edge_notes=notes, market=market,
        news_gap=news_gap_line(d),
        near=near_line,
        near_why=near_why, base_rate=base,
        odds=f"{k['p_down_pct']}% down, {k['p_up_pct']}% up, {flat}% flat; expected {k['expected_move_pct']:+.1f}% "
             f"(size ±{k['expected_size_pct']}%), catalyst: {_catalyst(call)}",
        by=_when(d.as_of, call.get("horizon_days")), scenarios=scenarios, watch=call.get("watch") or [],
        wrong_if=call.get("invalidation", ""), blip=call.get("blip", ""),
        tier=tier, signal=phrase, next_week=history(price, 5), catalyst_type=kind, decision=dec,
        cells={"price": f"${price['close']:,.2f}" if price.get("close") else "—",
               "call": call_cell(k, by, tier), "chance": chance_cell(k), "moved": moved_cell(price),
               "month": f"{price['ret_20d_pct']:+.1f}%" if price.get("ret_20d_pct") is not None else "—",
               "next5": next_cell(price, 5), "next21": next_cell(price, 21)},
        plain=plain(result.ticker, price, dec, verified, kind, call.get("headline") or ""),
    )
