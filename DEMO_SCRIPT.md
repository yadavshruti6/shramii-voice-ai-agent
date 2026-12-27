# 3-minute demo video script

Record screen + voice. Terminal font large. Repo open in editor beside terminal.

**0:00–0:20 — Problem.** "I'm Shruti Yadav. Tomorrow Shramii has 10 appliance
repair visits, 3 technicians and a waiting list of 4. My voice AI agent calls
every customer, confirms in Hindi or English, and builds the final schedule."
Show `docs/flow_diagram.md` diagram.

**0:20–0:50 — Architecture.** Show README diagram. "Three agents on one
LangGraph-style graph: calling, detail extraction to structured JSON, and a
decision agent — plus RAG over an FAQ and price list, and a human handoff
node. It runs on the Python standard library; the real LangGraph, LangChain
and LangSmith wiring is in `app/langgraph_adapter.py`."

**0:50–1:40 — Live run.** Run `python3 demo.py`. Narrate the output:
confirmed visits booked by technician; Priya cancelled and waitlist customer
Divya filled her 9 AM slot; Karan rescheduled to 3 PM and Kavita filled his
old slot; Vikram didn't answer so Manoj from the waitlist took 9 AM; Sunita
reported a burning smell — urgent human handoff; Neha pressed 7 — saved and
handed to a human. Point at the one-line reason on every row.

**1:40–2:20 — The 8 test cases.** Show the PASS list, then
`outputs/test_cases_results.md`. Highlight case 3 (presses 1 but says "I will
not be home" → cancel), case 4 (vague time → no invented slot), case 7
(exact repair cost → "I don't know", human follows up, no invented price),
case 8 (opt-out suppressed).

**2:20–2:45 — Data + traces.** Show `docs/schema_postgres.sql` UNIQUE
constraint ("double-booking is impossible in the database, not just in
code"), `outputs/mongo_doc_example.json` (transcript + extracted JSON +
decision), and the success/failure trace JSON files. Be honest: "These are
local LangSmith-style traces; with a LangSmith API key the same graph
exports real traces."

**2:45–3:00 — Tests + close.** Run `python3 -m unittest discover -s tests`
— all green. "Mock data, text simulation, every decision explained in one
line, humans handle anything unclear or urgent. Thank you."
