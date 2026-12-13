"""SQLite storage for approved tickets and saved systems."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from tathkira.agent.draft import Ticket
from tathkira.agent.flag_gaps import Gap

DEFAULT_PATH = "tathkira.db"

MAX_SYSTEM_NAME = 100
MAX_SYSTEM_CONTEXT = 3000

_INVALID_SYSTEM = "invalid system"
_SYSTEM_NOT_FOUND = "system not found"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    original TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    acceptance_criteria TEXT NOT NULL,
    gaps TEXT NOT NULL,
    edited INTEGER NOT NULL
)
"""

_SYSTEMS_SCHEMA = """
CREATE TABLE IF NOT EXISTS systems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    context TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

_TICKET_SYSTEM_COLUMNS = {
    "system_id": "INTEGER",
    "system_context": "TEXT",
}


def init_db(path: str = DEFAULT_PATH) -> None:
    """Create the tables and add any missing ticket columns."""
    with closing(_connect(path)) as conn, conn:
        conn.execute(_SCHEMA)
        conn.execute(_SYSTEMS_SCHEMA)
        _add_missing_ticket_columns(conn)


def save_ticket(
    path: str,
    original: str,
    ticket: Ticket,
    gaps: list[Gap],
    edited: bool,
    system_id: int | None = None,
    system_context: str | None = None,
) -> int:
    """Save one approved ticket and return its id."""
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        cursor = conn.execute(
            "INSERT INTO tickets "
            "(created_at, original, title, description, acceptance_criteria, gaps, edited, "
            "system_id, system_context) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                _utc_now(),
                original,
                ticket.title,
                ticket.description,
                _dump(ticket.acceptance_criteria),
                _dump([asdict(gap) for gap in gaps]),
                int(edited),
                system_id,
                system_context,
            ),
        )
        return int(cursor.lastrowid or 0)


def list_tickets(path: str) -> list[dict]:
    """Return all saved tickets, newest first, with their system's current name."""
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        rows = conn.execute(
            "SELECT tickets.*, systems.name AS system_name FROM tickets "
            "LEFT JOIN systems ON systems.id = tickets.system_id "
            "ORDER BY tickets.created_at DESC, tickets.id DESC"
        ).fetchall()
    return [_row_to_ticket(row) for row in rows]


def create_system(path: str, name: str, context: str) -> int:
    """Validate and save a new system, returning its id."""
    clean_name, clean_context = _validate_system(name, context)
    init_db(path)
    now = _utc_now()
    with closing(_connect(path)) as conn, conn:
        cursor = conn.execute(
            "INSERT INTO systems (name, context, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (clean_name, clean_context, now, now),
        )
        return int(cursor.lastrowid or 0)


def update_system(path: str, system_id: int, name: str, context: str) -> None:
    """Validate and replace a system's name and context."""
    clean_name, clean_context = _validate_system(name, context)
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        cursor = conn.execute(
            "UPDATE systems SET name = ?, context = ?, updated_at = ? WHERE id = ?",
            (clean_name, clean_context, _utc_now(), system_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(_SYSTEM_NOT_FOUND)


def get_system(path: str, system_id: int) -> dict | None:
    """Return one system as a dict, or None if the id does not exist."""
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        row = conn.execute("SELECT * FROM systems WHERE id = ?", (system_id,)).fetchone()
    return _row_to_system(row) if row is not None else None


def list_systems(path: str) -> list[dict]:
    """Return all systems ordered by name A-Z."""
    init_db(path)
    with closing(_connect(path)) as conn, conn:
        rows = conn.execute("SELECT * FROM systems ORDER BY name COLLATE NOCASE ASC, id ASC").fetchall()
    return [_row_to_system(row) for row in rows]


def _validate_system(name: Any, context: Any) -> tuple[str, str]:
    """Return the trimmed name and context, or raise ValueError if out of bounds."""
    if not isinstance(name, str) or not isinstance(context, str):
        raise ValueError(_INVALID_SYSTEM)
    clean_name = name.strip()
    clean_context = context.strip()
    if not 1 <= len(clean_name) <= MAX_SYSTEM_NAME:
        raise ValueError(_INVALID_SYSTEM)
    if not 1 <= len(clean_context) <= MAX_SYSTEM_CONTEXT:
        raise ValueError(_INVALID_SYSTEM)
    return clean_name, clean_context


def _add_missing_ticket_columns(conn: sqlite3.Connection) -> None:
    """Add the system columns to an older tickets table that lacks them."""
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(tickets)")}
    for column, column_type in _TICKET_SYSTEM_COLUMNS.items():
        if column not in existing:
            conn.execute(f"ALTER TABLE tickets ADD COLUMN {column} {column_type}")


def _connect(path: str) -> sqlite3.Connection:
    """Open a connection that returns rows by column name."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _utc_now() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _dump(value: Any) -> str:
    """Serialise a value as JSON text with Arabic left unescaped."""
    return json.dumps(value, ensure_ascii=False)


def _row_to_ticket(row: sqlite3.Row) -> dict:
    """Turn a database row into a ticket dict with parsed JSON fields."""
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "original": row["original"],
        "title": row["title"],
        "description": row["description"],
        "acceptance_criteria": json.loads(row["acceptance_criteria"]),
        "gaps": json.loads(row["gaps"]),
        "edited": bool(row["edited"]),
        "system_id": row["system_id"],
        "system_context": row["system_context"],
        "system_name": row["system_name"],
    }


def _row_to_system(row: sqlite3.Row) -> dict:
    """Turn a database row into a system dict."""
    return {
        "id": row["id"],
        "name": row["name"],
        "context": row["context"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
