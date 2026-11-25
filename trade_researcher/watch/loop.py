"""The watch loop: poll every detector, cross-verify what is new, alert, and run the desk on the best.

Each pass:

1. Every detector polls its source side by side (``triggers``).
2. Triggers already alerted on (by key) are dropped; the rest are grouped by
   ticker, so a ticker several sources flagged at once is checked once, with
   all of them as evidence. A ticker verified in the last ``cooldown_hours`` is
   skipped. At most ``max_checks`` tickers are verified a pass, those flagged by
   more sources, and by harder ones, first; the rest wait for the next pass.
3. Each is cross-verified (``verify``) and gets a verdict.
4. Every verdict is logged; EARLY, CONFIRMED and UNEXPLAINED_MOVE (and RUMOR
   with whale option bets) start a full desk run in the background, at most
   ``max_runs_per_hour``.

``Watch.scan`` is a single sweep without the memory of earlier passes: every
ticker in play now is verified, and ``triage`` picks the few worth a deep run.

The pass repeats every 5 minutes in US market hours (9:30 to 16:00 New York,
weekdays) and every 30 outside them. State (what was seen, cooldowns, the X
mark) is kept on disk, so a restart does not alert on the same things again.
"""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict, deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from trade_researcher.dataflows.config import get_config, set_config
from trade_researcher.dataflows.date_window import get_current_date
from trade_researcher.dataflows.files import replace_file
from trade_researcher.llm_clients import create_tier_client

from . import consumer, triggers as tr
from .verify import MIN_RUN_PRICE, Verification, verify

logger = logging.getLogger(__name__)

_NY = ZoneInfo("America/New_York")
# Harder sources first when a pass has more tickers than it can check.
_PRIORITY = {"SEC 8-K": 5, "Trump (Truth Social)": 5, "Massive news": 4, "Hype spike": 4, "Massive movers": 3,
             consumer.APP_SOURCE: 3, consumer.WIKI_SOURCE: 3, "StockTwits trending": 2, "Reddit hot posts": 1}


def market_open(now: datetime | None = None) -> bool:
    ny = (now or datetime.now(UTC)).astimezone(_NY)
    return ny.weekday() < 5 and (9, 30) <= (ny.hour, ny.minute) < (16, 0)


def interval_minutes(now: datetime | None = None) -> int:
    return 5 if market_open(now) else 30


@dataclass
class WatchState:
    path: Path
    seen: dict[str, float] = field(default_factory=dict)
    checked: dict[str, float] = field(default_factory=dict)
    marks: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> WatchState:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(path, data.get("seen", {}), data.get("checked", {}), data.get("marks", {}))
        except (OSError, ValueError):
            return cls(path)

    def save(self) -> None:
        cutoff = time.time() - 3 * 86400
        self.seen = {k: t for k, t in self.seen.items() if t >= cutoff}
        self.checked = {k: t for k, t in self.checked.items() if t >= cutoff}
        payload = json.dumps({"seen": self.seen, "checked": self.checked, "marks": self.marks})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        replace_file(self.path, lambda temp: Path(temp).write_text(payload, encoding="utf-8"))


def detect(state: WatchState, llm) -> list[tr.Trigger]:
    """Every detector, side by side; only triggers not alerted on before."""
    since = datetime.fromisoformat(state.marks.get("trump_since") or
                                   (datetime.now(UTC) - timedelta(hours=3)).isoformat())
    started = datetime.now(UTC)
    jobs = {
        "hype": tr.hype_spikes,
        "stocktwits": tr.stocktwits,
        "reddit": tr.reddit,
        "movers": tr.movers,
        "news": tr.news,
        "sec": tr.sec_8k,
        "trump": lambda: tr.trump(llm, since),
        "x": lambda: tr.x_followed(llm, state.marks),
        "appstore": lambda: consumer.app_store(get_current_date()),
        "wikipedia": lambda: consumer.wikipedia(get_current_date()),
    }
    found: list[tr.Trigger] = []
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {name: pool.submit(job) for name, job in jobs.items()}
        for name, future in futures.items():
            try:
                found += future.result()
            except Exception:  # noqa: BLE001 - one dead source never stops the loop
                logger.exception("detector %s failed", name)
    state.marks["trump_since"] = started.isoformat()
    return [t for t in found if t.key not in state.seen]


def pick(new: list[tr.Trigger], state: WatchState, cooldown_hours: float, max_checks: int,
         per_source: int = 6) -> list[tuple[str, list[tr.Trigger]]]:
    """Tickers to verify this pass, best first; the triggers of the rest stay unseen for the next pass.

    A ticker flagged by several sources always goes first; tickers only one source
    flagged take at most ``per_source`` places per source, so a busy feed (dozens
    of 8-Ks after the close) cannot crowd out the others.
    """
    by_ticker: dict[str, list[tr.Trigger]] = defaultdict(list)
    for t in new:
        by_ticker[t.ticker].append(t)
    now = time.time()
    for ticker, items in list(by_ticker.items()):
        if now - state.checked.get(ticker, 0) < cooldown_hours * 3600:
            for t in items:  # cooled down: noted, not alerted again
                state.seen[t.key] = now
            del by_ticker[ticker]

    def rank(item):
        sources = {t.source.split(" @")[0] for t in item[1]}
        weight = max((t.weight for t in item[1]), default=0)
        return (weight, len(sources), max(_PRIORITY.get(t.source, 4) for t in item[1]))

    chosen, taken = [], defaultdict(int)
    for ticker, items in sorted(by_ticker.items(), key=rank, reverse=True):
        sources = {t.source for t in items}
        if len(sources) == 1:
            source = next(iter(sources))
            if taken[source] >= per_source:
                continue
            taken[source] += 1
        chosen.append((ticker, items))
        if len(chosen) >= max_checks:
            break
    return chosen


# Why a verified ticker gets no deep run, by verdict.
_PASSED_OVER = {"PRICED_IN": "skipped: already moved 10%+ today, the move has happened",
                "NOISE": "skipped: one mention and nothing else backs it",
                "RUMOR": "skipped: only chatter, no news, filing or big option bets",
                "NO_PRICE": "skipped: no market price to check"}
# What each verdict means, in words.
PLAIN = {"EARLY": "News or filing, price not moved yet", "CONFIRMED": "News or filing, and the price is moving",
         "UNEXPLAINED_MOVE": "Price moving, no news behind it", "CONSUMER": "Consumers noticing, no news yet",
         "HYPE": "Talk unusual for this stock", "RUMOR": "Chatter only", "PRICED_IN": "Already moved 10%+",
         "NOISE": "Nothing confirms it", "NO_PRICE": "No price data"}


def triage(results: list[Verification], deep: int) -> list[tuple[Verification, str]]:
    """Every verified ticker, best first, with what happens to it: "deep", or why not.

    The ``deep`` best of those worth a desk run (a hard source or a real move,
    see ``Verification.worth_a_desk_run``) go deep; ties go to the ticker more
    sources flagged.
    """
    out, taken = [], 0
    for v in sorted(results, key=lambda r: (-r.score, -len(r.sources))):
        if not v.worth_a_desk_run:
            why = _PASSED_OVER.get(v.verdict) or f"skipped: under ${MIN_RUN_PRICE:g} a share"
        elif taken >= deep:
            why = f"skipped: qualified, but only the best {deep} get a full analysis (--top)"
        else:
            why, taken = "deep", taken + 1
        out.append((v, why))
    return out


@dataclass
class Watch:
    config: dict
    on_alert: Callable[[Verification, bool], None]  # the verification, and whether a desk run was queued
    on_report: Callable[[str, object, Path | None], None]
    max_runs_per_hour: int = 10
    cooldown_hours: float = 3.0
    max_checks: int = 20
    debate_rounds: int = 1
    _runs: deque = field(default_factory=deque)
    _pool: ThreadPoolExecutor = field(default_factory=lambda: ThreadPoolExecutor(max_workers=2))
    _pending: list[Future] = field(default_factory=list)

    def __post_init__(self):
        set_config(self.config)
        self.state = WatchState.load(Path(get_config()["data_cache_dir"]) / "watch" / "state.json")
        self.llm = create_tier_client(self.config, "quick").get_llm()

    def log_folder(self) -> Path:
        folder = Path(self.config["results_dir"]) / "watch" / get_current_date()
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def run_once(self) -> list[Verification]:
        new = detect(self.state, self.llm)
        chosen = pick(new, self.state, self.cooldown_hours, self.max_checks)
        today = get_current_date()
        results: list[Verification] = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for v in pool.map(lambda item: verify(item[0], item[1], today), chosen):
                results.append(v)
        now = time.time()
        for v in sorted(results, key=lambda r: -r.score):
            for t in v.triggers:
                self.state.seen[t.key] = now
            self.state.checked[v.ticker] = now
            self._log(v)
            queued = v.worth_a_desk_run and self._may_run()
            if queued:
                self._pending.append(self._pool.submit(self._desk_run, v))
            self.on_alert(v, queued)
        self.state.save()
        return results

    def scan(self, deep: int, max_checks: int = 40) -> tuple[list[tuple[Verification, str]], int]:
        """One sweep of what is in play now, whatever earlier passes saw: detect, verify, triage.

        Returns the triage and how many finds were dropped for trading under
        ``MIN_RUN_PRICE``. Logged like a watch pass, and marked seen so a watch
        started after it does not alert on the same things again.
        """
        fresh = WatchState(self.state.path)
        chosen = pick(detect(fresh, self.llm), fresh, 0, max_checks, per_source=8)
        today = get_current_date()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda item: verify(item[0], item[1], today), chosen))
        now = time.time()
        for v in results:
            self.state.seen.update({t.key: now for t in v.triggers})
            self.state.checked[v.ticker] = now
            self._log(v)
        self.state.save()
        cheap = [v for v in results if (v.checks["price"].metrics.get("price") or MIN_RUN_PRICE) < MIN_RUN_PRICE]
        return triage([v for v in results if v not in cheap], deep), len(cheap)

    def _may_run(self) -> bool:
        hour_ago = time.time() - 3600
        while self._runs and self._runs[0] < hour_ago:
            self._runs.popleft()
        if len(self._runs) >= self.max_runs_per_hour:
            return False
        self._runs.append(time.time())
        return True

    def _desk_run(self, v: Verification) -> None:
        # HUMAN TEMPORAL: durable path starts DeskRunWorkflow (survives process restart).
        # try:
        #     from trade_researcher.desk.report import write_reports
        #     from trade_researcher.desk.runner import run_batch
        #     from trade_researcher.desk.watchlist import load as load_watchlist
        #     today = get_current_date()
        #     results = run_batch([v.ticker], today, self.config, parallel=1, debate_rounds=self.debate_rounds)
        #     for r in results:
        #         r.verification = v
        #     why = f"{v.verdict}: {v.reason}. Flagged by {', '.join(v.sources)}"
        #     watch = set(load_watchlist(self.config.get("watchlist_file")))
        #     folder = write_reports(
        #         results, today, self.config["results_dir"], {v.ticker: why}, watchlist=watch,
        #         config=self.config, debate_rounds=self.debate_rounds)
        #     self.on_report(v.ticker, results[0] if results else None, folder)
        # except Exception:  # noqa: BLE001 - a failed desk run is logged; the loop goes on
        #     logger.exception("desk run failed for %s", v.ticker)
        #     self.on_report(v.ticker, None, None)

        from trade_researcher.temporal.watch_handoff import start_from_verification

        try:
            today = get_current_date()
            workflow_id = start_from_verification(
                v.ticker, today, self.config["results_dir"], wait=False)
            logger.info("started DeskRunWorkflow %s for %s", workflow_id, v.ticker)
        except Exception:  # noqa: BLE001 - a failed start is logged; the loop goes on
            logger.exception("desk run failed for %s", v.ticker)
            self.on_report(v.ticker, None, None)

    def _log(self, v: Verification) -> None:
        folder = self.log_folder()
        stamp = datetime.now(_NY).strftime("%Y-%m-%d %H:%M %Z")
        with open(folder / "alerts.md", "a", encoding="utf-8") as f:
            f.write(f"## {stamp}\n\n{v.render()}\n\n")
        record = {"at": datetime.now(UTC).isoformat(), "ticker": v.ticker, "verdict": v.verdict, "score": v.score,
                  "reason": v.reason, "sources": v.sources,
                  "triggers": [{"source": t.source, "headline": t.headline, "url": t.url, "direction": t.direction,
                                "at": t.at.isoformat()} for t in v.triggers],
                  "checks": {k: {"hit": c.hit, "detail": c.detail} for k, c in v.checks.items()}}
        with open(folder / "alerts.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")

    def wait_for_runs(self) -> None:
        for future in self._pending:
            future.result()
        self._pending.clear()

    def forever(self, every: int | None = None, on_pass: Callable[[int, int], None] | None = None) -> None:
        while True:
            started = time.monotonic()
            try:
                found = self.run_once()
            except Exception:  # noqa: BLE001 - a bad pass is logged; the next one runs
                logger.exception("watch pass failed")
                found = []
            minutes = every or interval_minutes()
            if on_pass:
                on_pass(len(found), minutes)
            time.sleep(max(5.0, minutes * 60 - (time.monotonic() - started)))
