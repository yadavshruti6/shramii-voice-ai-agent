"""Agent 1 — Calling agent: IVR-style keypress confirmation.

Press 1 confirm, 2 cancel, 3 reschedule. Every response is saved —
including no answer and wrong keys — because "no data" is still data
the decision agent and a human follow-up need.
"""
from __future__ import annotations

from datetime import datetime, timezone

PROMPT_EN = ("Hello, this is Shramii home services. Your appliance repair visit "
             "is scheduled for tomorrow. Press 1 to confirm, 2 to cancel, "
             "or 3 to reschedule.")
PROMPT_HI = ("Namaste, main Shramii home services se bol raha hoon. Kal aapki "
             "appliance repair visit hai. Confirm karne ke liye 1 dabaiye, "
             "cancel ke liye 2, aur reschedule ke liye 3 dabaiye.")

KEY_MAP = {"1": "confirm", "2": "cancel", "3": "reschedule"}

REPLIES = {
    "confirm": "Thank you, your visit is confirmed for tomorrow. "
               "Dhanyavaad, aapki visit kal ke liye confirm ho gayi hai.",
    "cancel": "Your visit is cancelled. You can rebook anytime. "
              "Aapki visit cancel kar di gayi hai.",
    "reschedule": "Sure, let us find a new time. "
                  "Theek hai, hum naya samay dekhte hain.",
    "invalid_key": "Sorry, that is not a valid option. Please press 1 to confirm, "
                   "2 to cancel, or 3 to reschedule.",
    "no_answer": "",  # nobody picked up; nothing was said to the customer
    "opt_out": "Understood, we will not call you again. "
               "Samajh gaya, hum aapko dobara call nahi karenge.",
}


def handle_call(customer: dict, keypress: str | None, free_text: str = "") -> dict:
    """One simulated call. Returns the saved call-response record."""
    if keypress is None:
        outcome = "no_answer"
    elif keypress in KEY_MAP:
        outcome = KEY_MAP[keypress]
    else:
        outcome = "invalid_key"
    return {
        "customer_id": customer["id"],
        "customer_name": customer["name"],
        "phone": customer["phone"],
        "prompt_en": PROMPT_EN,
        "prompt_hi": PROMPT_HI,
        "keypress": keypress,
        "outcome": outcome,
        "agent_reply": REPLIES[outcome],
        "free_text": free_text,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
