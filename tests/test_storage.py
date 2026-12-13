"""Tests for the SQLite storage step (specs/storage_pipeline/SPEC.md)."""

import sqlite3
from datetime import datetime, timedelta

import pytest

from tathkira.agent.draft import Ticket
from tathkira.agent.flag_gaps import Gap
from tathkira.storage.db import (
    create_system,
    get_system,
    init_db,
    list_systems,
    list_tickets,
    save_ticket,
    update_system,
)

ORIGINAL = "  ابي  أسترجع كلمةُ السر بسرعة  "

TICKET = Ticket(
    title="Restore the expired password reset link",
    description="Users cannot reset their password. The link should stay valid longer.",
    acceptance_criteria=[
        "The reset link stays valid for 30 minutes.",
        "An expired link shows a clear error message.",
    ],
)

GAPS = [
    Gap(
        kind="assumed",
        source_phrase="بسرعة",
        requirement="The reset link stays valid for 30 minutes.",
        note="Treated as a 30 minute link lifetime.",
    )
]


def test_empty_database_returns_empty_list(tmp_path) -> None:
    """A freshly initialised database has no tickets."""
    path = str(tmp_path / "tickets.db")

    init_db(path)

    assert list_tickets(path) == []


def test_init_db_is_idempotent(tmp_path) -> None:
    """Calling init_db twice keeps the table and its rows."""
    path = str(tmp_path / "tickets.db")

    init_db(path)
    save_ticket(path, ORIGINAL, TICKET, GAPS, False)
    init_db(path)

    assert len(list_tickets(path)) == 1


def test_save_ticket_returns_increasing_ids(tmp_path) -> None:
    """Each saved ticket gets the next id."""
    path = str(tmp_path / "tickets.db")

    first = save_ticket(path, ORIGINAL, TICKET, GAPS, False)
    second = save_ticket(path, ORIGINAL, TICKET, GAPS, False)

    assert (first, second) == (1, 2)


def test_saved_ticket_round_trips(tmp_path) -> None:
    """Every stored field comes back with the same value."""
    path = str(tmp_path / "tickets.db")

    save_ticket(path, ORIGINAL, TICKET, GAPS, False)
    rows = list_tickets(path)

    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == 1
    assert row["original"] == "  ابي  أسترجع كلمةُ السر بسرعة  "
    assert row["title"] == "Restore the expired password reset link"
    assert row["description"] == (
        "Users cannot reset their password. The link should stay valid longer."
    )
    assert row["acceptance_criteria"] == [
        "The reset link stays valid for 30 minutes.",
        "An expired link shows a clear error message.",
    ]
    assert row["edited"] is False


def test_created_at_is_utc_iso(tmp_path) -> None:
    """created_at is an ISO 8601 string in UTC."""
    path = str(tmp_path / "tickets.db")

    save_ticket(path, ORIGINAL, TICKET, GAPS, False)
    created_at = list_tickets(path)[0]["created_at"]

    parsed = datetime.fromisoformat(created_at)
    assert parsed.utcoffset() == timedelta(0)


def test_gaps_round_trip_as_list_of_dicts(tmp_path) -> None:
    """Gaps come back as plain dicts with the same values."""
    path = str(tmp_path / "tickets.db")

    save_ticket(path, ORIGINAL, TICKET, GAPS, False)

    assert list_tickets(path)[0]["gaps"] == [
        {
            "kind": "assumed",
            "source_phrase": "بسرعة",
            "requirement": "The reset link stays valid for 30 minutes.",
            "note": "Treated as a 30 minute link lifetime.",
        }
    ]


def test_arabic_is_stored_unescaped(tmp_path) -> None:
    """Arabic text is written as UTF-8 JSON, not as \\u escapes."""
    path = str(tmp_path / "tickets.db")
    arabic_ticket = Ticket(
        title="استرجاع كلمة السر",
        description="يبقى الرابط صالحا 30 دقيقة.",
        acceptance_criteria=[
            "يبقى الرابط صالحا 30 دقيقة.",
            "تظهر رسالة خطأ واضحة.",
        ],
    )

    save_ticket(path, ORIGINAL, arabic_ticket, GAPS, False)

    with sqlite3.connect(path) as conn:
        criteria_text, gaps_text = conn.execute(
            "SELECT acceptance_criteria, gaps FROM tickets"
        ).fetchone()

    assert "\\u" not in criteria_text
    assert "يبقى الرابط صالحا 30 دقيقة." in criteria_text
    assert "\\u" not in gaps_text
    assert "بسرعة" in gaps_text


def test_edited_flag_true_is_returned(tmp_path) -> None:
    """A ticket saved as edited comes back with edited set to True."""
    path = str(tmp_path / "tickets.db")

    save_ticket(path, ORIGINAL, TICKET, GAPS, True)

    assert list_tickets(path)[0]["edited"] is True


def test_newest_ticket_comes_first(tmp_path) -> None:
    """Two saved tickets are listed newest first."""
    path = str(tmp_path / "tickets.db")
    older = Ticket(
        title="Older ticket",
        description="Saved first.",
        acceptance_criteria=["A.", "B."],
    )
    newer = Ticket(
        title="Newer ticket",
        description="Saved second.",
        acceptance_criteria=["C.", "D."],
    )

    save_ticket(path, "ابي تقرير", older, [], False)
    save_ticket(path, "ابي تقرير اسبوعي", newer, [], False)

    assert [row["title"] for row in list_tickets(path)] == ["Newer ticket", "Older ticket"]


def test_init_db_in_missing_folder_raises(tmp_path) -> None:
    """A path inside a folder that does not exist fails loudly."""
    path = str(tmp_path / "missing" / "tickets.db")

    with pytest.raises(sqlite3.OperationalError):
        init_db(path)


# --- Systems (specs/system_context/SPEC.md) --------------------------------

OLD_TICKETS_SCHEMA = """
CREATE TABLE tickets (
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


def test_create_system_then_list_returns_it(tmp_path) -> None:
    """A created system is listed with its id, name and context."""
    path = str(tmp_path / "tickets.db")

    system_id = create_system(path, "نظام الحجوزات", "تطبيق Django لحجز المواعيد.")
    systems = list_systems(path)

    assert system_id == 1
    assert len(systems) == 1
    assert systems[0]["id"] == 1
    assert systems[0]["name"] == "نظام الحجوزات"
    assert systems[0]["context"] == "تطبيق Django لحجز المواعيد."


def test_system_timestamps_are_utc_iso(tmp_path) -> None:
    """created_at and updated_at are ISO 8601 strings in UTC."""
    path = str(tmp_path / "tickets.db")

    create_system(path, "Billing", "Invoices in Stripe.")
    system = list_systems(path)[0]

    assert datetime.fromisoformat(system["created_at"]).utcoffset() == timedelta(0)
    assert datetime.fromisoformat(system["updated_at"]).utcoffset() == timedelta(0)


def test_list_systems_is_ordered_by_name(tmp_path) -> None:
    """Systems are listed A-Z by name, not by creation order."""
    path = str(tmp_path / "tickets.db")

    create_system(path, "Payroll", "Monthly salaries.")
    create_system(path, "Auth", "Login and sessions.")
    create_system(path, "Mobile app", "Flutter client.")

    assert [s["name"] for s in list_systems(path)] == ["Auth", "Mobile app", "Payroll"]


def test_list_systems_empty_database(tmp_path) -> None:
    """A fresh database has no systems."""
    assert list_systems(str(tmp_path / "tickets.db")) == []


def test_name_and_context_are_trimmed(tmp_path) -> None:
    """Spaces around the name and context are not stored."""
    path = str(tmp_path / "tickets.db")

    system_id = create_system(path, "  Auth  ", "  Login and sessions.  ")

    system = get_system(path, system_id)
    assert system is not None
    assert (system["name"], system["context"]) == ("Auth", "Login and sessions.")


def test_name_of_100_characters_is_accepted(tmp_path) -> None:
    """The longest allowed name is saved."""
    path = str(tmp_path / "tickets.db")

    create_system(path, "ن" * 100, "Context.")

    assert list_systems(path)[0]["name"] == "ن" * 100


def test_name_of_101_characters_is_rejected(tmp_path) -> None:
    """A name one character over the limit is rejected."""
    path = str(tmp_path / "tickets.db")

    with pytest.raises(ValueError) as excinfo:
        create_system(path, "ن" * 101, "Context.")

    assert str(excinfo.value) == "invalid system"
    assert list_systems(path) == []


def test_context_of_3000_characters_is_accepted(tmp_path) -> None:
    """The longest allowed context is saved."""
    path = str(tmp_path / "tickets.db")

    create_system(path, "Auth", "س" * 3000)

    assert list_systems(path)[0]["context"] == "س" * 3000


def test_context_of_3001_characters_is_rejected(tmp_path) -> None:
    """A context one character over the limit is rejected."""
    path = str(tmp_path / "tickets.db")

    with pytest.raises(ValueError) as excinfo:
        create_system(path, "Auth", "س" * 3001)

    assert str(excinfo.value) == "invalid system"


def test_padded_name_within_limit_is_accepted(tmp_path) -> None:
    """Length is measured after trimming, so padding does not count."""
    path = str(tmp_path / "tickets.db")

    create_system(path, "   " + "a" * 100 + "   ", "Context.")

    assert list_systems(path)[0]["name"] == "a" * 100


@pytest.mark.parametrize(
    ("name", "context"),
    [("", "Context."), ("   ", "Context."), ("Auth", ""), ("Auth", " \n ")],
)
def test_blank_name_or_context_is_rejected(tmp_path, name: str, context: str) -> None:
    """A blank name or context is rejected."""
    path = str(tmp_path / "tickets.db")

    with pytest.raises(ValueError) as excinfo:
        create_system(path, name, context)

    assert str(excinfo.value) == "invalid system"


def test_update_system_changes_name_and_context(tmp_path) -> None:
    """update_system replaces the name and context."""
    path = str(tmp_path / "tickets.db")
    system_id = create_system(path, "Auth", "Login.")

    update_system(path, system_id, "Identity", "Login and SSO.")

    system = get_system(path, system_id)
    assert system is not None
    assert (system["name"], system["context"]) == ("Identity", "Login and SSO.")


def test_update_system_unknown_id_raises(tmp_path) -> None:
    """Updating an id that does not exist raises KeyError."""
    path = str(tmp_path / "tickets.db")

    with pytest.raises(KeyError) as excinfo:
        update_system(path, 99, "Auth", "Login.")

    assert excinfo.value.args == ("system not found",)


def test_update_system_invalid_values_raise(tmp_path) -> None:
    """Updating with a blank name is rejected and the system is unchanged."""
    path = str(tmp_path / "tickets.db")
    system_id = create_system(path, "Auth", "Login.")

    with pytest.raises(ValueError) as excinfo:
        update_system(path, system_id, "  ", "Login.")

    assert str(excinfo.value) == "invalid system"
    system = get_system(path, system_id)
    assert system is not None
    assert system["name"] == "Auth"


def test_get_system_unknown_id_returns_none(tmp_path) -> None:
    """get_system returns None for an id that does not exist."""
    assert get_system(str(tmp_path / "tickets.db"), 1) is None


def test_ticket_without_system_has_null_system_fields(tmp_path) -> None:
    """Existing save_ticket calls store no system."""
    path = str(tmp_path / "tickets.db")

    save_ticket(path, ORIGINAL, TICKET, GAPS, False)
    row = list_tickets(path)[0]

    assert row["system_id"] is None
    assert row["system_context"] is None
    assert row["system_name"] is None


def test_ticket_with_system_returns_system_fields(tmp_path) -> None:
    """A ticket saved with a system returns its id, context and name."""
    path = str(tmp_path / "tickets.db")
    system_id = create_system(path, "Auth", "Login and sessions.")

    save_ticket(
        path, ORIGINAL, TICKET, GAPS, False,
        system_id=system_id, system_context="Login and sessions.",
    )
    row = list_tickets(path)[0]

    assert row["system_id"] == 1
    assert row["system_context"] == "Login and sessions."
    assert row["system_name"] == "Auth"


def test_ticket_shows_system_current_name_and_stored_context(tmp_path) -> None:
    """After a rename, the ticket shows the new name but keeps its saved context."""
    path = str(tmp_path / "tickets.db")
    system_id = create_system(path, "Auth", "Login.")
    save_ticket(path, ORIGINAL, TICKET, GAPS, False, system_id=system_id, system_context="Login.")

    update_system(path, system_id, "Identity", "Login and SSO.")
    row = list_tickets(path)[0]

    assert row["system_name"] == "Identity"
    assert row["system_context"] == "Login."


def test_init_db_upgrades_old_tickets_table(tmp_path) -> None:
    """An old database without system columns is upgraded and keeps its ticket."""
    path = str(tmp_path / "tickets.db")
    with sqlite3.connect(path) as conn:
        conn.execute(OLD_TICKETS_SCHEMA)
        conn.execute(
            "INSERT INTO tickets (created_at, original, title, description, "
            "acceptance_criteria, gaps, edited) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "2026-01-01T00:00:00+00:00",
                "ابي تقرير",
                "Weekly report",
                "Send a weekly report.",
                '["A.", "B."]',
                "[]",
                0,
            ),
        )
    conn.close()

    init_db(path)
    rows = list_tickets(path)

    assert len(rows) == 1
    assert rows[0]["title"] == "Weekly report"
    assert rows[0]["system_id"] is None
    assert rows[0]["system_context"] is None
    assert rows[0]["system_name"] is None
    assert list_systems(path) == []
