# Flow diagram

```mermaid
flowchart TD
    A[Tomorrow's 10 visits loaded] --> B[Calling agent<br/>Press 1 confirm · 2 cancel · 3 reschedule]
    B --> C{Response saved<br/>every time}
    C -->|1 confirm / 3 reschedule<br/>+ free speech| D[Detail agent<br/>Hindi/English → structured JSON]
    C -->|2 cancel| H[Decision agent]
    C -->|wrong key / no answer| I[Human handoff<br/>retry / manual confirm]
    D --> E{Question asked?}
    E -->|yes| F[RAG over FAQ + price list]
    E -->|no| H
    F -->|known answer| H
    F -->|unknown / exact cost| I
    D -->|urgent: burning smell, sparking<br/>or vague slot, or opt-out| I
    H --> J{Slot free?<br/>UNIQUE technician+slot}
    J -->|yes| K[Book visit<br/>one-line reason]
    J -->|full| L[Offer free alternatives<br/>human confirms]
    H --> M[Fill freed slots<br/>from waiting list of 4]
    K --> N[Final schedule<br/>by technician]
    M --> N
    I --> N
```

Text version: calling agent collects and saves every response → confirm /
reschedule go to the detail agent (structured JSON, Hindi or English) →
questions go to RAG (unknown → human) → decision agent books only free
technician slots, fills freed slots from the waiting list, and sends
unclear/urgent/opt-out cases to a human with a one-line reason.
