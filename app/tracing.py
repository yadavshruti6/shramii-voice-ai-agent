"""Local trace recorder producing LangSmith-style trace JSON.

Honesty note: these are LOCAL traces in LangSmith's run-tree shape
(id / name / run_type / inputs / outputs / child_runs / error / latency).
They are not LangSmith cloud traces. To get real LangSmith traces, install
langsmith, set LANGSMITH_API_KEY + LANGSMITH_TRACING=true, and use the
@traceable wiring in app/langgraph_adapter.py — the same node functions
then report to LangSmith automatically.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone


class TraceRecorder:
    def __init__(self, name: str, inputs: dict, tags: list[str] | None = None):
        self.run = {
            "id": str(uuid.uuid4()), "name": name, "run_type": "chain",
            "inputs": inputs, "outputs": None, "error": None,
            "start_time": datetime.now(timezone.utc).isoformat(),
            "end_time": None, "latency_ms": None,
            "tags": tags or [], "child_runs": [],
            "metadata": {"source": "local TraceRecorder (LangSmith-style shape, "
                                   "not a LangSmith cloud trace)"},
        }
        self._t0 = time.perf_counter()

    def child(self, name: str, run_type: str, inputs: dict, outputs: dict,
              error: str | None = None, latency_ms: float = 0.0):
        self.run["child_runs"].append({
            "id": str(uuid.uuid4()), "name": name, "run_type": run_type,
            "inputs": inputs, "outputs": outputs, "error": error,
            "latency_ms": round(latency_ms, 2)})

    def finish(self, outputs: dict, error: str | None = None) -> dict:
        self.run["outputs"] = outputs
        self.run["error"] = error
        self.run["end_time"] = datetime.now(timezone.utc).isoformat()
        self.run["latency_ms"] = round((time.perf_counter() - self._t0) * 1000, 2)
        return self.run
