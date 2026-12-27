# MongoDB — transcripts, extracted JSON, decision logs

One document per call in collection `call_documents`. The shape is
semi-structured (transcripts vary in length, extracted fields can be null,
new problem types appear), which is exactly what a document store is for.
Locally the demo writes the same documents to `outputs/mongo_store.json`;
with `MONGO_URI` set and `pymongo` installed, `app/db.py` writes them to a
real MongoDB unchanged.

## One saved document (real output: `outputs/mongo_doc_example.json`)

```json
{
  "_id": "call-C01-2026-12-27",
  "customer_id": "C01",
  "visit_date": "2026-12-27",
  "transcript": [
    {"speaker": "agent", "text": "Hello, this is Shramii home services... Press 1 to confirm, 2 to cancel, or 3 to reschedule."},
    {"speaker": "customer", "text": "[keypress=1] AC is not cooling at all. Address near City Mall..."},
    {"speaker": "agent", "text": "Thank you, your visit is confirmed for tomorrow..."}
  ],
  "extracted": {
    "appliance": "ac", "problem": "not cooling",
    "landmark": "near City Mall, opposite the metro gate",
    "preferred_slot": "09:00", "slot_confidence": "high",
    "urgency": "normal", "sentiment": "neutral",
    "intent_override": null, "question": null
  },
  "rag": null,
  "decision": {
    "call_outcome": "confirm",
    "booked": {"technician_id": "T1", "slot": "09:00", "source": "confirm", "...": "..."},
    "human_handoff": false,
    "reason": "Customer confirmed; booked 09:00 with Ravi Kumar."
  }
}
```

## Query: all cases that need a human

```javascript
db.call_documents.find(
  { "decision.human_handoff": true },
  { customer_id: 1, "decision.reason": 1, "extracted.urgency": 1 }
).sort({ "extracted.urgency": -1 })
```

Local equivalent (no Mongo server needed): `app.db.find_human_cases(documents)`,
which the demo runs and reports.

Useful indexes: `{ customer_id: 1, visit_date: -1 }`,
`{ "decision.human_handoff": 1 }`, text index on `transcript.text` for
searching past calls ("burning smell" across all transcripts).
