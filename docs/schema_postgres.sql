-- Shramii Voice AI Agent — PostgreSQL schema (relational / transactional data)
-- The demo runs the identical schema on SQLite (app/db.py) so it needs no
-- install; point it at PostgreSQL in production with no logic changes.

CREATE TABLE technicians (
    id     TEXT PRIMARY KEY,
    name   TEXT NOT NULL,
    skills TEXT[] NOT NULL,          -- e.g. {'ac','fridge'}
    area   TEXT
);

CREATE TABLE customers (
    id    TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    do_not_call BOOLEAN NOT NULL DEFAULT FALSE   -- set by opt-out (test case 8)
);

CREATE TABLE visits (
    id            TEXT PRIMARY KEY,
    customer_id   TEXT NOT NULL REFERENCES customers(id),
    technician_id TEXT REFERENCES technicians(id),
    visit_date    DATE NOT NULL,
    slot          TIME NOT NULL,     -- start of the 2-hour window
    appliance     TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN
                    ('scheduled','confirmed','cancelled','rescheduled',
                     'no_answer','human_review','completed'))
);

CREATE TABLE waitlist (
    id             TEXT PRIMARY KEY,
    customer_name  TEXT NOT NULL,
    phone          TEXT NOT NULL,
    appliance      TEXT NOT NULL,
    problem        TEXT,
    preferred_slot TIME,
    landmark       TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- EVERY call response is saved, including no-answer and wrong keys.
CREATE TABLE call_responses (
    id          BIGSERIAL PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    keypress    TEXT,                -- '1' | '2' | '3' | '7' | NULL = no answer
    outcome     TEXT NOT NULL CHECK (outcome IN
                  ('confirm','cancel','reschedule','invalid_key','no_answer','opt_out')),
    free_text   TEXT,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The UNIQUE constraint is the guarantee: one technician, one slot, one visit.
CREATE TABLE final_schedule (
    id            BIGSERIAL PRIMARY KEY,
    visit_date    DATE NOT NULL,
    technician_id TEXT NOT NULL REFERENCES technicians(id),
    slot          TIME NOT NULL,
    customer_id   TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    appliance     TEXT NOT NULL,
    source        TEXT NOT NULL,     -- confirm | reschedule | waitlist | urgent_reserved
    reason        TEXT NOT NULL,     -- one-line decision reason
    UNIQUE (technician_id, visit_date, slot)
);

-- Required query: tomorrow's schedule by technician
SELECT t.name AS technician, f.slot, f.customer_name, f.appliance, f.source, f.reason
FROM final_schedule f
JOIN technicians t ON t.id = f.technician_id
WHERE f.visit_date = DATE '2026-12-27'
ORDER BY t.name, f.slot;
