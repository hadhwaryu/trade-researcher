"""The whole desk graph, analysts through judge, with a stand-in model, offline."""

from langchain_core.messages import AIMessage

from trade_researcher.dataflows.sources.events import Block
from trade_researcher.dataflows.sources.social import Feed
from trade_researcher.desk.runner import build_graph, initial_state
from trade_researcher.desk.schemas import CatalystCall, derive
from trade_researcher.desk.signals import Dossier, compute_signals

CALL = {
    "blip": "Quiet 8-K, loud crowd; expect a fade into earnings.",
    "whats_happening": "Rally on a license deal.",
    "under_the_radar": "Equity sale in the same 8-K.",
    "primary_catalyst": "Earnings",
    "catalyst_date": "2026-11-05",
    "horizon_days": 30,
    "horizon_reason": "Next report.",
    "scenarios": [
        {"name": "Fade", "direction": "down", "probability_pct": 60, "move_pct": -10, "trigger": "Miss"},
        {"name": "Run", "direction": "up", "probability_pct": 40, "move_pct": 12, "trigger": "Beat"},
    ],
    "conviction": 50,
    "watch": ["8-K terms"],
    "invalidation": "A beat.",
}


class _Model:
    """Answers every prompt in text and, when bound to the call schema, with CALL."""

    def __init__(self):
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return AIMessage(content=f"reply {len(self.prompts)}")

    def with_structured_output(self, schema):
        assert schema is CatalystCall
        model = self

        class Bound:
            def invoke(self, prompt):
                model.prompts.append(prompt)
                return CatalystCall(**CALL)

        return Bound()


def _dossier():
    d = Dossier("NLST", "2026-10-06", name="Netlist", sector="Technology")
    d.social = {"stocktwits": Feed("StockTwits", True, {"bullish": 70, "bearish": 1, "bull_share_labelled": 0.99,
                                                        "messages": 120}, ["- a post"])}
    d.blocks = {"price": Block("Price", True, {"ret_5d_pct": 3.0}),
                "sec": Block("SEC", True, {"material_8k_items": ["1.01 material agreement signed"]})}
    compute_signals(d)
    return d


def test_the_graph_runs_analysts_debate_and_judge_in_order():
    quick, deep = _Model(), _Model()
    state = build_graph(quick, deep, debate_rounds=2).invoke(initial_state(_dossier()))

    for key in ("trend_report", "social_report", "event_report", "flow_report", "radar_report"):
        assert state[key].startswith("reply")
    history = state["debate"]["history"]
    assert state["debate"]["count"] == 4
    assert history.index("Bull:") < history.index("Bear:")          # bull opens, then they alternate
    assert [line.split(":")[0] for line in history.split("\n\n")] == ["Bull", "Bear", "Bull", "Bear"]
    assert state["call"]["conviction"] == 50
    assert "**Blip:**" in state["call_text"]
    assert len(deep.prompts) == 1 and "CROWDED_BULLISH" in deep.prompts[0]


def test_the_code_not_the_model_does_the_arithmetic():
    out = derive(CALL, coverage=0.8, implied_move=8.0)
    assert out["expected_move_pct"] == -1.2           # 0.6 x -10 + 0.4 x 12
    assert out["skew"] == "Two-sided" and out["confidence"] == 45


def test_a_model_that_cannot_fill_the_schema_falls_back_to_text():
    class Plain(_Model):
        def with_structured_output(self, schema):
            raise NotImplementedError

    state = build_graph(_Model(), Plain(), debate_rounds=1).invoke(initial_state(_dossier()))
    assert state["call"] == {} and state["call_text"].startswith("reply")


def test_the_judge_can_answer_more_than_once():
    quick, deep = _Model(), _Model()
    state = build_graph(quick, deep, debate_rounds=1, judge_samples=3).invoke(initial_state(_dossier()))
    assert len(state["call_samples"]) == 3 and len(deep.prompts) == 3
