"""
db.py — SQLite database layer for the phishing lab tracker.

Tables
------
victims : one row per target (email, name, unique token)
events  : one row per tracked action (email opened, link clicked, creds submitted)

Usage
-----
    from db import init_db, add_victim, log_event

    init_db()
    token = add_victim("target@example.com", "Alice Target")
    log_event(token, "email_opened", "1.2.3.4", "Mozilla/5.0 ...")
    log_event(token, "credentials_submitted", "1.2.3.4", "Mozilla/5.0 ...",
              data='{"username": "alice", "password": "hunter2"}')
"""

import os
import sqlite3
import uuid
from datetime import datetime

# The database lives in the shared data/ directory at the project root.
# Resolve it relative to this file's location so the path works regardless
# of the current working directory when the module is imported.
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_BASE_DIR, "..", "..", "data", "phishing.db")
DB_PATH = os.path.normpath(DB_PATH)

VALID_EVENT_TYPES = {"email_opened", "link_clicked", "credentials_submitted", "chatbot_harvest"}


def _connect() -> sqlite3.Connection:
    """Return a connection with row_factory set for dict-like access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")   # allow concurrent readers
    return conn


def init_db() -> None:
    """Create all tables if they do not already exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS victims (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                email      TEXT    NOT NULL,
                name       TEXT    NOT NULL,
                token      TEXT    NOT NULL UNIQUE,
                created_at TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                victim_id   INTEGER NOT NULL REFERENCES victims(id),
                event_type  TEXT    NOT NULL,
                ip_address  TEXT,
                user_agent  TEXT,
                data        TEXT,
                timestamp   TEXT    NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_victims_token  ON victims(token);
            CREATE INDEX IF NOT EXISTS idx_events_victim  ON events(victim_id);
            CREATE INDEX IF NOT EXISTS idx_events_type    ON events(event_type);
            """
        )


def add_victim(email: str, name: str) -> str:
    """
    Insert a new victim record and return the unique tracking token.

    If a victim with the same email already exists the existing token is
    returned unchanged so re-running the generator is idempotent.
    """
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT token FROM victims WHERE email = ?", (email,)
        ).fetchone()
        if row:
            return row["token"]

        token = uuid.uuid4().hex
        now = datetime.utcnow().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO victims (email, name, token, created_at) VALUES (?, ?, ?, ?)",
            (email, name, token, now),
        )
        return token


def log_event(
    token: str,
    event_type: str,
    ip: str,
    user_agent: str,
    data: str = None,
) -> bool:
    """
    Append a tracking event for the victim identified by *token*.

    Returns True on success, False if the token does not match any victim.
    Raises ValueError for unrecognised event_type values.
    """
    if event_type not in VALID_EVENT_TYPES:
        raise ValueError(
            f"Unknown event_type '{event_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_EVENT_TYPES))}"
        )

    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM victims WHERE token = ?", (token,)
        ).fetchone()
        if not row:
            return False

        now = datetime.utcnow().isoformat(timespec="seconds")
        conn.execute(
            """
            INSERT INTO events (victim_id, event_type, ip_address, user_agent, data, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (row["id"], event_type, ip, user_agent, data, now),
        )
        return True


def get_all_victims():
    """Return all victims as a list of sqlite3.Row objects."""
    init_db()
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM victims ORDER BY created_at DESC"
        ).fetchall()


def get_events_for_victim(victim_id: int):
    """Return all events for a given victim_id, newest first."""
    init_db()
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM events WHERE victim_id = ? ORDER BY timestamp ASC",
            (victim_id,),
        ).fetchall()


def get_all_events():
    """Return every event joined with victim info, newest first."""
    init_db()
    with _connect() as conn:
        return conn.execute(
            """
            SELECT e.*, v.email, v.name, v.token
            FROM events e
            JOIN victims v ON v.id = e.victim_id
            ORDER BY e.timestamp DESC
            """
        ).fetchall()
