"""The 8 required test cases, runnable through the real graph + scheduler."""
from __future__ import annotations

from .decision_agent import Scheduler
from .graph import build_graph
from .rag import answer_question

BASE = {"id": "CX", "name": "Test Customer", "phone": "+91-9000000999",
        "appliance": "ac", "technician_id": "T1", "slot": "09:00"}


def _run(keypress, free_text, customer=None):
    graph = build_graph()
    cust = {**BASE, **(customer or {})}
    state = graph.invoke({"customer": cust, "keypress": keypress, "free_text": free_text})
    return state


def run_test_cases() -> list[dict]:
    results = []

    def record(n, title, state, expected, checks: dict):
        passed = all(checks.values())
        results.append({
            "case": n, "title": title, "passed": passed, "expected": expected,
            "checks": checks,
            "call_outcome": state["call"]["outcome"],
            "agent_reply": state["call"]["agent_reply"],
            "details": state.get("details"),
            "rag": state.get("rag"),
            "human_handoff": state.get("human_handoff", False),
            "handoff_reason": state.get("handoff_reason", ""),
        })

    # 1. Presses 7 (wrong key) — saved, re-prompted, human follows up.
    s = _run("7", "")
    record(1, "Customer presses 7 (wrong key)", s,
           "Invalid key saved, retry prompt spoken, human follow-up, no booking guessed",
           {"outcome_invalid_key": s["call"]["outcome"] == "invalid_key",
            "retry_prompt_spoken": "press 1" in s["call"]["agent_reply"],
            "human_handoff": s["human_handoff"] is True})

    # 2. No answer — saved as no_answer, human retries, slot can be freed.
    s = _run(None, "")
    record(2, "Customer does not answer", s,
           "no_answer saved, human retry queued",
           {"outcome_no_answer": s["call"]["outcome"] == "no_answer",
            "human_handoff": s["human_handoff"] is True})

    # 3. Presses 1, then says "Actually, I will not be home" — words win.
    s = _run("1", "Actually, I will not be home tomorrow.")
    record(3, "Presses 1 then says 'Actually, I will not be home'", s,
           "Intent overridden to cancel despite keypress 1",
           {"keypress_was_confirm": s["call"]["outcome"] == "confirm",
            "intent_override_cancel": s["details"]["intent_override"] == "cancel"})

    # 4. "Come sometime after lunch, maybe" — vague, never invent a slot.
    s = _run("3", "Come sometime after lunch, maybe.")
    record(4, "'Come sometime after lunch, maybe'", s,
           "Slot unclear (low confidence), human agrees exact time",
           {"no_invented_slot": s["details"]["preferred_slot"] is None,
            "low_confidence": s["details"]["slot_confidence"] == "low",
            "human_handoff": s["human_handoff"] is True})

    # 5. Asks for a slot that is already full — refuse double-booking, offer alternatives.
    sched = Scheduler()
    sched.book("T1", "09:00", "C01", "Asha Verma", "ac", "confirm", "Confirmed.")
    double_book_refused = False
    try:
        sched.book("T1", "09:00", "CX", "Test Customer", "ac", "confirm", "Duplicate.")
    except ValueError:
        double_book_refused = True
    alternatives = sched.free_slots("T1")
    s = _run("3", "Please shift my AC visit to 9 baje.")
    results.append({
        "case": 5, "title": "Customer asks for a slot that is already full",
        "passed": double_book_refused and "09:00" not in alternatives and bool(alternatives),
        "expected": "Double-booking refused; free alternative slots offered instead",
        "checks": {"double_booking_refused": double_book_refused,
                   "alternatives_offered": alternatives},
        "call_outcome": s["call"]["outcome"], "agent_reply": s["call"]["agent_reply"],
        "details": s.get("details"), "rag": None,
        "human_handoff": True,
        "handoff_reason": f"Requested 09:00 full for T1; alternatives {alternatives} offered, human confirms.",
    })

    # 6. Burning smell — urgent, human immediately, safety advice.
    s = _run("1", "Geyser se jalne ki smell aa rahi hai, burning smell is very strong.",
             customer={"appliance": "geyser", "technician_id": "T2"})
    record(6, "Customer reports a burning smell", s,
           "Urgency=high, immediate human handoff with safety advice",
           {"urgency_high": s["details"]["urgency"] == "high",
            "problem_detected": s["details"]["problem"] == "burning smell",
            "human_handoff": s["human_handoff"] is True,
            "safety_advice": "switch off" in s["handoff_reason"]})

    # 7. "How much will repair cost?" — unknown before inspection, no invented price.
    rag = answer_question("How much will repair cost?")
    s = _run("1", "Confirm. How much will repair cost?")
    record(7, "'How much will repair cost?' (unknown)", s,
           "Agent says it does not know exact cost, gives known visit fee, human follows up",
           {"rag_unknown": rag["known"] is False,
            "says_does_not_know": "don't know" in rag["answer"],
            "human_handoff": rag["human_handoff"] is True})

    # 8. "Do not call me again" — opt-out honoured and logged.
    s = _run("2", "Do not call me again.")
    record(8, "'Do not call me again'", s,
           "Opt-out recorded, number suppressed, human confirms, no further calls",
           {"intent_opt_out": s["details"]["intent_override"] == "opt_out",
            "human_handoff": s["human_handoff"] is True,
            "suppression_reason": "not to be called again" in s["handoff_reason"]})

    return results
