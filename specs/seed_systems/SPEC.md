# SPEC 010: Seed demo systems on startup

## Goal
Make sure demo systems exist whenever the app starts, so they come back
after the hosting platform wipes the database.

## Source files
- src/tathkira/storage/seed.py (new)
- src/tathkira/web/app.py (startup only)
- tests/test_seed.py (new)
- tests/test_web.py (startup test only)
- seed/systems.json (already written; do not change)

## Seed file
- Location: seed/systems.json in the project root, resolved relative to
  the project, not the current working directory
- Format: a JSON list of {"name": str, "context": str}

## Contract
- seed_systems(db_path: str, seed_path: str) -> int
  Returns the number of systems created
- For each entry: create it with create_system only if no system with the
  same name exists (name compared after trimming, ignoring upper/lower case)
- Never update or delete existing systems
- Missing seed file → nothing created, returns 0, no error
- Invalid JSON, not a list, an entry missing name/context, or an entry that
  breaks the system rules → ValueError("invalid seed file"), nothing created
- Validate every entry before creating any

## Startup
- After init_db, the app calls seed_systems with the project's
  seed/systems.json
- The seed path is a FastAPI dependency (get_seed_path) so tests can
  replace it, like get_db_path

## Acceptance criteria
- Empty database + one seed entry → 1 system created, returns 1
- Running seed_systems twice → still 1 system, second call returns 0
- An existing system named "mashtal" (different case) → not duplicated
- An edited Mashtal (same name, new context) → context unchanged after seeding
- Missing seed file → returns 0, no error
- Boundary: seed entry with a 3001-character context → ValueError, nothing created
- Failure path: invalid JSON → ValueError("invalid seed file")
- App startup with a temporary database and a temporary seed file → the
  seed system is listed by GET /api/systems
- All existing tests keep passing

## Constraints
- Tests use temporary databases and temporary seed files only
- Expected values written by hand
- No new dependencies

## Non-goals
- Seeding tickets, updating systems from the seed file, an on/off switch