"""Unit tests: all 8 required cases + double-booking + RAG + Hindi extraction.
Run: python3 -m unittest discover -s tests -v"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import db as dbmod
from app.decision_agent import Scheduler, decide
from app.detail_agent import extract_details
from app.graph import build_graph
from app.mock_data import CUSTOMERS, TECHNICIANS, VISIT_DATE, WAITLIST
from app.rag import answer_question
from app.scenarios import run_test_cases


class TestEightRequiredCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {r["case"]: r for r in run_test_cases()}

    def test_case1_presses_7(self):
        r = self.results[1]
        self.assertTrue(r["passed"], r["checks"])
        self.assertEqual(r["call_outcome"], "invalid_key")

    def test_case2_no_answer(self):
        r = self.results[2]
        self.assertTrue(r["passed"], r["checks"])
        self.assertEqual(r["call_outcome"], "no_answer")
        self.assertTrue(r["human_handoff"])

    def test_case3_press1_then_not_home(self):
        r = self.results[3]
        self.assertTrue(r["passed"], r["checks"])
        self.assertEqual(r["details"]["intent_override"], "cancel")

    def test_case4_after_lunch_maybe(self):
        r = self.results[4]
        self.assertTrue(r["passed"], r["checks"])
        self.assertIsNone(r["details"]["preferred_slot"])
        self.assertTrue(r["human_handoff"])

    def test_case5_full_slot(self):
        r = self.results[5]
        self.assertTrue(r["passed"], r["checks"])
        self.assertTrue(r["checks"]["double_booking_refused"])

    def test_case6_burning_smell(self):
        r = self.results[6]
        self.assertTrue(r["passed"], r["checks"])
        self.assertEqual(r["details"]["urgency"], "high")

    def test_case7_unknown_cost(self):
        r = self.results[7]
        self.assertTrue(r["passed"], r["checks"])
        self.assertFalse(r["rag"]["known"])

    def test_case8_do_not_call(self):
        r = self.results[8]
        self.assertTrue(r["passed"], r["checks"])
        self.assertEqual(r["details"]["intent_override"], "opt_out")


class TestNoDoubleBooking(unittest.TestCase):
    def test_scheduler_refuses_double_booking(self):
        s = Scheduler()
        s.book("T1", "09:00", "C01", "A", "ac", "confirm", "ok")
        with self.assertRaises(ValueError):
            s.book("T1", "09:00", "C02", "B", "ac", "confirm", "duplicate")

    def test_database_unique_constraint_refuses_double_booking(self):
        entry = {"visit_date": VISIT_DATE, "technician_id": "T1", "slot": "09:00",
                 "customer_id": "C01", "customer_name": "A", "appliance": "ac",
                 "source": "confirm", "reason": "ok"}
        dupe = {**entry, "customer_id": "C02", "customer_name": "B"}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(sqlite3.IntegrityError):
                dbmod.build_sqlite_db(Path(tmp) / "t.db", CUSTOMERS, TECHNICIANS,
                                      WAITLIST, [], [entry, dupe], VISIT_DATE)

    def test_full_day_schedule_has_unique_technician_slots(self):
        graph = build_graph()
        cases = []
        for cust in CUSTOMERS:
            state = graph.invoke({"customer": cust, "keypress": cust["keypress"],
                                  "free_text": cust["free_text"]})
            cases.append({"customer": cust, "call": state["call"],
                          "details": state.get("details")})
        sched = decide(cases, WAITLIST)
        keys = [(e["technician_id"], e["slot"]) for e in sched.schedule]
        self.assertEqual(len(keys), len(set(keys)))
        # every entry carries a one-line reason
        self.assertTrue(all(e["reason"] for e in sched.schedule))
        self.assertTrue(all(h["reason"] for h in sched.human_handoffs))
        # waitlist filled at least one freed slot
        self.assertTrue(any(e["source"] == "waitlist" for e in sched.schedule))


class TestRag(unittest.TestCase):
    def test_known_visit_fee(self):
        r = answer_question("What is the visit fee?")
        self.assertTrue(r["known"])
        self.assertIn("299", r["answer"])

    def test_unknown_exact_cost_goes_to_human(self):
        r = answer_question("How much will repair cost?")
        self.assertFalse(r["known"])
        self.assertTrue(r["human_handoff"])

    def test_unrelated_question_unknown(self):
        r = answer_question("Do you sell cricket bats?")
        self.assertFalse(r["known"])
        self.assertTrue(r["human_handoff"])


class TestExtraction(unittest.TestCase):
    def test_hindi_devanagari(self):
        d = extract_details("फ्रिज चालू नहीं हो रहा है। घर बस स्टॉप के पास है। दोपहर 1 बजे ठीक रहेगा।")
        self.assertEqual(d["appliance"], "fridge")
        self.assertEqual(d["problem"], "not starting")
        self.assertEqual(d["preferred_slot"], "13:00")
        self.assertIsNotNone(d["landmark"])

    def test_hinglish(self):
        d = extract_details("AC mein thanda nahi ho raha, school ke paas ghar hai, subah 9 baje aa jao")
        self.assertEqual(d["appliance"], "ac")
        self.assertEqual(d["problem"], "not cooling")
        self.assertEqual(d["preferred_slot"], "09:00")

    def test_washing_machine_not_misread_as_ac(self):
        d = extract_details("Washing machine is making a loud noise, come at 3 baje")
        self.assertEqual(d["appliance"], "washing_machine")
        self.assertEqual(d["preferred_slot"], "15:00")


class TestFinetuneData(unittest.TestCase):
    def test_exactly_10_valid_jsonl(self):
        path = Path(__file__).resolve().parent.parent / "data" / "finetune_examples.jsonl"
        lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines), 10)
        for line in lines:
            obj = json.loads(line)
            assistant = obj["messages"][-1]["content"]
            parsed = json.loads(assistant)  # assistant target must itself be valid JSON
            self.assertIn("appliance", parsed)


if __name__ == "__main__":
    unittest.main()
