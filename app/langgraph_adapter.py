"""Real LangGraph + LangChain + LangSmith wiring (optional dependencies).

The demo runs without these packages via app/graph.py. When they ARE
installed (`pip install -r requirements.txt`), this module builds the
identical graph with real LangGraph, uses a LangChain chat model with
structured output for the detail agent, and LangSmith tracing turns on
automatically from environment variables:

    LANGSMITH_TRACING=true
    LANGSMITH_API_KEY=<your key>        # from smith.langchain.com
    LANGSMITH_PROJECT=shramii-voice-ai
    OPENAI_API_KEY=<your key>           # or swap in any LangChain chat model

Nothing here is faked: importing this module without the packages raises a
clear ImportError telling you what to install.
"""
from __future__ import annotations

from .detail_agent import EXTRACTION_PROMPT, EXTRACTION_SCHEMA
from .graph import (AgentState, calling_node, decision_node, detail_node,
                    human_handoff_node, rag_node, route_after_calling,
                    route_after_decision, route_after_detail)


def build_real_graph():
    try:
        from langgraph.graph import END, StateGraph
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "langgraph is not installed. Run: pip install langgraph langchain-core "
            "langchain-openai langsmith  (the stdlib demo in app/graph.py needs none of these)"
        ) from exc

    g = StateGraph(AgentState)
    g.add_node("calling_agent", calling_node)
    g.add_node("detail_agent", detail_node)  # or llm_detail_node below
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


def llm_detail_node(model_name: str = "gpt-4o-mini"):
    """LangChain detail agent: prompt template + structured output.

    Returns a node function with the same state contract as detail_node,
    so it drops into the graph in place of the regex extractor.
    """
    try:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_openai import ChatOpenAI
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError("Install langchain-core and langchain-openai first.") from exc

    prompt = ChatPromptTemplate.from_template(EXTRACTION_PROMPT)
    model = ChatOpenAI(model=model_name, temperature=0)
    chain = prompt | model.with_structured_output(EXTRACTION_SCHEMA)

    def node(state: AgentState) -> dict:
        details = chain.invoke({"reply": state.get("free_text", "")})
        return {"details": details}

    return node


def traceable_run(name: str):
    """LangSmith @traceable decorator if langsmith is installed, else identity.

    With LANGSMITH_TRACING=true and LANGSMITH_API_KEY set, wrapped runs are
    exported to LangSmith; without them this is a no-op and the local
    TraceRecorder (app/tracing.py) is what produces the demo trace JSON.
    """
    try:
        from langsmith import traceable
        return traceable(name=name)
    except ImportError:  # pragma: no cover - optional dependency
        def identity(fn):
            return fn
        return identity
