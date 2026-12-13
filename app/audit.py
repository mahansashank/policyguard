"""Append-only record of reviewer decisions (SQLite).

Database triggers refuse UPDATE and DELETE, so a decision can be added but never edited or removed,
even by a bug in the app. A reviewer who changes their mind records a new decision.
"""
import sqlite3
from datetime import datetime, timezone

from .controls import STATUSES

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id TEXT NOT NULL,
    clause TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('approve', 'override')),
    ai_status TEXT NOT NULL,
    final_status TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS decisions_no_update BEFORE UPDATE ON decisions
BEGIN SELECT RAISE(ABORT, 'decisions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS decisions_no_delete BEFORE DELETE ON decisions
BEGIN SELECT RAISE(ABORT, 'decisions are append-only'); END;
"""


def connect(path=":memory:", check_same_thread=True):
    # Streamlit runs each user interaction on its own thread, so the app opens the database with False.
    conn = sqlite3.connect(path, check_same_thread=check_same_thread)
    conn.executescript(SCHEMA)
    return conn


def record_decision(conn, submission_id, clause, reviewer, action, ai_status, final_status, reason="", unverified=False):
    """Store one reviewer decision. Raises ValueError if it is not a valid, accountable decision."""
    if not isinstance(reviewer, str) or len(reviewer.strip()) < 2:
        raise ValueError("A named reviewer is required.")
    if action not in ("approve", "override"):
        raise ValueError("action must be 'approve' or 'override'.")
    if ai_status not in STATUSES or final_status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}.")
    if action == "approve" and final_status != ai_status:
        raise ValueError("An approval keeps the AI status; use 'override' to change it.")
    if action == "override":
        if final_status == ai_status:
            raise ValueError("An override must change the status.")
        if len(reason.strip()) < 10:
            raise ValueError("An override needs a written reason (at least 10 characters).")
    if action == "override" and final_status == "Pass" and ai_status != "Pass":
        if unverified:
            raise ValueError("A claim with no screenshot cannot be changed to Pass (clause 12.2). Ask for evidence.")
    conn.execute(
        "INSERT INTO decisions (submission_id, clause, reviewer, action, ai_status, final_status, reason, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (submission_id, clause, reviewer.strip(), action, ai_status, final_status, reason.strip(),
         datetime.now(timezone.utc).isoformat(timespec="seconds")))
    conn.commit()


def list_decisions(conn, submission_id):
    cur = conn.execute("SELECT clause, reviewer, action, ai_status, final_status, reason, created_at "
                       "FROM decisions WHERE submission_id = ? ORDER BY id", (submission_id,))
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]