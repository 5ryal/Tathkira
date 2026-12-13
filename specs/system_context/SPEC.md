# SPEC 008: System context (storage, pipeline, API)

## Goal
Let users save descriptions of the systems they build tickets for, choose one
per request, and have the LLM steps use it. Saved tickets record which system
and which context were used.

## Source files
- src/tathkira/storage/db.py
- src/tathkira/agent/draft.py
- src/tathkira/agent/flag_gaps.py
- src/tathkira/pipeline.py
- src/tathkira/web/app.py
- tests/test_storage.py, tests/test_draft.py, tests/test_flag_gaps.py,
  tests/test_pipeline.py, tests/test_web.py

## Storage
New table: systems (id, name, context, created_at, updated_at)
New columns on tickets: system_id (nullable), system_context (nullable)

init_db adds the new table and columns if they are missing. Existing
tickets keep working with system_id = NULL.

Functions:
- create_system(path, name, context) -> int
- update_system(path, system_id, name, context) -> None
  raises KeyError("system not found") if the id does not exist
- get_system(path, system_id) -> dict | None
- list_systems(path) -> list[dict], ordered by name A–Z
- save_ticket(..., system_id: int | None = None, system_context: str | None = None)
  existing calls without these arguments keep working
- list_tickets also returns system_id, system_context and system_name
  (the system's current name, or None)

Validation (in storage, so the rules are testable on their own):
- name: 1–100 characters after trimming spaces
- context: 1–3000 characters after trimming spaces
- otherwise raise ValueError("invalid system")

## LLM steps
- draft_ticket(normalised, llm, system_context: str | None = None)
- flag_gaps(normalised, ticket, llm, system_context: str | None = None)
- If system_context is None or blank, the prompt is exactly the same as today.
- Otherwise insert this block immediately before "Request:":
  - draft:  "Use this background on the system the ticket is for, so the
             ticket fits its features, terms and technology.
             System context: <context>\n"
  - flag gaps: "Do not flag phrases that this background on the system
             already explains. System context: <context>\n"
- The context is sent as written (not normalised).

## Pipeline
- run_pipeline(text, llm, system_context: str | None = None)
  passes system_context to both draft_ticket and flag_gaps

## API
- GET  /api/systems             → 200 list of systems
- POST /api/systems {name, context}       → 201 {"id"}
                                          → 400 {"detail": "invalid system"}
- PUT  /api/systems/{id} {name, context}  → 200 {"id"}
                                          → 400 {"detail": "invalid system"}
                                          → 404 {"detail": "system not found"}
- POST /api/draft {text, system_id?: int | null}
  → 404 {"detail": "system not found"} if system_id does not exist
  → response also includes "system_id" and "system_context" (null if none)
- POST /api/tickets accepts optional "system_id" and "system_context"
  → 404 {"detail": "system not found"} if system_id does not exist
  → stores both as sent
- GET /api/tickets includes system_id, system_name and system_context

## Acceptance criteria
- create_system then list_systems returns it; list is ordered by name
- Boundary: name of 100 characters accepted, 101 rejected;
  context of 3000 accepted, 3001 rejected; blank name or context rejected
- update_system with an unknown id raises KeyError("system not found")
- Migration: a database with the old tickets table (no system columns) is
  upgraded by init_db, and its existing ticket is listed with system_id None
- A ticket saved with a system returns system_id, system_context and the
  system's current name
- Draft and flag gaps prompts are unchanged when system_context is None or blank
- Draft and flag gaps prompts contain the exact context block when given
- run_pipeline passes the context to both LLM calls
- API: create, update, list systems; 400 and 404 cases; draft with an
  unknown system_id → 404; ticket saved with a system is listed with its name

## Constraints
- All existing tests keep passing (update only the ones whose expected
  output must now include the new fields)
- Tests use fake llm functions and temporary databases only
- Expected test values written by hand
- No new dependencies

## Non-goals
- Deleting systems, the page (prompt 009), storing multiple context versions