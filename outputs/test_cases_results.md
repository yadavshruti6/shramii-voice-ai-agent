# Test case results

| # | Case | Result | Expected |
|---|------|--------|----------|
| 1 | Customer presses 7 (wrong key) | ✅ PASS | Invalid key saved, retry prompt spoken, human follow-up, no booking guessed |
| 2 | Customer does not answer | ✅ PASS | no_answer saved, human retry queued |
| 3 | Presses 1 then says 'Actually, I will not be home' | ✅ PASS | Intent overridden to cancel despite keypress 1 |
| 4 | 'Come sometime after lunch, maybe' | ✅ PASS | Slot unclear (low confidence), human agrees exact time |
| 5 | Customer asks for a slot that is already full | ✅ PASS | Double-booking refused; free alternative slots offered instead |
| 6 | Customer reports a burning smell | ✅ PASS | Urgency=high, immediate human handoff with safety advice |
| 7 | 'How much will repair cost?' (unknown) | ✅ PASS | Agent says it does not know exact cost, gives known visit fee, human follows up |
| 8 | 'Do not call me again' | ✅ PASS | Opt-out recorded, number suppressed, human confirms, no further calls |
