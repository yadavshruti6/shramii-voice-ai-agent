"""Agent 3 — Decision agent: build tomorrow's technician schedule.

Rules (each scheduled / waitlisted / handed-off case gets a one-line reason):
- Confirmed visits keep their slot; reschedules move only to a free slot.
- A technician slot can NEVER be double-booked (enforced here in memory
  and again by UNIQUE(technician_id, visit_date, slot) in the database).
- Freed slots (cancel / reschedule-away / no-answer) are filled from the
  waiting list, preferring a skill match and the customer's preferred slot.
- Unclear or urgent cases go to a human instead of being guessed.
"""
from __future__ import annotations

from .mock_data import SLOTS, TECHNICIANS, VISIT_DATE

TECH_BY_ID = {t["id"]: t for t in TECHNICIANS}


class Scheduler:
    def __init__(self):
        self.booked: dict[tuple[str, str], dict] = {}  # (technician_id, slot) -> entry
        self.schedule: list[dict] = []
        self.human_handoffs: list[dict] = []

    def is_free(self, technician_id: str, slot: str) -> bool:
        return (technician_id, slot) not in self.booked

    def free_slots(self, technician_id: str) -> list[str]:
        return [s for s in SLOTS if self.is_free(technician_id, s)]

    def book(self, technician_id: str, slot: str, customer_id: str, name: str,
             appliance: str, source: str, reason: str) -> dict:
        if not self.is_free(technician_id, slot):
            raise ValueError(
                f"Double booking refused: {technician_id} already booked at {slot} "
                f"for {self.booked[(technician_id, slot)]['customer_id']}")
        entry = {"visit_date": VISIT_DATE, "technician_id": technician_id,
                 "technician_name": TECH_BY_ID[technician_id]["name"], "slot": slot,
                 "customer_id": customer_id, "customer_name": name,
                 "appliance": appliance, "source": source, "reason": reason}
        self.booked[(technician_id, slot)] = entry
        self.schedule.append(entry)
        return entry

    def handoff(self, customer_id: str, name: str, reason: str, priority: str = "normal"):
        self.human_handoffs.append({"customer_id": customer_id, "customer_name": name,
                                    "reason": reason, "priority": priority})


def _pick_technician(sched: Scheduler, appliance: str, preferred_slot: str | None,
                     preferred_tech: str | None = None) -> tuple[str, str] | None:
    """First (technician, slot) that is free and skill-matched, or None."""
    slots_to_try = [preferred_slot] if preferred_slot else SLOTS
    techs = sorted(TECHNICIANS, key=lambda t: 0 if t["id"] == preferred_tech else 1)
    for slot in slots_to_try:
        for tech in techs:
            if appliance in tech["skills"] and sched.is_free(tech["id"], slot):
                return tech["id"], slot
    return None


def decide(cases: list[dict], waitlist: list[dict]) -> Scheduler:
    """cases: one dict per customer merging call outcome + extracted details."""
    sched = Scheduler()
    freed: list[tuple[str, str]] = []  # (technician_id, slot) released for waitlist

    for case in cases:
        c, outcome, d = case["customer"], case["call"]["outcome"], case.get("details") or {}
        override = d.get("intent_override")

        if override == "opt_out" or outcome == "opt_out":
            sched.handoff(c["id"], c["name"],
                          "Customer asked not to be called again; number suppressed, human to confirm opt-out.")
            freed.append((c["technician_id"], c["slot"]))
            continue
        if outcome == "no_answer":
            sched.handoff(c["id"], c["name"],
                          "No answer on confirmation call; human to retry, slot released to waitlist.")
            freed.append((c["technician_id"], c["slot"]))
            continue
        if outcome == "invalid_key":
            sched.handoff(c["id"], c["name"],
                          f"Pressed invalid key '{case['call']['keypress']}'; human to call and confirm manually.")
            continue  # slot held until a human clarifies — not freed, not booked
        if outcome == "cancel" or override == "cancel":
            why = ("Pressed 1 but then said they will not be home; treated as cancel."
                   if override == "cancel" and outcome == "confirm"
                   else "Customer cancelled; slot freed for the waiting list.")
            case["decision_reason"] = why
            freed.append((c["technician_id"], c["slot"]))
            continue
        if d.get("urgency") == "high":
            # Reserve the original slot so nobody else takes it, but a human
            # owns the case (safety first: burning smell / sparking).
            if sched.is_free(c["technician_id"], c["slot"]):
                sched.book(c["technician_id"], c["slot"], c["id"], c["name"],
                           d.get("appliance") or c["appliance"], "urgent_reserved",
                           "Urgent problem reported; slot reserved, human to prioritise.")
            sched.handoff(c["id"], c["name"],
                          f"Urgent: {d.get('problem') or 'possible safety issue'} reported; human to call immediately.",
                          priority="high")
            continue
        if outcome == "reschedule" and (not d.get("preferred_slot")
                                        or d.get("slot_confidence") == "low"):
            sched.handoff(c["id"], c["name"],
                          "Reschedule time unclear/vague; human to agree an exact slot.")
            continue  # original slot held pending human clarification
        if outcome in ("confirm", "reschedule"):
            wanted = d.get("preferred_slot") or c["slot"]
            picked = _pick_technician(sched, d.get("appliance") or c["appliance"],
                                      wanted, preferred_tech=c["technician_id"])
            if picked is None:
                alternatives = sorted({s for t in TECHNICIANS
                                       for s in sched.free_slots(t["id"])
                                       if (d.get("appliance") or c["appliance"]) in t["skills"]})
                case["alternatives_offered"] = alternatives
                sched.handoff(c["id"], c["name"],
                              f"Requested slot {wanted} is already full; offered "
                              f"{', '.join(alternatives) or 'no free slots'}, human to confirm alternative.")
                continue
            tech_id, slot = picked
            if outcome == "reschedule" and slot != c["slot"]:
                freed.append((c["technician_id"], c["slot"]))
            sched.book(tech_id, slot, c["id"], c["name"],
                       d.get("appliance") or c["appliance"], outcome,
                       f"Customer {'confirmed' if outcome == 'confirm' else 'rescheduled'}; "
                       f"booked {slot} with {TECH_BY_ID[tech_id]['name']}.")
            continue
        sched.handoff(c["id"], c["name"], f"Unclear outcome '{outcome}'; human to review.")

    # Fill freed slots from the waiting list (skill + preferred slot first).
    remaining = []
    for w in waitlist:
        placed = None
        for tech_id, slot in list(freed):
            if slot == w["preferred_slot"] and w["appliance"] in TECH_BY_ID[tech_id]["skills"] \
                    and sched.is_free(tech_id, slot):
                placed = (tech_id, slot)
                break
        if placed is None:  # any freed slot with a skill match
            for tech_id, slot in list(freed):
                if w["appliance"] in TECH_BY_ID[tech_id]["skills"] and sched.is_free(tech_id, slot):
                    placed = (tech_id, slot)
                    break
        if placed:
            freed.remove(placed)
            sched.book(placed[0], placed[1], w["id"], w["name"], w["appliance"], "waitlist",
                       f"Waitlist customer filled freed {placed[1]} slot with "
                       f"{TECH_BY_ID[placed[0]]['name']} (skill match).")
        else:
            remaining.append({**w, "reason": "No freed slot matched skill/preference; stays on waiting list."})
    sched.waitlist_remaining = remaining
    sched.schedule.sort(key=lambda e: (e["technician_id"], e["slot"]))
    return sched
