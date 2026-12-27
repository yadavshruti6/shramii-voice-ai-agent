"""End-to-end text simulation: 10 customers + waitlist + 8 test cases.

Run:  python3 -m app.demo        (or: python3 demo.py)
Writes outputs/: schedule.json, call_responses.json, human_handoffs.json,
test_cases_results.json/.md, trace_success.json, trace_failure.json,
mongo_store.json, mongo_doc_example.json, shramii.db (SQLite)
"""
from __future__ import annotations

import json
from pathlib import Path

from . import db as dbmod
from .decision_agent import decide
from .graph import build_graph
from .mock_data import CUSTOMERS, TECHNICIANS, VISIT_DATE, WAITLIST
from .scenarios import run_test_cases
from .tracing import TraceRecorder

OUT = Path(__file__).resolve().parent.parent / "outputs"


def _write(name: str, data) -> Path:
    path = OUT / name
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def run_demo() -> dict:
    OUT.mkdir(exist_ok=True)
    graph = build_graph()

    # --- Agents 1+2 (+RAG) per customer, through the graph ---
    cases, call_responses, mongo_docs = [], [], []
    success_trace = failure_trace = None
    for cust in CUSTOMERS:
        tracer = TraceRecorder(
            f"visit-confirmation-{cust['id']}",
            {"customer_id": cust["id"], "keypress": cust["keypress"],
             "free_text": cust["free_text"]},
            tags=["shramii", "voice-ai", "simulation"])
        state = graph.invoke(
            {"customer": cust, "keypress": cust["keypress"], "free_text": cust["free_text"]},
            tracer=tracer)
        case = {"customer": cust, "call": state["call"], "details": state.get("details"),
                "rag": state.get("rag"), "state": state}
        cases.append(case)
        call_responses.append(state["call"])
        if cust["id"] == "C01":  # clean confirm -> success trace
            success_trace = tracer.finish(
                {"outcome": state["call"]["outcome"], "details": state.get("details"),
                 "human_handoff": False})
        if cust["id"] == "C07":  # wrong key -> failed trace
            failure_trace = tracer.finish(
                {"outcome": state["call"]["outcome"], "human_handoff": True},
                error="Invalid keypress '7': confirmation could not be completed, "
                      "routed to human handoff")

    # --- Agent 3: decision / scheduling / waitlist fill ---
    sched = decide(cases, WAITLIST)

    # --- Mongo-style documents: transcript + extracted JSON + decision log ---
    handoff_ids = {h["customer_id"]: h for h in sched.human_handoffs}
    booked = {e["customer_id"]: e for e in sched.schedule}
    for case in cases:
        cust, state = case["customer"], case["state"]
        mongo_docs.append({
            "_id": f"call-{cust['id']}-{VISIT_DATE}",
            "customer_id": cust["id"], "visit_date": VISIT_DATE,
            "transcript": state.get("transcript", []),
            "extracted": case["details"],
            "rag": case["rag"],
            "decision": {
                "call_outcome": case["call"]["outcome"],
                "booked": booked.get(cust["id"]),
                "human_handoff": cust["id"] in handoff_ids,
                "reason": (handoff_ids.get(cust["id"]) or booked.get(cust["id"]) or {})
                          .get("reason", case.get("decision_reason", "")),
            },
        })

    # --- Relational store (SQLite locally, PostgreSQL schema in docs/) ---
    conn = dbmod.build_sqlite_db(OUT / "shramii.db", CUSTOMERS, TECHNICIANS, WAITLIST,
                                 call_responses, sched.schedule, VISIT_DATE)
    by_technician = dbmod.schedule_by_technician(conn, VISIT_DATE)
    conn.close()

    # --- 8 required test cases ---
    test_results = run_test_cases()

    # --- Write outputs ---
    _write("schedule.json", {"visit_date": VISIT_DATE, "schedule": sched.schedule,
                             "waitlist_remaining": sched.waitlist_remaining})
    _write("call_responses.json", call_responses)
    _write("human_handoffs.json", sched.human_handoffs)
    _write("test_cases_results.json", test_results)
    _write("trace_success.json", success_trace)
    _write("trace_failure.json", failure_trace)
    mongo_where = dbmod.save_mongo_documents(OUT / "mongo_store.json", mongo_docs)
    _write("mongo_doc_example.json", mongo_docs[0])
    human_cases = dbmod.find_human_cases(mongo_docs)

    md = ["# Test case results\n",
          "| # | Case | Result | Expected |", "|---|------|--------|----------|"]
    for r in test_results:
        md.append(f"| {r['case']} | {r['title']} | "
                  f"{'✅ PASS' if r['passed'] else '❌ FAIL'} | {r['expected']} |")
    (OUT / "test_cases_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # --- Print the demo summary ---
    print(f"=== Shramii Voice AI Agent — schedule for {VISIT_DATE} ===")
    current = None
    for row in by_technician:
        if row["technician_id"] != current:
            current = row["technician_id"]
            name = next(t["name"] for t in TECHNICIANS if t["id"] == current)
            print(f"\n{current} {name}:")
        print(f"  {row['slot']}  {row['customer_name']:<16} {row['appliance']:<16} "
              f"[{row['source']}] {row['reason']}")
    print("\n--- Human handoffs ---")
    for h in sched.human_handoffs:
        print(f"  [{h['priority']}] {h['customer_id']} {h['customer_name']}: {h['reason']}")
    print("\n--- Waitlist remaining ---")
    for w in sched.waitlist_remaining:
        print(f"  {w['id']} {w['name']}: {w['reason']}")
    passed = sum(r["passed"] for r in test_results)
    print(f"\n--- Test cases: {passed}/{len(test_results)} passed ---")
    for r in test_results:
        print(f"  {'PASS' if r['passed'] else 'FAIL'}  {r['case']}. {r['title']}")
    print(f"\nMongo human cases (decision.human_handoff=true): {len(human_cases)}")
    print(f"Document store: {mongo_where}")
    print(f"Outputs written to {OUT}/")
    return {"schedule": sched.schedule, "handoffs": sched.human_handoffs,
            "test_results": test_results, "by_technician": by_technician}


if __name__ == "__main__":
    run_demo()
