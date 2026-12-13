"""Seed demo systems from a JSON file without touching existing ones."""

import json
from pathlib import Path
from typing import Any

from tathkira.storage.db import _validate_system, create_system, list_systems

_INVALID_SEED = "invalid seed file"


def seed_systems(db_path: str, seed_path: str) -> int:
    """Create each seed system whose name is not taken and return how many were created."""
    entries = _load_seed_entries(seed_path)
    taken = {_name_key(system["name"]) for system in list_systems(db_path)}
    created = 0
    for name, context in entries:
        key = _name_key(name)
        if key in taken:
            continue
        create_system(db_path, name, context)
        taken.add(key)
        created += 1
    return created


def _load_seed_entries(seed_path: str) -> list[tuple[str, str]]:
    """Read and validate every seed entry; [] if the file is missing, ValueError if invalid."""
    path = Path(seed_path)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(_INVALID_SEED) from exc
    if not isinstance(data, list):
        raise ValueError(_INVALID_SEED)
    return [_validate_entry(entry) for entry in data]


def _validate_entry(entry: Any) -> tuple[str, str]:
    """Return one entry's trimmed name and context, or raise ValueError("invalid seed file")."""
    if not isinstance(entry, dict) or "name" not in entry or "context" not in entry:
        raise ValueError(_INVALID_SEED)
    try:
        return _validate_system(entry["name"], entry["context"])
    except ValueError as exc:
        raise ValueError(_INVALID_SEED) from exc


def _name_key(name: str) -> str:
    """Return the form used to compare system names: trimmed, case ignored."""
    return name.strip().casefold()
