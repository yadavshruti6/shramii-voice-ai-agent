# Integration design (one page)

## Components
Telephony provider (Exotel/Twilio-style) ⇄ FastAPI service ⇄ LangGraph agent
graph (calling → detail → RAG → decision → human handoff) ⇄ PostgreSQL
(schedule of record) + MongoDB (transcripts/logs) + Redis (call state,
idempotency) + LangSmith (traces). Speech: provider STT/TTS with Hindi +
English voices; DTMF keypresses arrive as webhook events.

## APIs (our service)
| Endpoint | Purpose |
|---|---|
| `POST /campaigns/tomorrow` | Load tomorrow's visits, enqueue confirmation calls |
| `POST /calls/{visit_id}/start` | Place one outbound call via telephony provider |
| `GET /schedule?date=YYYY-MM-DD` | Final schedule grouped by technician |
| `GET /handoffs?status=open` | Human queue with one-line reasons |
| `POST /handoffs/{id}/resolve` | Human records outcome; schedule updated transactionally |
| `POST /waitlist` / `GET /waitlist` | Waiting-list CRUD |

## Webhooks (provider → us, signature-verified)
| Event | Handling |
|---|---|
| `call.answered` | Play prompt (Hindi first, then English), collect DTMF |
| `dtmf.received` | Save to `call_responses`, route graph: 1/3 → detail agent, 2 → decision |
| `speech.transcribed` | Detail agent extraction (structured JSON) → RAG if a question |
| `call.no_answer` / `call.failed` | Save outcome, schedule 1 retry after 2 h, then human |
| `call.completed` | Persist transcript document to MongoDB, close trace |

## Database tables
PostgreSQL: `technicians`, `customers` (incl. `do_not_call`), `visits`,
`waitlist`, `call_responses`, `final_schedule` with
`UNIQUE(technician_id, visit_date, slot)` — double-booking is impossible
even under concurrent writes (full DDL: `docs/schema_postgres.sql`).
MongoDB: `call_documents` (transcript + extracted JSON + decision log).

## Failure handling
- **Idempotency:** every webhook carries provider event ID; duplicates are
  dropped via Redis `SETNX` + unique index. Replayed DTMF never double-books.
- **Invalid key / silence:** re-prompt once, then human handoff; response saved.
- **STT/LLM timeout or low confidence:** never guess — route to human with
  the partial transcript attached.
- **RAG unknown / exact price asked:** agent says it does not know, human
  calls back; no invented prices, ever.
- **Urgent keywords (burning smell, sparking):** safety script ("switch off
  the appliance"), slot reserved, priority human handoff + ops alert.
- **Opt-out:** `do_not_call=true` immediately, number suppressed from all
  future campaigns, confirmation logged.
- **Provider/DB outage:** calls pause (queue in Redis), schedule writes are
  transactional; on recovery the decision agent re-runs from saved
  `call_responses`, so no customer answer is ever lost.
- **Observability:** LangSmith trace per call (success + failure), alerts on
  handoff rate, invalid-key rate, and no-answer rate.
