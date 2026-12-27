"""Agent 2 — Detail agent: free text/speech (Hindi or English) -> structured JSON.

Production path: a LangChain chat model with structured output
(see EXTRACTION_PROMPT + app/langgraph_adapter.py). Offline path used by the
demo: deterministic keyword/regex extraction so the whole project runs with
the standard library only and every test is reproducible.
"""
from __future__ import annotations

import re

EXTRACTION_PROMPT = """You extract structured details from a home-appliance repair
customer's reply, which may be in Hindi, English, or Hinglish.
Return ONLY JSON matching this schema:
{"appliance": str|null, "problem": str|null, "landmark": str|null,
 "preferred_slot": "HH:00"|null, "slot_confidence": "high"|"low",
 "urgency": "normal"|"high", "sentiment": "positive"|"neutral"|"negative",
 "intent_override": "cancel"|"opt_out"|null, "question": str|null}
Rules: never invent a slot from vague words like "maybe" or "sometime"
(slot_confidence="low", preferred_slot=null). Burning smell, smoke or
sparking means urgency="high". "I will not be home" means
intent_override="cancel" even if the customer pressed 1.
Customer reply: {reply}"""

# The same schema as a JSON-Schema dict — used for LangChain structured
# output (with_structured_output) and to validate the offline extractor.
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "appliance": {"type": ["string", "null"]},
        "problem": {"type": ["string", "null"]},
        "landmark": {"type": ["string", "null"]},
        "preferred_slot": {"type": ["string", "null"]},
        "slot_confidence": {"enum": ["high", "low"]},
        "urgency": {"enum": ["normal", "high"]},
        "sentiment": {"enum": ["positive", "neutral", "negative"]},
        "intent_override": {"enum": ["cancel", "opt_out", None]},
        "question": {"type": ["string", "null"]},
    },
    "required": ["appliance", "problem", "landmark", "preferred_slot",
                 "slot_confidence", "urgency", "sentiment", "intent_override", "question"],
}

APPLIANCES = {
    "ac": ["air conditioner", "a/c", "ac", "एसी"],
    "fridge": ["refrigerator", "fridge", "फ्रिज"],
    "washing_machine": ["washing machine", "वॉशिंग मशीन", "kapde dhone"],
    "geyser": ["geyser", "गीजर", "water heater"],
    "microwave": ["microwave", "माइक्रोवेव"],
    "tv": ["television", "tv", "टीवी"],
    "fan": ["ceiling fan", "pankha", "पंखा", "fan"],
    "cooler": ["cooler", "कूलर"],
}

PROBLEMS = [
    ("burning smell", ["burning smell", "jalne ki smell", "जलने की", "smoke", "dhuaan", "धुआं"]),
    ("sparking", ["sparking", "spark", "chingari", "चिंगारी"]),
    ("not cooling", ["not cooling", "thanda nahi", "ठंडा नहीं", "cooling nahi"]),
    ("leaking water", ["leaking", "leak", "paani tapak", "पानी टपक", "water dripping"]),
    ("not starting", ["not starting", "chal nahi raha", "चालू नहीं", "band pad gaya", "not turning on"]),
    ("loud noise", ["loud noise", "awaaz", "आवाज़", "shor", "noise"]),
    ("no hot water", ["no hot water", "garam paani nahi", "गर्म पानी नहीं"]),
    ("not spinning", ["not spinning", "ghum nahi raha"]),
]

URGENT_WORDS = ["burning", "jalne", "जलने", "smoke", "dhuaan", "धुआं", "spark",
                "chingari", "चिंगारी", "urgent", "turant", "तुरंत", "emergency"]
VAGUE_WORDS = ["maybe", "sometime", "shayad", "शायद", "kabhi bhi", "after lunch",
               "lunch ke baad", "dekhte hain", "pata nahi"]
CANCEL_WORDS = ["will not be home", "not be home", "ghar par nahi", "ghar pe nahi",
                "घर पर नहीं", "cancel kar", "cancel", "nahi chahiye", "mat aaiye"]
OPT_OUT_WORDS = ["do not call", "don't call", "dobara call mat", "call mat karo",
                 "फोन मत", "stop calling", "remove my number"]
NEGATIVE_WORDS = ["pareshan", "परेशान", "gussa", "bad service", "complaint", "mat karo"]
POSITIVE_WORDS = ["thank", "dhanyavaad", "धन्यवाद", "shukriya", "great", "theek hai", "ठीक"]


def _contains(text: str, words: list[str]) -> bool:
    return any(w in text for w in words)


def _extract_slot(text: str) -> tuple[str | None, str]:
    """Return (slot, confidence). Vague wording never invents a slot."""
    if _contains(text, VAGUE_WORDS):
        return None, "low"
    m = re.search(r"\b(9|11|1|3|5)\s*(?:baje|बजे|pm|am|:00)", text)
    if m:
        hour = int(m.group(1))
        if hour in (1, 3, 5):  # afternoon/evening visits in this schedule
            hour += 12
        return f"{hour:02d}:00", "high"
    m = re.search(r"\b(09|11|13|15|17):00\b", text)
    if m:
        return f"{m.group(1)}:00", "high"
    if _contains(text, ["subah", "सुबह", "morning"]):
        return "09:00", "high"
    if _contains(text, ["shaam", "शाम", "evening"]):
        return "17:00", "high"
    return None, "low"


def _extract_landmark(text: str, raw: str) -> str | None:
    patterns = [
        r"(?:near|opposite|behind|in front of)\s+([^.,]+)",
        r"([^.,]+?)\s+ke (?:paas|saamne|peeche)",
        r"([^.,।]+?)\s+के (?:पास|सामने|पीछे)",
        r"landmark[:\s]+([^.,]+)",
    ]
    for pat in patterns:
        m = re.search(pat, raw, flags=re.IGNORECASE)
        if m:
            return m.group(0).strip()
    return None


def extract_details(free_text: str, known_appliance: str | None = None) -> dict:
    """Hindi/English/Hinglish reply -> structured JSON (EXTRACTION_SCHEMA)."""
    raw = free_text or ""
    text = raw.lower()

    appliance = known_appliance
    for name, words in APPLIANCES.items():
        # word-boundary match for short tokens so "ac" does not fire inside "machine"
        if any(re.search(rf"\b{re.escape(w)}\b", text) if w.isascii() and len(w) <= 3
               else w in text for w in words):
            appliance = name
            break

    problem = next((label for label, words in PROBLEMS if _contains(text, words)), None)
    slot, confidence = _extract_slot(text)

    if _contains(text, OPT_OUT_WORDS):
        override = "opt_out"
    elif _contains(text, CANCEL_WORDS):
        override = "cancel"
    else:
        override = None

    question = None
    q = re.search(r"([^.?!]*(?:kitni|kitna|how much|charge|fee|cost|price)[^.?!]*\??)", text)
    if q and ("?" in raw or "kitn" in text or "how much" in text):
        question = q.group(1).strip()

    if _contains(text, NEGATIVE_WORDS) or override:
        sentiment = "negative"
    elif _contains(text, POSITIVE_WORDS):
        sentiment = "positive"
    else:
        sentiment = "neutral"

    return {
        "appliance": appliance,
        "problem": problem,
        "landmark": _extract_landmark(text, raw),
        "preferred_slot": slot,
        "slot_confidence": confidence,
        "urgency": "high" if _contains(text, URGENT_WORDS) else "normal",
        "sentiment": sentiment,
        "intent_override": override,
        "question": question,
    }
