"""Running Trade Researcher: the graph, one ticker, and a batch in parallel.

The data is collected in code first (``signals.collect``), then the graph runs:
the five analysts side by side, the bull/bear debate in turns, and the judge.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from trade_researcher.dataflows.config import run_config, set_config
from trade_researcher.dataflows.sources import massive, social
from trade_researcher.llm_clients import create_tier_client

from . import agents
from .schemas import consensus
from .signals import Dossier, collect

logger = logging.getLogger(__name__)


class Debate(TypedDict):
    history: str
    current: str
    count: int
    bull_case: str
    bear_case: str


class CatalystState(TypedDict):
    ticker: str
    name: str
    sector: str
    trade_date: str
    social_data: str
    social_brief: str
    consumer_data: str
    consumer_brief: str
    event_data: str
    flow_data: str
    signals: str
    base_rates: str
    trend_report: str
    social_report: str
    event_report: str
    flow_report: str
    radar_report: str
    debate: Debate
    call: dict
    call_samples: list
    call_text: str


ANALYSTS = ("Trend Spotter", "Social Pulse", "Event Scanner", "Flow Reader", "Radar")


def build_graph(quick, deep, debate_rounds: int = 1, judge_samples: int = 1):
    graph = StateGraph(CatalystState)
    graph.add_node("Trend Spotter", agents.create_trend_spotter(quick))
    graph.add_node("Social Pulse", agents.create_social_pulse(quick))
    graph.add_node("Event Scanner", agents.create_event_scanner(quick))
    graph.add_node("Flow Reader", agents.create_flow_reader(quick))
    graph.add_node("Radar", agents.create_radar(quick))
    graph.add_node("Bull", agents.create_bull(quick))
    graph.add_node("Bear", agents.create_bear(quick))
    graph.add_node("Judge", agents.create_judge(deep, judge_samples))
    for name in ANALYSTS:
        graph.add_edge(START, name)
    graph.add_edge(list(ANALYSTS), "Bull")

    def next_speaker(state) -> str:
        if state["debate"]["count"] >= 2 * debate_rounds:
            return "Judge"
        return "Bear" if state["debate"]["current"].startswith("Bull") else "Bull"

    paths = {"Bull": "Bull", "Bear": "Bear", "Judge": "Judge"}
    graph.add_conditional_edges("Bull", next_speaker, paths)
    graph.add_conditional_edges("Bear", next_speaker, paths)
    graph.add_edge("Judge", END)
    return graph.compile()


def base_rates(d: Dossier) -> str:
    """The judge's starting point: what this stock did after weeks like this one and after its past reports."""
    price, earn = d.m("price"), d.m("earnings")
    lines = []
    for h, label in ((5, "5 sessions"), (10, "10 sessions (two weeks)"), (21, "21 sessions (a month)")):
        if price.get(f"similar_{h}d_n"):
            lines.append(f"- Over the next {label}, after the {price[f'similar_{h}d_n']} past weeks most like this "
                         f"one, it rose {price[f'similar_{h}d_up_pct']}% of the time (median "
                         f"{price[f'similar_{h}d_median_pct']:+.1f}%).")
    moves = earn.get("moves_after_last_reports_pct")
    if moves:
        lines.append(f"- It rose after {sum(m > 0 for m in moves)} of its last {len(moves)} reports "
                     f"(moves {', '.join(f'{m:+g}%' for m in moves)}).")
    return "\n".join(lines) or "- No base rate: too little price history."


def initial_state(d: Dossier) -> dict:
    brief = [f"Attention score {d.attention}/100."]
    if d.trending:
        brief.append(f"StockTwits trending rank {d.trending['rank']}: {d.trending['summary']}")
    for feed in d.social.values():
        if feed.available:
            brief.append(f"{feed.platform}: " + "; ".join(f"{k}={v}" for k, v in feed.metrics.items()))
        else:
            brief.append(f"{feed.platform}: unavailable ({feed.note})")
    consumer_brief = [f"Consumer score {d.consumer_score}/100."]
    for feed in d.consumer.values():
        if feed.available:
            consumer_brief.append(f"{feed.platform}: " + "; ".join(f"{k}={v}" for k, v in feed.metrics.items()))
        else:
            consumer_brief.append(f"{feed.platform}: unavailable ({feed.note})")
    return {
        "ticker": d.ticker,
        "name": d.name,
        "sector": d.sector,
        "trade_date": d.as_of,
        "social_data": d.render_social(),
        "social_brief": "### Social metrics\n" + "\n".join(brief),
        "consumer_data": "## Consumer attention\n" + (d.render_consumer() or "<no consumer sources were read>")
                         + "\n\n" + d.render_blocks("profile", "revenue"),
        "consumer_brief": "### Consumer metrics\n" + "\n".join(consumer_brief),
        "event_data": d.render_blocks("news", "massive_news", "sec", "earnings", "insiders", "prediction"),
        "flow_data": d.render_blocks("price", "peers", "options", "short", "short_flow"),
        "signals": "### Signals computed in code\n" + d.render_signals(),
        "base_rates": base_rates(d),
        "trend_report": "", "social_report": "", "event_report": "", "flow_report": "", "radar_report": "",
        "debate": {"history": "", "current": "", "count": 0, "bull_case": "", "bear_case": ""},
        "call": {},
        "call_samples": [],
        "call_text": "",
    }


@dataclass
class CatalystResult:
    ticker: str
    dossier: Dossier | None = None
    state: dict = field(default_factory=dict)
    derived: dict = field(default_factory=dict)
    error: str = ""
    seconds: float = 0.0
    # The watch loop's cross-verification, when the run came from an alert.
    verification: object = None

    @property
    def call(self) -> dict:
        return self.state.get("call") or {}

    @property
    def outlook(self):
        from .outlook import build

        return build(self, self.verification)

    @property
    def rank_score(self) -> float:
        """The outlook's strength: how one-sided the odds, how confirmed the story, how sure the judge."""
        card = self.outlook
        return card.strength if card is not None else -1.0


def build_llms(config: dict, callbacks=None):
    extra = {"callbacks": callbacks} if callbacks else {}
    return (create_tier_client(config, "quick", **extra).get_llm(),
            create_tier_client(config, "deep", **extra).get_llm())


def finalize_from_dossier(
    ticker: str,
    dossier: Dossier,
    graph,
    config: dict,
    on_stage: Callable[[str, str], None] | None = None,
    *,
    started: float | None = None,
) -> CatalystResult:
    """Run the LangGraph + consensus for an already-collected dossier."""
    t0 = time.monotonic() if started is None else started
    result = CatalystResult(ticker, dossier=dossier)
    stage = on_stage or (lambda *_: None)
    stage(ticker, "analysts")
    state = initial_state(dossier)
    for update in graph.stream(state, stream_mode="updates", config={"recursion_limit": 60}):
        for node, change in update.items():
            state.update(change or {})
            stage(ticker, f"{node} done")
    result.state = state
    implied = dossier.m("options").get("implied_move_nearest_pct")
    samples = state.get("call_samples") or ([result.call] if result.call else [])
    if samples:
        call, result.derived = consensus(samples, dossier.coverage, implied)
        state["call"], state["call_text"] = call, agents.render_call(call)
    result.seconds = round(time.monotonic() - t0, 1)
    return result


def analyze(ticker: str, as_of: str, graph, config: dict,
            on_stage: Callable[[str, str], None] | None = None) -> CatalystResult:
    """Collect, then run the graph for one ticker; a failure is recorded, never raised."""
    # HUMAN TEMPORAL: preferred durable path is DeskRunWorkflow
    # (activities collect_dossier → run_langgraph → write_reports) with RetryPolicy.
    # The catch-and-drop below remains for in-process run_batch until callers migrate.
    # try:
    #     with run_config(config):
    #         stage(ticker, "collecting data")
    #         result.dossier = collect(ticker, as_of, config.get("benchmark_ticker") or "SPY")
    #         stage(ticker, "analysts")
    #         state = initial_state(result.dossier)
    #         for update in graph.stream(state, stream_mode="updates", config={"recursion_limit": 60}):
    #             for node, change in update.items():
    #                 state.update(change or {})
    #                 stage(ticker, f"{node} done")
    #     result.state = state
    #     implied = result.dossier.m("options").get("implied_move_nearest_pct")
    #     samples = state.get("call_samples") or ([result.call] if result.call else [])
    #     if samples:
    #         call, result.derived = consensus(samples, result.dossier.coverage, implied)
    #         state["call"], state["call_text"] = call, agents.render_call(call)
    # except Exception as exc:  # noqa: BLE001 - one ticker's failure must not end the batch
    #     logger.exception("Trade Researcher run failed for %s", ticker)
    #     result.error = f"{type(exc).__name__}: {exc}"
    # result.seconds = round(time.monotonic() - started, 1)
    # return result

    started = time.monotonic()
    result = CatalystResult(ticker)
    stage = on_stage or (lambda *_: None)
    try:
        with run_config(config):
            stage(ticker, "collecting data")
            result.dossier = collect(ticker, as_of, config.get("benchmark_ticker") or "SPY")
            return finalize_from_dossier(
                ticker, result.dossier, graph, config, on_stage, started=started)
    except Exception as exc:  # noqa: BLE001 - one ticker's failure must not end the batch
        logger.exception("Trade Researcher run failed for %s", ticker)
        result.error = f"{type(exc).__name__}: {exc}"
        result.seconds = round(time.monotonic() - started, 1)
        return result


def run_batch(tickers: list[str], as_of: str, config: dict, parallel: int = 3, debate_rounds: int = 1,
              on_stage: Callable[[str, str], None] | None = None) -> list[CatalystResult]:
    """Every ticker through the desk, ``parallel`` at a time; ranked by ``rank_score``."""
    set_config(config)
    quick, deep = build_llms(config)
    graph = build_graph(quick, deep, debate_rounds, int(config.get("judge_samples") or 1))
    social.stocktwits_trending()  # once, shared
    social.reddit_hot_posts()
    massive.prefetch(tickers, as_of)
    results = []
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        futures = [pool.submit(analyze, t, as_of, graph, config, on_stage) for t in tickers]
        for future in as_completed(futures):
            results.append(future.result())
    return sorted(results, key=lambda r: r.rank_score, reverse=True)
