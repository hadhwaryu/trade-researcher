"""Hype measurement in code: platforms table, velocity, breadth, crowd quality, phase and verdict.

For each ticker the desk already collected, this reads ApeWisdom/Reddit, StockTwits,
YouTube, Wikipedia search interest and news, then answers:

* Where is it being talked about (platform · now · normal · change · voices)?
* Is the talk unusual for this stock (velocity as a multiple of its own baseline)?
* How many platforms are elevated (breadth)?
* Is the crowd real or a handful of accounts (crowd quality)?
* What phase is the hype in (Emerging / Building / Peaking / Fading)?
* Is the hype Real, Thin, Pump risk, or is there No hype?

The hype score (0–100) ranks discovery; a mega-cap only surfaces when its talk
is truly unusual for it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# A platform counts as elevated when activity is at least this multiple of normal.
ELEVATED_X = 2.0
# Mentions below this are noise even at a high multiple.
MIN_MENTIONS = 5
# StockTwits messages/day below this do not count as a platform.
MIN_ST_PACE = 5.0


@dataclass
class Platform:
    name: str
    now: float
    normal: float
    unit: str  # "mentions", "msgs/day", "videos", "views", "articles"
    voices: int | None = None
    voices_unit: str = ""  # "authors", "upvotes", or "" when n/a
    sample: str = ""  # top post, video title, or headline
    available: bool = True

    @property
    def multiple(self) -> float | None:
        if not self.available or self.normal <= 0:
            return None if self.now <= 0 else float(self.now)
        return round(self.now / self.normal, 2)

    @property
    def elevated(self) -> bool:
        m = self.multiple
        return bool(m and m >= ELEVATED_X and self.now >= (MIN_MENTIONS if self.unit == "mentions" else 1))

    def row(self) -> dict:
        return {
            "platform": self.name, "now": self.now, "normal": self.normal, "unit": self.unit,
            "multiple": self.multiple, "voices": self.voices, "voices_unit": self.voices_unit,
            "sample": self.sample, "elevated": self.elevated, "available": self.available,
        }


@dataclass
class Hype:
    score: int = 0
    phase: str = "Quiet"  # Emerging, Building, Peaking, Fading, Quiet
    verdict: str = "No hype"  # Real hype, still building | Real hype, near its peak | Thin hype | Pump risk | No hype
    velocity: float | None = None  # best multiple across platforms
    breadth: int = 0  # elevated platforms
    platforms: list[Platform] = field(default_factory=list)
    unique_authors: int | None = None
    top5_share: float | None = None
    communities: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    @property
    def setup(self) -> str:
        """The decision label the report and track record use."""
        return self.verdict

    def platforms_table(self) -> list[dict]:
        return [p.row() for p in self.platforms]


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def platforms_from(d) -> list[Platform]:
    """Build the platforms table from a dossier (or anything with ``.m``)."""
    out: list[Platform] = []
    ape = d.m("apewisdom")
    if ape.get("available") is False and not ape.get("mentions"):
        out.append(Platform("ApeWisdom", 0, 0, "mentions", available=False))
    elif ape.get("on_board") or ape.get("mentions"):
        voices = ape.get("upvotes")
        voices = int(voices) if voices is not None else None
        out.append(Platform(
            "ApeWisdom", float(ape.get("mentions") or 0), float(ape.get("baseline") or 1), "mentions",
            voices=voices, voices_unit="upvotes" if voices is not None else "",
            sample=", ".join(ape.get("communities") or []) or "all-stocks"))
    else:
        out.append(Platform("ApeWisdom", 0, 1, "mentions", available=bool(ape)))

    st = d.m("stocktwits")
    pace = float(st.get("msgs_per_day") or 0)
    # "Normal" for StockTwits: prior daily pace implied by last_24h_vs_prior_daily.
    ratio = st.get("last_24h_vs_prior_daily")
    normal_st = max(pace / ratio, 1.0) if pace and ratio and ratio > 0 else max(pace, 1.0)
    authors = st.get("unique_authors")
    out.append(Platform(
        "StockTwits", pace, normal_st, "msgs/day",
        voices=authors, voices_unit="authors" if authors is not None else "",
        sample=(f"#{d.trending['rank']} trending" if getattr(d, "trending", None) else ""),
        available=bool(st.get("messages") or pace)))

    yt = d.m("youtube")
    if yt.get("available"):
        recent = float(yt.get("videos_last_2d") or 0)
        prior = float(yt.get("videos_prior_5d") or 0)
        normal_yt = max(prior / 2.5, 1.0)  # prior 5 days → 2-day equivalent
        titles = yt.get("top_titles") or []
        out.append(Platform("YouTube", recent, normal_yt, "videos",
                            sample=titles[0] if titles else "", available=True))
    elif yt.get("note"):
        out.append(Platform("YouTube", 0, 0, "videos", available=False, sample=yt.get("note", "")))

    wiki = d.m("wikipedia")
    surge = wiki.get("surge_7d")
    avg = float(wiki.get("avg_daily_7d") or 0)
    base = float(wiki.get("baseline_daily_90d") or 0)
    if surge and avg:
        out.append(Platform("Search interest", avg, max(base, 1.0), "views",
                            sample=f"{surge}x usual Wikipedia views"))
    else:
        out.append(Platform("Search interest", avg, max(base, 1.0), "views",
                            available=bool(avg or base), sample="no Wikipedia surge"))

    news = d.m("massive_news") or d.m("news")
    n = float(news.get("articles") or news.get("count") or 0)
    # A couple of articles a week is normal; many is elevated.
    out.append(Platform("News", n, 2.0, "articles", available=bool(news),
                        sample=f"tone {news['net_tone']:+.2f}" if news.get("net_tone") is not None else ""))
    return out


def measure(d) -> Hype:
    """Score, phase and verdict from the dossier's already-fetched metrics."""
    plats = platforms_from(d)
    elevated = [p for p in plats if p.elevated]
    multiples = [p.multiple for p in plats if p.multiple is not None and p.available]
    velocity = max(multiples) if multiples else None

    st = d.m("stocktwits")
    ape = d.m("apewisdom")
    authors = st.get("unique_authors")
    top5 = st.get("top5_author_share")
    communities = list(ape.get("communities") or [])

    # Crowd quality 0–1: many voices, low concentration, spread across communities.
    quality = 0.5
    if authors is not None:
        quality = _clip(authors / 40)
    if top5 is not None:
        quality = _clip(quality * (1.2 - top5))  # top5=0.8 → weaker
    if len(communities) >= 2:
        quality = _clip(quality + 0.15)
    elif len(communities) == 1:
        quality = _clip(quality - 0.05)

    breadth = len(elevated)
    # Score: velocity (up to 45), breadth (up to 35), crowd quality (up to 20).
    v_pts = 0
    if velocity:
        v_pts = int(45 * _clip((min(velocity, 20) - 1) / 19))
    b_pts = min(35, breadth * 12)
    q_pts = int(20 * quality)
    # A thin absolute count cannot score high even at a big multiple.
    ape_n = ape.get("mentions") or 0
    st_pace = st.get("msgs_per_day") or 0
    if ape_n < MIN_MENTIONS and st_pace < MIN_ST_PACE and breadth < 2:
        v_pts = min(v_pts, 10)
    score = min(100, v_pts + b_pts + q_pts)

    price = d.m("price")
    moved = abs(price.get("ret_5d_pct") or 0)
    bull = st.get("bull_share_labelled")
    phase = _phase(velocity, breadth, moved, bull, ape.get("change_24h_x") or velocity)
    verdict, reasons = _verdict(score, breadth, quality, top5, phase, d, elevated)

    return Hype(
        score=score, phase=phase, verdict=verdict, velocity=velocity, breadth=breadth,
        platforms=plats, unique_authors=authors, top5_share=top5, communities=communities,
        reasons=reasons,
    )


def _phase(velocity, breadth, moved_5d, bull_share, change_24h) -> str:
    v = velocity or 0
    ch = change_24h or 0
    if v < ELEVATED_X and breadth < 1:
        return "Quiet"
    if ch and ch < 0.7 and v >= ELEVATED_X:
        return "Fading"
    if v >= 8 and moved_5d >= 10 and (bull_share or 0) >= 0.9:
        return "Peaking"
    if v >= 8 and moved_5d >= 15:
        return "Peaking"
    if v >= 3 and breadth >= 2 and moved_5d < 8:
        return "Building" if ch and ch >= 1.0 else "Emerging"
    if v >= 3 and moved_5d < 5:
        return "Emerging"
    if breadth >= 2 or v >= 3:
        return "Building"
    return "Quiet"


def _verdict(score, breadth, quality, top5, phase, d, elevated) -> tuple[str, list[str]]:
    reasons = []
    if elevated:
        reasons.append("Elevated on " + ", ".join(f"{p.name} ({p.multiple}×)" for p in elevated))
    st = d.m("stocktwits")
    news = d.m("massive_news") or d.m("news")
    has_backing = bool(
        (news.get("articles") or 0) >= 1
        or d.m("sec").get("material_items")
        or (getattr(d, "consumer_score", 0) or 0) >= 30
        or abs(d.m("price").get("ret_5d_pct") or 0) >= 5
    )
    concentrated = top5 is not None and top5 >= 0.7
    few_voices = (st.get("unique_authors") or 0) > 0 and (st.get("unique_authors") or 0) < 8
    float_m = d.m("profile").get("float") or d.m("short").get("float")
    small_float = float_m is not None and float_m < 20_000_000

    if score < 25 or (breadth == 0 and (score < 40)):
        return "No hype", reasons or ["No platform is elevated versus its own normal."]
    if concentrated and few_voices and not has_backing:
        reasons.append(f"A few accounts write most of the messages (top 5 share {top5:.0%})" if top5 is not None
                       else "Few unique authors")
        if small_float:
            reasons.append("Small float")
        if not has_backing:
            reasons.append("Nothing in the news, filings or price behind it")
        return "Pump risk", reasons
    if breadth <= 1 or quality < 0.25:
        reasons.append("Only one platform elevated" if breadth <= 1 else "Crowd looks thin")
        return "Thin hype", reasons
    if phase in ("Peaking", "Fading"):
        reasons.append(f"Phase: {phase.lower()}")
        if has_backing:
            reasons.append("Something real is behind the talk")
        return "Real hype, near its peak", reasons
    reasons.append(f"Phase: {phase.lower()}")
    if has_backing:
        reasons.append("Something real is behind the talk")
    return "Real hype, still building", reasons


def rank_key(hype: Hype) -> tuple:
    """Sort key for discovery: higher hype score first, then velocity."""
    return (hype.score, hype.velocity or 0, hype.breadth)
