"""Tests for seeding demo systems (specs/seed_systems/SPEC.md)."""

import json

import pytest

from tathkira.storage.db import create_system, list_systems
from tathkira.storage.seed import seed_systems


def _write_seed(tmp_path, entries) -> str:
    """Write entries as a temporary seed file and return its path."""
    path = tmp_path / "systems.json"
    path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return str(path)


def _names_and_contexts(db_path: str) -> list[tuple[str, str]]:
    """Return (name, context) for every system in the database."""
    return [(s["name"], s["context"]) for s in list_systems(db_path)]


def test_empty_database_gets_one_seed_system(tmp_path) -> None:
    """One seed entry in an empty database creates one system."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(tmp_path, [{"name": "Mashtal", "context": "Plant shop app."}])

    assert seed_systems(db, seed) == 1
    assert _names_and_contexts(db) == [("Mashtal", "Plant shop app.")]


def test_seeding_twice_does_not_duplicate(tmp_path) -> None:
    """The second run creates nothing and returns 0."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(tmp_path, [{"name": "Mashtal", "context": "Plant shop app."}])

    assert seed_systems(db, seed) == 1
    assert seed_systems(db, seed) == 0
    assert _names_and_contexts(db) == [("Mashtal", "Plant shop app.")]


def test_existing_name_in_different_case_is_not_duplicated(tmp_path) -> None:
    """An existing "mashtal" blocks seeding "Mashtal"."""
    db = str(tmp_path / "t.db")
    create_system(db, "mashtal", "Old context.")
    seed = _write_seed(tmp_path, [{"name": "  Mashtal ", "context": "Plant shop app."}])

    assert seed_systems(db, seed) == 0
    assert _names_and_contexts(db) == [("mashtal", "Old context.")]


def test_edited_system_keeps_its_context(tmp_path) -> None:
    """A user-edited Mashtal is not overwritten by the seed context."""
    db = str(tmp_path / "t.db")
    create_system(db, "Mashtal", "Edited by the user.")
    seed = _write_seed(tmp_path, [{"name": "Mashtal", "context": "Plant shop app."}])

    assert seed_systems(db, seed) == 0
    assert _names_and_contexts(db) == [("Mashtal", "Edited by the user.")]


def test_only_missing_systems_are_created(tmp_path) -> None:
    """Seeding with one existing and one new name creates only the new one."""
    db = str(tmp_path / "t.db")
    create_system(db, "Mashtal", "Edited.")
    seed = _write_seed(
        tmp_path,
        [{"name": "Mashtal", "context": "Plant shop app."}, {"name": "Auth", "context": "Login."}],
    )

    assert seed_systems(db, seed) == 1
    assert _names_and_contexts(db) == [("Auth", "Login."), ("Mashtal", "Edited.")]


def test_missing_seed_file_returns_zero(tmp_path) -> None:
    """A seed path that does not exist creates nothing and raises nothing."""
    db = str(tmp_path / "t.db")

    assert seed_systems(db, str(tmp_path / "missing.json")) == 0
    assert list_systems(db) == []


def test_arabic_seed_entry_is_stored_as_utf8(tmp_path) -> None:
    """Arabic names and contexts survive seeding unchanged."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(tmp_path, [{"name": "مشتل", "context": "تطبيق لبيع النباتات."}])

    assert seed_systems(db, seed) == 1
    assert _names_and_contexts(db) == [("مشتل", "تطبيق لبيع النباتات.")]


def test_context_of_3000_characters_is_accepted(tmp_path) -> None:
    """Boundary: a 3000-character context is seeded."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(tmp_path, [{"name": "Mashtal", "context": "س" * 3000}])

    assert seed_systems(db, seed) == 1


def test_context_of_3001_characters_creates_nothing(tmp_path) -> None:
    """Boundary: a 3001-character context fails the whole file, even after a valid entry."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(
        tmp_path,
        [{"name": "Auth", "context": "Login."}, {"name": "Mashtal", "context": "س" * 3001}],
    )

    with pytest.raises(ValueError, match="^invalid seed file$"):
        seed_systems(db, seed)
    assert list_systems(db) == []


def test_invalid_json_raises(tmp_path) -> None:
    """A seed file that is not JSON raises ValueError("invalid seed file")."""
    db = str(tmp_path / "t.db")
    path = tmp_path / "systems.json"
    path.write_text('[{"name": "Mashtal",', encoding="utf-8")

    with pytest.raises(ValueError, match="^invalid seed file$"):
        seed_systems(db, str(path))
    assert list_systems(db) == []


@pytest.mark.parametrize(
    "entries",
    [
        {"name": "Mashtal", "context": "Plant shop app."},
        [{"name": "Mashtal"}],
        [{"context": "Plant shop app."}],
        ["Mashtal"],
        [{"name": "   ", "context": "Plant shop app."}],
        [{"name": "Mashtal", "context": 42}],
    ],
)
def test_invalid_seed_shapes_raise(tmp_path, entries) -> None:
    """Not a list, a missing field or an entry breaking the system rules → ValueError."""
    db = str(tmp_path / "t.db")
    seed = _write_seed(tmp_path, entries)

    with pytest.raises(ValueError, match="^invalid seed file$"):
        seed_systems(db, seed)
    assert list_systems(db) == []
