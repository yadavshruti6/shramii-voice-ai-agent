"""Graph layer: state, nodes, edges, conditional routing, human handoff.

This is a clearly-labelled LangGraph-COMPATIBLE mini-runtime so the project
runs with the standard library alone (langgraph is not installed in every
environment). The node functions, state shape and routing below are the
exact ones wired into real LangGraph in app/langgraph_adapter.py:

    START -> calling_agent --(confirm/reschedule)--> detail_agent
                          \\--(cancel/no_answer/invalid/opt_out)--> decision_agent
    detail_agent --(question)--> rag_agent --> decision_agent
                 \\--(urgent / unclear / opt_out)--> human_handoff
                 \\--(otherwise)--> decision_agent
    decision_agent --(needs human)--> human_handoff --> END
                   \\--(scheduled)--> END
"""
from __future__ import annotations

import time
from typing import Callable, TypedDict

from .calling_agent import handle_call
from .detail_agent import extract_details
from .rag import answer_question


class AgentState(TypedDict, total=False):
    customer: dict
    keypress: str | None
    free_text: str
    call: dict                 # saved call-response record
    details: dict              # structured JSON from the detail agent
    rag: dict                  # RAG answer, if a question was asked
    route: str                 # last routing decision (for tracing)
    human_handoff: bool
    handoff_reason: str
    transcript: list[dict]


END = "__end__"


class StateGraph:
    """Minimal LangGraph-compatible runtime: add_node / add_edge /
    add_conditional_edges / compile / invoke, with the same semantics."""

    def __init__(self):
        self.nodes: dict[str, Callable[[dict], dict]] = {}
        self.edges: dict[str, str] = {}
        self.conditional: dict[str, tuple[Callable[[dict], str], dict[str, str]]] = {}
        self.entry: str | None = None

    def add_node(self, name: str, fn: Callable[[dict], dict]):
        self.nodes[name] = fn

    def add_edge(self, src: str, dst: str):
        self.edges[src] = dst

    def add_conditional_edges(self, src: str, router: Callable[[dict], str],
                              mapping: dict[str, str]):
        self.conditional[src] = (router, mapping)

    def set_entry_point(self, name: str):
        self.entry = name

    def compile(self):
        graph = self

        class Compiled:
            def invoke(self, state: dict, tracer=None) -> dict:
                node = graph.entry
                while node and node != END:
                    t0 = time.perf_counter()
                    state = {**state, **graph.nodes[node](state)}
                    if tracer:
                        tracer.child(node, "chain",
                                     {"customer_id": state["customer"]["id"]},
                                     {"route": state.get("route"),
                                      "human_handoff": state.get("human_handoff", False)},
                                     latency_ms=(time.perf_counter() - t0) * 1000)
                    if node in graph.conditional:
                        router, mapping = graph.conditional[node]
                        node = mapping[router(state)]
                    else:
                        node = graph.edges.get(node, END)
                return state

        return Compiled()


# ------------------------------- nodes ------------------------------------

def calling_node(state: AgentState) -> dict:
    call = handle_call(state["customer"], state.get("keypress"), state.get("free_text", ""))
    return {"call": call, "transcript": [
        {"speaker": "agent", "text": call["prompt_en"]},
        {"speaker": "customer", "text": f"[keypress={state.get('keypress')}] "
                                        f"{state.get('free_text', '')}".strip()},
        {"speaker": "agent", "text": call["agent_reply"]},
    ]}


def detail_node(state: AgentState) -> dict:
    details = extract_details(state.get("free_text", ""),
                              known_appliance=state["customer"].get("appliance"))
    return {"details": details}


def rag_node(state: AgentState) -> dict:
    question = (state.get("details") or {}).get("question") or state.get("free_text", "")
    rag = answer_question(question)
    transcript = state.get("transcript", []) + [{"speaker": "agent", "text": rag["answer"]}]
    return {"rag": rag, "transcript": transcript}


def decision_node(state: AgentState) -> dict:
    """Per-customer decision flags; final scheduling happens in
    decision_agent.decide() once all customers' outcomes are known."""
    call, d, rag = state.get("call", {}), state.get("details") or {}, state.get("rag") or {}
    outcome, override = call.get("outcome"), d.get("intent_override")
    if override == "opt_out":
        return {"human_handoff": True, "route": "opt_out",
                "handoff_reason": "Customer asked not to be called again; suppress number."}
    if d.get("urgency") == "high":
        return {"human_handoff": True, "route": "urgent",
                "handoff_reason": f"Urgent problem ({d.get('problem')}); human to call now. "
                                  "Safety advice: switch off the appliance."}
    if outcome == "no_answer":
        return {"human_handoff": True, "route": "no_answer",
                "handoff_reason": "No answer; human to retry the call."}
    if outcome == "invalid_key":
        return {"human_handoff": True, "route": "invalid_key",
                "handoff_reason": f"Invalid key '{call.get('keypress')}'; human to confirm manually."}
    if outcome == "reschedule" and (not d.get("preferred_slot")
                                    or d.get("slot_confidence") == "low"):
        return {"human_handoff": True, "route": "unclear_slot",
                "handoff_reason": "Reschedule time vague/unclear; human to agree exact slot."}
    if rag.get("human_handoff"):
        return {"human_handoff": True, "route": "rag_unknown",
                "handoff_reason": rag["reason"]}
    return {"human_handoff": False, "route": outcome or "unknown", "handoff_reason": ""}


def human_handoff_node(state: AgentState) -> dict:
    transcript = state.get("transcript", []) + [
        {"speaker": "system", "text": f"HANDOFF TO HUMAN: {state.get('handoff_reason', '')}"}]
    return {"transcript": transcript}


# ------------------------------ routing -----------------------------------

def route_after_calling(state: AgentState) -> str:
    # Free text always goes through the detail agent: a customer can press 1
    # and then say "actually I will not be home" (test case 3).
    if state.get("free_text"):
        return "detail"
    return "decision"


def route_after_detail(state: AgentState) -> str:
    d = state.get("details") or {}
    if d.get("question"):
        return "rag"
    return "decision"


def route_after_decision(state: AgentState) -> str:
    return "human" if state.get("human_handoff") else "end"


def build_graph():
    g = StateGraph()
    g.add_node("calling_agent", calling_node)
    g.add_node("detail_agent", detail_node)
    g.add_node("rag_agent", rag_node)
    g.add_node("decision_agent", decision_node)
    g.add_node("human_handoff", human_handoff_node)
    g.set_entry_point("calling_agent")
    g.add_conditional_edges("calling_agent", route_after_calling,
                            {"detail": "detail_agent", "decision": "decision_agent"})
    g.add_conditional_edges("detail_agent", route_after_detail,
                            {"rag": "rag_agent", "decision": "decision_agent"})
    g.add_edge("rag_agent", "decision_agent")
    g.add_conditional_edges("decision_agent", route_after_decision,
                            {"human": "human_handoff", "end": END})
    g.add_edge("human_handoff", END)
    return g.compile()
