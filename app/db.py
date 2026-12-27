"""Storage layer.

Relational data (customers / visits / technicians / waitlist /
call_responses / final_schedule) belongs in PostgreSQL — see
docs/schema_postgres.sql. For a zero-install demo the same schema runs on
SQLite, including UNIQUE(technician_id, visit_date, slot), which is what
makes double-booking impossible at the database level.

Semi-structured data (call transcripts, extracted JSON, decision logs)
belongs in MongoDB — see docs/schema_mongo.md. Locally it is modelled as a
JSON document store file with the same document shape; if pymongo and a
MONGO_URI are available, `save_mongo_documents()` writes to real MongoDB.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS technicians (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, skills TEXT NOT NULL, area TEXT);
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
    id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers(id),
    technician_id TEXT REFERENCES technicians(id), visit_date TEXT NOT NULL,
    slot TEXT NOT NULL, appliance TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS waitlist (
    id TEXT PRIMARY KEY, customer_name TEXT NOT NULL, phone TEXT NOT NULL,
    appliance TEXT NOT NULL, problem TEXT, preferred_slot TEXT, landmark TEXT);
CREATE TABLE IF NOT EXISTS call_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT NOT NULL,
    keypress TEXT, outcome TEXT NOT NULL, free_text TEXT, recorded_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS final_schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT, visit_date TEXT NOT NULL,
    technician_id TEXT NOT NULL, slot TEXT NOT NULL, customer_id TEXT NOT NULL,
    customer_name TEXT NOT NULL, appliance TEXT NOT NULL,
    source TEXT NOT NULL, reason TEXT NOT NULL,
    UNIQUE (technician_id, visit_date, slot));
"""

SCHEDULE_BY_TECHNICIAN_SQL = """
SELECT technician_id, slot, customer_name, appliance, source, reason
FROM final_schedule
WHERE visit_date = ?
ORDER BY technician_id, slot;
"""


def build_sqlite_db(path: Path, customers, technicians, waitlist,
                    call_responses, schedule, visit_date) -> sqlite3.Connection:
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path)
    conn.executescript(SQLITE_SCHEMA)
    conn.executemany("INSERT INTO technicians VALUES (?,?,?,?)",
                     [(t["id"], t["name"], ",".join(t["skills"]), t["area"]) for t in technicians])
    conn.executemany("INSERT INTO customers VALUES (?,?,?)",
                     [(c["id"], c["name"], c["phone"]) for c in customers])
    conn.executemany("INSERT INTO visits VALUES (?,?,?,?,?,?,?)",
                     [(f"V{c['id'][1:]}", c["id"], c["technician_id"], visit_date,
                       c["slot"], c["appliance"], "scheduled") for c in customers])
    conn.executemany("INSERT INTO waitlist VALUES (?,?,?,?,?,?,?)",
                     [(w["id"], w["name"], w["phone"], w["appliance"], w["problem"],
                       w["preferred_slot"], w["landmark"]) for w in waitlist])
    conn.executemany(
        "INSERT INTO call_responses (customer_id, keypress, outcome, free_text, recorded_at)"
        " VALUES (?,?,?,?,?)",
        [(r["customer_id"], r["keypress"], r["outcome"], r["free_text"], r["recorded_at"])
         for r in call_responses])
    # UNIQUE(technician_id, visit_date, slot) raises sqlite3.IntegrityError
    # on any double-booking attempt — the last line of defence.
    conn.executemany(
        "INSERT INTO final_schedule (visit_date, technician_id, slot, customer_id,"
        " customer_name, appliance, source, reason) VALUES (?,?,?,?,?,?,?,?)",
        [(e["visit_date"], e["technician_id"], e["slot"], e["customer_id"],
          e["customer_name"], e["appliance"], e["source"], e["reason"]) for e in schedule])
    conn.commit()
    return conn


def schedule_by_technician(conn: sqlite3.Connection, visit_date: str) -> list[dict]:
    cur = conn.execute(SCHEDULE_BY_TECHNICIAN_SQL, (visit_date,))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


# ---- MongoDB-style document store (transcripts / extracted JSON / logs) ----

def save_mongo_documents(path: Path, documents: list[dict]) -> str:
    """Write documents locally as JSON; also to real MongoDB if configured."""
    path.write_text(json.dumps(documents, indent=2, ensure_ascii=False), encoding="utf-8")
    uri = os.environ.get("MONGO_URI")
    if uri:
        try:
            from pymongo import MongoClient  # optional dependency
            db = MongoClient(uri)["shramii"]
            db.call_documents.delete_many({})
            db.call_documents.insert_many(documents)
            return f"MongoDB ({len(documents)} docs) + {path}"
        except ImportError:
            return f"{path} (pymongo not installed; local JSON store only)"
    return f"{path} (local JSON store; set MONGO_URI + install pymongo for real MongoDB)"


def find_human_cases(documents: list[dict]) -> list[dict]:
    """Local equivalent of the Mongo query in docs/schema_mongo.md:
    db.call_documents.find({"decision.human_handoff": true})"""
    return [d for d in documents if d.get("decision", {}).get("human_handoff")]
