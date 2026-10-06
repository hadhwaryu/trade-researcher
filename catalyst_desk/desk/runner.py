"""Running the Catalyst Desk: the graph, one ticker, and a batch in parallel.

The data is collected in code first (``signals.collect``), then the graph runs:
the four analysts side by side, the bull/bear debate in turns, and the judge.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from catalyst_desk.dataflows.config import run_config, set_config
from catalyst_desk.dataflows.sources import massive, social
from catalyst_desk.llm_clients import create_tier_client

from . import agents
from .schemas import derive
from .signals import Dossier, collect

logger = logging.getLogger(__name__)


class Debate(TypedDict):
    history: str
    current: str
    count: int


class CatalystState(TypedDict):
    ticker: str
    name: str
    sector: str
    trade_date: str
    social_data: str
    social_brief: str
    event_data: str
    flow_data: str
    signals: str
    social_report: str
    event_report: str
    flow_report: str
    radar_report: str
    debate: Debate
    call: dict
    call_text: str


ANALYSTS = ("Social Pulse", "Event Scanner", "Flow Reader", "Radar")


def build_graph(quick, deep, debate_rounds: int = 1):
    graph = StateGraph(CatalystState)
    graph.add_node("Social Pulse", agents.create_social_pulse(quick))
    graph.add_node("Event Scanner", agents.create_event_scanner(quick))
    graph.add_node("Flow Reader", agents.create_flow_reader(quick))
    graph.add_node("Radar", agents.create_radar(quick))
    graph.add_node("Bull", agents.create_bull(quick))
    graph.add_node("Bear", agents.create_bear(quick))
    graph.add_node("Catalyst Judge", agents.create_judge(deep))
    for name in ANALYSTS:
        graph.add_edge(START, name)
    graph.add_edge(list(ANALYSTS), "Bull")

    def next_speaker(state) -> str:
        if state["debate"]["count"] >= 2 * debate_rounds:
            return "Catalyst Judge"
        return "Bear" if state["debate"]["current"].startswith("Bull") else "Bull"

    paths = {"Bull": "Bull", "Bear": "Bear", "Catalyst Judge": "Catalyst Judge"}
    graph.add_conditional_edges("Bull", next_speaker, paths)
    graph.add_conditional_edges("Bear", next_speaker, paths)
    graph.add_edge("Catalyst Judge", END)
    return graph.compile()


def initial_state(d: Dossier) -> dict:
    brief = [f"Attention score {d.attention}/100."]
    if d.trending:
        brief.append(f"StockTwits trending rank {d.trending['rank']}: {d.trending['summary']}")
    for feed in d.social.values():
        if feed.available:
            brief.append(f"{feed.platform}: " + "; ".join(f"{k}={v}" for k, v in feed.metrics.items()))
        else:
            brief.append(f"{feed.platform}: unavailable ({feed.note})")
    return {
        "ticker": d.ticker,
        "name": d.name,
        "sector": d.sector,
        "trade_date": d.as_of,
        "social_data": d.render_social(),
        "social_brief": "### Social metrics\n" + "\n".join(brief),
        "event_data": d.render_blocks("news", "massive_news", "sec", "earnings", "insiders", "prediction"),
        "flow_data": d.render_blocks("price", "peers", "options", "short", "short_flow"),
        "signals": "### Signals computed in code\n" + d.render_signals(),
        "social_report": "", "event_report": "", "flow_report": "", "radar_report": "",
        "debate": {"history": "", "current": "", "count": 0},
        "call": {},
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

    @property
    def call(self) -> dict:
        return self.state.get("call") or {}

    @property
    def rank_score(self) -> float:
        """Confidence-weighted expected move, by size: how much the desk expects, and how surely."""
        if not self.derived:
            return -1.0
        return self.derived["confidence"] / 100 * abs(self.derived["expected_move_pct"])


def build_llms(config: dict, callbacks=None):
    extra = {"callbacks": callbacks} if callbacks else {}
    return (create_tier_client(config, "quick", **extra).get_llm(),
            create_tier_client(config, "deep", **extra).get_llm())


def analyze(ticker: str, as_of: str, graph, config: dict,
            on_stage: Callable[[str, str], None] | None = None) -> CatalystResult:
    """Collect, then run the graph for one ticker; a failure is recorded, never raised."""
    started = time.monotonic()
    result = CatalystResult(ticker)
    stage = on_stage or (lambda *_: None)
    try:
        with run_config(config):
            stage(ticker, "collecting data")
            result.dossier = collect(ticker, as_of, config.get("benchmark_ticker") or "SPY")
            stage(ticker, "analysts")
            state = initial_state(result.dossier)
            for update in graph.stream(state, stream_mode="updates", config={"recursion_limit": 60}):
                for node, change in update.items():
                    state.update(change or {})
                    stage(ticker, f"{node} done")
        result.state = state
        implied = result.dossier.m("options").get("implied_move_nearest_pct")
        if result.call:
            result.derived = derive(result.call, result.dossier.coverage, implied)
    except Exception as exc:  # noqa: BLE001 - one ticker's failure must not end the batch
        logger.exception("Catalyst run failed for %s", ticker)
        result.error = f"{type(exc).__name__}: {exc}"
    result.seconds = round(time.monotonic() - started, 1)
    return result


def run_batch(tickers: list[str], as_of: str, config: dict, parallel: int = 3, debate_rounds: int = 1,
              on_stage: Callable[[str, str], None] | None = None) -> list[CatalystResult]:
    """Every ticker through the desk, ``parallel`` at a time; ranked by ``rank_score``."""
    set_config(config)
    quick, deep = build_llms(config)
    graph = build_graph(quick, deep, debate_rounds)
    social.stocktwits_trending()  # once, shared
    social.reddit_hot_posts()
    massive.prefetch(tickers, as_of)
    results = []
    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        futures = [pool.submit(analyze, t, as_of, graph, config, on_stage) for t in tickers]
        for future in as_completed(futures):
            results.append(future.result())
    return sorted(results, key=lambda r: r.rank_score, reverse=True)
