"""Trade Researcher's agents.

Five analysts read the dossier side by side, each from one angle:

* Trend Spotter: whether consumers are turning to (or away from) the company's
  brands before Wall Street notices, and whether it is big enough to show in
  the next report: Chris Camillo's social arbitrage.
* Social Pulse: what the finance crowd says, how fast, how one-sided, and who is saying it.
* Event Scanner: the dated, verifiable events, past and scheduled.
* Flow Reader: how price, volume and options already react and are positioned.
* Radar: what is *not* being discussed, the mismatches between the other three
  angles, and the second-order effects nobody has priced.

Then a bull and a bear argue what happens next, taking turns and answering each
other, with equal briefs; the judge reads their final cases side by side (neither
has the last word) and starts from the stock's own base rates. The judge writes the call: scenarios with probabilities and
moves, the horizon the catalyst implies, and a short blip. The code, not the
judge, does the arithmetic on that call (see ``schemas.derive``).
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from trade_researcher.dataflows.config import get_config
from trade_researcher.desk.structured import NO_EXTERNAL_TOOLS, bind_structured, invoke_structured

from .schemas import CatalystCall

_RULES = (
    "Rules: use only the data in this prompt and say plainly when a source is unavailable or thin. "
    "Quote figures exactly as given; never compute new statistics the data does not contain. "
    "Separate verified events (filings, reports, prices) from claims made in posts. "
    + NO_EXTERNAL_TOOLS
)
_FORMAT = (
    "Write about 250 words: a 'Key numbers' Markdown table first (only figures from the data), then "
    "four to six findings, one or two lines each, each with its evidence. No preamble."
)


def get_language_instruction() -> str:
    """The instruction to write in the configured language; empty for English."""
    language = str(get_config().get("output_language", "English")).strip()
    return "" if language.lower() == "english" else f" Write your entire response in {language}."


def _header(state) -> str:
    return (f"Instrument: {state['ticker']} ({state['name']}; {state['sector'] or 'sector unknown'}). "
            f"Analysis date: {state['trade_date']}; treat it as now.")


def _analyst(llm, role: str, brief: str, data_keys: tuple[str, ...], report_key: str):
    def node(state) -> dict:
        data = "\n\n".join(state[k] for k in data_keys)
        prompt = (f"You are the {role} on a catalyst research desk. {brief}\n\n{_header(state)}\n\n"
                  f"## Data\n{data}\n\n{_RULES}\n{_FORMAT}{get_language_instruction()}")
        return {report_key: llm.invoke(prompt).content}
    return node


def create_social_pulse(llm):
    return _analyst(
        llm, "Social Pulse analyst",
        "Read the crowd. Report: how much chatter and whether it is speeding up; the bullish/bearish balance "
        "and whether it is shifting; the recurring themes and specific claims (prices, deals, rumours) and "
        "whether anything outside social media backs them; who is talking (many voices or a few accounts); "
        "co-mentioned tickers that hint at a sector story. Say what the crowd expects to happen next.",
        ("social_data", "signals"), "social_report")


def create_trend_spotter(llm):
    return _analyst(
        llm, "Trend Spotter",
        "Work like a social-arbitrage trader: find a shift in what consumers buy, use or talk about before "
        "Wall Street prices it. From the consumer data, report: (1) is interest in the company's brands, "
        "products or app rising or fading, and is it a sustained trend (weeks of rising views, the busiest "
        "day a small share of the week) or a one-day news spike; check spikes against the news headlines and "
        "say which it is; (2) which brand or product drives it, and whether it is good news (demand) or bad "
        "(a recall, a scandal); (3) materiality: is that brand the company, or one of many, so that the "
        "trend could or could not move total revenue, using the company profile and quarterly revenue; (4) the awareness gap: compare consumer interest with "
        "the finance crowd's attention, the news and the price; (5) timing: the next report that would show "
        "it, and whether the trend falls inside the quarter it covers. If the consumer data is thin, missing "
        "or the company sells to businesses rather than consumers, say there is no consumer read.",
        ("consumer_data", "event_data", "signals"), "trend_report")


def create_event_scanner(llm):
    return _analyst(
        llm, "Event Scanner",
        "List the dated, verifiable catalysts: filings and what their items mean, earnings timing and track "
        "record, insider buying or selling, news events, and prediction-market odds that concern this "
        "company. Mark each as past (and how the stock reacted, if the data shows it) or upcoming "
        "(scheduled date, or unscheduled but signalled). Rank them by how much they could move the price.",
        ("event_data", "signals"), "event_report")


def create_flow_reader(llm):
    return _analyst(
        llm, "Flow Reader",
        "Read how the market is already reacting and positioned: trend and returns against the benchmark, "
        "volume shocks and the days that moved, options put/call balance, the move the options price for "
        "each expiry (and through earnings), unusual new contracts, short interest and its trend, daily "
        "short-sale volume, and how the stock moved against its peers. Say whether price "
        "has already moved on the known events, and what size of move the market expects.",
        ("flow_data", "signals"), "flow_report")


def create_radar(llm):
    return _analyst(
        llm, "Radar analyst",
        "Find what is NOT being talked about. Compare the crowd's themes with the filings, the calendar, "
        "the consumer data and the options: a consumer trend the traders have not noticed; an event in the filings or calendar the crowd ignores; chatter with nothing behind it; "
        "options or insiders positioned against the crowd; a co-mentioned company or sector move that "
        "spills over. Look as hard for overlooked upside as for overlooked risk. For each blind spot, say what "
        "could happen if it plays out, and how likely that is on this evidence. If the obvious story is the "
        "whole story, say so.",
        ("social_brief", "consumer_brief", "event_data", "flow_data", "signals"), "radar_report")


def _reports(state) -> str:
    return (f"### Trend Spotter\n{state['trend_report']}\n\n### Social Pulse\n{state['social_report']}\n\n### Event Scanner\n{state['event_report']}\n\n"
            f"### Flow Reader\n{state['flow_report']}\n\n### Radar\n{state['radar_report']}\n\n"
            f"### Signals computed in code\n{state['signals']}")


def _debater(llm, side: str, other: str, stance: str):
    def node(state) -> dict:
        debate = state["debate"]
        last = debate.get("current") or f"(The {other} has not spoken yet: open with your own case.)"
        prompt = (
            f"You are the {side} on a catalyst desk, arguing what happens to this stock next. {stance} "
            "Anchor every point in a dated catalyst or a figure from the reports, name the horizon you mean, "
            "and answer the other side's strongest point directly. About 150 words.\n\n"
            f"{_header(state)}\n\n## Reports\n{_reports(state)}\n\n"
            f"## Debate so far\n{debate.get('history') or '(none)'}\n\n## Last {other} argument\n{last}\n\n"
            f"{_RULES}{get_language_instruction()}"
        )
        argument = f"{side}: {llm.invoke(prompt).content}"
        return {"debate": {**debate, "history": f"{debate.get('history', '')}\n\n{argument}".strip(),
                           "current": argument, "count": debate.get("count", 0) + 1,
                           f"{side.lower()}_case": argument}}
    return node


def create_bull(llm):
    return _debater(llm, "Bull", "Bear", "Make the strongest evidence-based case that the stock is higher in "
                    "two weeks and by its next catalyst.")


def create_bear(llm):
    return _debater(llm, "Bear", "Bull", "Make the strongest evidence-based case that the stock is lower in "
                    "two weeks and by its next catalyst.")


def create_judge(llm, samples: int = 1):
    """The judge; with ``samples`` above 1 it answers that many times in parallel, and the code averages them."""
    structured = bind_structured(llm, CatalystCall, "Judge")

    def node(state) -> dict:
        prompt = (
            "You are the judge. From the reports and the debate, make the forward call on this stock.\n"
            "- Pick the horizon from the catalyst itself: a report in 5 days and a regulatory decision in two "
            "months call for different horizons. If nothing is scheduled, use the horizon over which the "
            "current chatter, flow or event usually plays out, and say why.\n"
            "- Start from the base rates below: how often this stock rose after weeks like this one and after "
            "its past reports. Stocks rise more often than they fall, so a lean away from the base rate needs "
            "evidence you can name, and 'the options price a big move' is not by itself a reason to expect a "
            "fall. Weigh the bull and bear cases equally; neither has the last word.\n"
            "- Give two to four mutually exclusive scenarios with probabilities summing to 100 and a signed "
            "% move for each. Size the moves against the evidence: the options' implied move, the average "
            "move after past reports, and the recent daily range. For each scenario set drivers (what must "
            "differ for that case) and trigger (the observable that confirms it).\n"
            "- A consumer trend (the Trend Spotter's AWARENESS_GAP, CONSUMER_SURGE, TREND_BUILDING or "
            "TREND_FADING) plays out when the numbers show it: make the next report the catalyst and the horizon "
            "unless something sooner dominates, and weigh how material the trend is to total revenue. A trend "
            "the finance crowd and the price already reflect (TREND_PRICED) carries little edge.\n"
            "- Write the headline: the catalyst in one plain line a trader would recognise.\n"
            "- Give the near term separately: the next one to two weeks (5 to 10 sessions). This is the main "
            "call the reader acts on. Say whether the stock is higher or lower by then, with a probability and "
            "a % range, anchored in the base rates, the flow and the news cycle.\n"
            "- The blip is for someone who has ten seconds: what is going on, what the crowd is not talking "
            "about, and what you think happens next and by when.\n"
            "- Conviction reflects the evidence, not the drama: thin or one-sided data means low conviction.\n\n"
            f"{_header(state)}\n\n## Base rates (your starting point)\n{state.get('base_rates') or '- none'}\n\n"
            f"## Reports\n{_reports(state)}\n\n"
            f"## Bull case\n{state['debate'].get('bull_case') or '(none)'}\n\n"
            f"## Bear case\n{state['debate'].get('bear_case') or '(none)'}\n\n"
            f"{_RULES}{get_language_instruction()}"
        )
        with ThreadPoolExecutor(max_workers=max(1, samples)) as pool:
            results = list(pool.map(lambda _: invoke_structured(structured, prompt, "Judge"),
                                    range(max(1, samples))))
        calls = [r.model_dump() for r in results if r is not None]
        if calls:
            # The runs are read together in code (schemas.consensus); the first is a placeholder until then.
            return {"call": calls[0], "call_samples": calls, "call_text": render_call(calls[0])}
        # Free text keeps the run's work when a model cannot fill the schema; the table marks it for review.
        text = llm.invoke(prompt + "\n\nAnswer in Markdown with these sections: Blip, What's happening, "
                                   "Under the radar, Primary catalyst and date, Horizon, Scenarios "
                                   "(probability, move, trigger), Conviction, Watch, Invalidation.").content
        return {"call": {}, "call_text": text}

    return node


def render_call(call: dict) -> str:
    rows = "\n".join(
        f"| {s['name']} | {s['direction']} | {s['probability_pct']}% | {s['move_pct']:+g}% | "
        f"{s.get('drivers') or '—'} | {s['trigger']} |" for s in call["scenarios"])
    watch = "\n".join(f"- {w}" for w in call["watch"])
    near = call.get("near_term")
    near_text = (f"**Next {near['sessions']} sessions:** {near['direction']} ({near['probability_pct']}%), "
                 f"{near['move_low_pct']:+g}% to {near['move_high_pct']:+g}%: {near['why']}\n\n") if near else ""
    return (f"**Headline:** {call.get('headline') or call['primary_catalyst']}\n\n" + near_text +
            f"**Blip:** {call['blip']}\n\n**What's happening:** {call['whats_happening']}\n\n"
            f"**Under the radar:** {call['under_the_radar']}\n\n"
            f"**Primary catalyst:** {call['primary_catalyst']} ({call['catalyst_date']})\n\n"
            f"**Horizon:** {call['horizon_days']} days: {call['horizon_reason']}\n\n"
            f"| Scenario | Direction | Probability | Move | Drivers | Trigger |\n"
            f"|---|---|---|---|---|---|\n{rows}\n\n"
            f"**Conviction:** {call['conviction']}/100\n\n**Watch:**\n{watch}\n\n"
            f"**Invalidation:** {call['invalidation']}")


def call_json(call: dict) -> str:
    return json.dumps(call, indent=2, ensure_ascii=False)
