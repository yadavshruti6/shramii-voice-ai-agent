# Shramii Voice AI Agent — Home Appliance Repair Visit Confirmation

**Shruti Yadav · AI/ML Internship assignment · text simulation (mock data only)**

Tomorrow has 10 repair visits and 3 technicians. This system calls every
customer to confirm, understands Hindi/English replies, answers price/FAQ
questions from a knowledge base, builds the final technician schedule,
fills freed slots from a 4-person waiting list, and hands unclear or urgent
cases to a human — with a one-line reason for every decision.

## Run it (no installs needed — Python 3.10+ standard library only)

```bash
python3 demo.py                      # or: python3 -m app.demo
python3 -m unittest discover -s tests -v
```

The demo prints the schedule by technician, human handoffs, and the 8 test
case results, and writes everything to `outputs/` (schedule, call
responses, handoffs, test results JSON/Markdown, success + failure traces,
Mongo-style documents, SQLite database).

## Architecture

```
calling_agent ──(1/3 + speech)──▶ detail_agent ──(question)──▶ rag_agent
     │                                 │                            │
     └──(2 / wrong key / no answer)────┴──────────────▶ decision_agent
                                                              │
                                          scheduled ◀─────────┤
                                          human_handoff ◀─────┘ (urgent/unclear/opt-out)
```

- **Agent 1 — Calling** (`app/calling_agent.py`): "Press 1 confirm, 2
  cancel, 3 reschedule" in English + Hindi, a spoken reply for every
  outcome, and **every response saved** — including no answer and wrong keys.
- **Agent 2 — Detail** (`app/detail_agent.py`): free text/speech in Hindi,
  English or Hinglish → structured JSON (appliance, problem, landmark,
  preferred slot, urgency, sentiment, intent override). Vague times
  ("sometime after lunch, maybe") never invent a slot. Words beat keys:
  pressing 1 then saying "I will not be home" is a cancel.
- **RAG** (`app/rag.py`, source: `data/faq_and_price_list.md`): TF-IDF
  retrieval over a 10-document FAQ + price list. Unknown answers and exact
  repair costs are **not invented** — the agent says it does not know and
  hands over to a human.
- **Agent 3 — Decision** (`app/decision_agent.py`): books confirmed /
  rescheduled visits, fills freed slots from the waiting list (skill +
  preferred slot), refuses double-booking, and routes urgent/unclear cases
  to a human. Every booking and handoff carries a one-line reason.
- **Graph** (`app/graph.py`): state, nodes, edges, conditional routing and
  human handoff in a clearly-labelled **LangGraph-compatible** runtime, so
  the project runs anywhere. `app/langgraph_adapter.py` contains the real
  LangGraph wiring plus the LangChain prompt + structured-output detail
  agent, ready when the packages are installed.

### Enabling real LangGraph / LangChain / LangSmith

```bash
pip install -r requirements.txt
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY=<key from smith.langchain.com>
export LANGSMITH_PROJECT=shramii-voice-ai
export OPENAI_API_KEY=<key>   # or swap in any LangChain chat model
```

Then `from app.langgraph_adapter import build_real_graph` builds the
identical graph with real LangGraph, and runs export to LangSmith.
**Honesty note:** the traces in `outputs/trace_success.json` /
`trace_failure.json` are *local* traces in LangSmith's run-tree shape
produced by `app/tracing.py` — they are not LangSmith cloud traces, because
no API key was available in this environment. One success (clean confirm,
C01) and one failure (invalid key 7, C07) are included as required.

## Why two databases?

- **PostgreSQL** for anything transactional and relational: customers,
  visits, technicians, waitlist, call responses, final schedule. The
  schedule needs integrity guarantees — `UNIQUE(technician_id, visit_date,
  slot)` makes double-booking impossible at the database level, even with
  concurrent writers. Full DDL: `docs/schema_postgres.sql`. (The demo runs
  the identical schema on SQLite so it needs no server.)
- **MongoDB** for semi-structured call artefacts: transcripts (variable
  length), extracted JSON (nullable, evolving fields) and decision logs.
  Forcing these into rigid tables would mean constant migrations; documents
  fit naturally and are searchable. Schema + example + query:
  `docs/schema_mongo.md`. (Locally modelled as a JSON document store;
  set `MONGO_URI` + install `pymongo` for real MongoDB.)

Schedule-by-technician SQL and the Mongo human-cases query are in those two
docs, and both are executed by the demo against the local stores.

## The 8 test cases

| # | Case | Behaviour |
|---|------|-----------|
| 1 | Presses 7 | Invalid key saved, retry prompt, human follow-up |
| 2 | No answer | `no_answer` saved, human retry, slot freed to waitlist |
| 3 | Presses 1, then "I will not be home" | Words override key → cancel |
| 4 | "Come sometime after lunch, maybe" | No invented slot; human agrees exact time |
| 5 | Asks for a full slot | Double-booking refused; alternatives offered |
| 6 | Burning smell | Urgency high, safety advice, immediate human handoff |
| 7 | "How much will repair cost?" | Says it doesn't know exact cost; human follows up |
| 8 | "Do not call me again" | Opt-out logged, number suppressed |

Full results: `outputs/test_cases_results.md` / `.json`; unit tests in
`tests/test_all.py` cover all 8 plus double-booking (scheduler + DB
constraint), RAG known/unknown, and Hindi extraction.

## Other deliverables in this repo

- `docs/flow_diagram.md` — Mermaid flow diagram
- `docs/integration_design.md` — one-page APIs / webhooks / tables / failure handling
- `data/finetune_examples.jsonl` — exactly 10 Hindi/English → JSON fine-tuning examples
- `DEMO_SCRIPT.md` — timestamped 3-minute demo video script
- `outputs/` — generated schedule, traces, test results, documents

## Limitations (stated plainly)

- Text simulation only: no real telephony/STT/TTS; keypress + transcript are inputs.
- Offline detail extraction is keyword/regex (deterministic, testable);
  the LangChain structured-output version is in the adapter for production.
- RAG is TF-IDF over 10 short documents; production would use embeddings +
  a vector store behind the same interface.
- Traces are local LangSmith-style JSON, not cloud traces (see above).
- Slot model is fixed 2-hour windows; travel time / geography not modelled.

## How to explain this in the review (60 seconds)

"Three agents on one graph. The calling agent saves *every* response,
including silence and wrong keys, because the decision agent needs them.
The detail agent turns Hindi or English speech into JSON and never guesses
a vague time. RAG answers only what the FAQ/price list actually says —
exact repair cost is unknown before inspection, so it says so and a human
calls back. The decision agent books only free technician slots, fills
cancellations from the waitlist, and the database UNIQUE constraint makes
double-booking impossible even if two calls race. Anything urgent, unclear
or opt-out goes to a human with a one-line reason."
