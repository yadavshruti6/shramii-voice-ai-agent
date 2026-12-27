"""RAG over a short FAQ + price list (written for this assignment).

Offline retriever: TF-IDF + cosine similarity, standard library only.
Production swap: embeddings + a vector store behind the same
`answer_question()` interface (see docs/integration_design.md).

Hard rule: if retrieval is weak, or the customer asks for an exact repair
price we cannot know before inspection, the agent says it does not know
and hands over to a human. It never invents a price.
"""
from __future__ import annotations

import math
import re
from collections import Counter

FAQ_DOCS = [
    {"id": "faq-visit-fee", "title": "Visit / inspection fee",
     "text": "The visit fee and inspection charge is Rs 299. The visit fee is "
             "adjusted in the final bill if you get the repair done with us. "
             "Visit fee kitni hai: 299 rupaye, repair karane par bill mein adjust ho jati hai."},
    {"id": "faq-reschedule", "title": "Rescheduling and cancellation",
     "text": "Rescheduling or cancelling is free up to 2 hours before the visit "
             "slot. After that a Rs 99 convenience fee may apply."},
    {"id": "faq-warranty", "title": "Repair warranty",
     "text": "Every repair carries a 30-day labour warranty. If the same problem "
             "comes back within 30 days, the revisit is free."},
    {"id": "faq-payment", "title": "Payment methods",
     "text": "Payment is accepted by UPI, card, or cash after the repair is done. "
             "No advance payment is taken on the phone."},
    {"id": "faq-timing", "title": "Visit timing window",
     "text": "The technician arrives within the booked 2-hour slot window and "
             "calls you 30 minutes before reaching."},
    {"id": "faq-spare-parts", "title": "Spare parts",
     "text": "Spare part charges are extra and are quoted by the technician "
             "before fitting. No part is replaced without your approval."},
    {"id": "price-ac", "title": "AC service price list",
     "text": "AC general service Rs 499. AC gas refill Rs 2,499 onwards depending "
             "on gas type. AC deep cleaning Rs 899."},
    {"id": "price-fridge", "title": "Fridge price list",
     "text": "Fridge general checkup Rs 399. Fridge gas refill Rs 1,999 onwards. "
             "Compressor replacement is quoted after inspection."},
    {"id": "price-washing-machine", "title": "Washing machine price list",
     "text": "Washing machine general service Rs 449. Motor or PCB repair is "
             "quoted after inspection."},
    {"id": "price-geyser", "title": "Geyser price list",
     "text": "Geyser general service Rs 399. Heating element replacement Rs 899 "
             "onwards including the part."},
]

STOPWORDS = {"the", "a", "an", "is", "are", "will", "what", "how", "much", "do",
             "does", "i", "you", "me", "my", "to", "of", "for", "in", "on",
             "hai", "kya", "kitni", "kitna", "batao", "aur"}

# Exact total repair cost cannot be known before inspection -> human.
EXACT_COST_PATTERNS = [r"how much will (the )?repair cost", r"total (cost|charge|bill)",
                       r"repair ka (total )?kitna", r"exact (price|cost|charge)"]


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


class TfidfIndex:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self.doc_tokens = [_tokens(d["title"] + " " + d["text"]) for d in docs]
        n = len(docs)
        df = Counter()
        for toks in self.doc_tokens:
            df.update(set(toks))
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self.vectors = [self._vector(toks) for toks in self.doc_tokens]

    def _vector(self, toks: list[str]) -> dict[str, float]:
        tf = Counter(toks)
        return {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in tf.items()}

    def search(self, query: str, top_k: int = 2) -> list[tuple[dict, float]]:
        qv = self._vector(_tokens(query))
        qnorm = math.sqrt(sum(v * v for v in qv.values())) or 1.0
        scored = []
        for doc, dv in zip(self.docs, self.vectors):
            dot = sum(qv[t] * dv.get(t, 0.0) for t in qv)
            dnorm = math.sqrt(sum(v * v for v in dv.values())) or 1.0
            scored.append((doc, dot / (qnorm * dnorm)))
        return sorted(scored, key=lambda x: x[1], reverse=True)[:top_k]


INDEX = TfidfIndex(FAQ_DOCS)
CONFIDENCE_THRESHOLD = 0.12


def answer_question(question: str) -> dict:
    """Return {known, answer, sources, human_handoff, reason}."""
    q = (question or "").lower()
    if any(re.search(p, q) for p in EXACT_COST_PATTERNS):
        return {"known": False, "human_handoff": True,
                "answer": "I don't know the exact repair cost before inspection. "
                          "The visit fee is Rs 299 and is adjusted in the bill if "
                          "you repair with us. A human expert will call you with "
                          "the exact estimate.",
                "sources": ["faq-visit-fee"],
                "reason": "Exact repair cost unknown before inspection"}
    hits = INDEX.search(question)
    if not hits or hits[0][1] < CONFIDENCE_THRESHOLD:
        return {"known": False, "human_handoff": True,
                "answer": "I don't know the answer to that. A human expert will "
                          "call you back shortly.",
                "sources": [],
                "reason": "No FAQ/price-list match above confidence threshold"}
    doc, score = hits[0]
    return {"known": True, "human_handoff": False,
            "answer": doc["text"], "sources": [doc["id"]],
            "reason": f"Answered from {doc['id']} (cosine {score:.2f})"}
