Goal:
Implement specs/seed_systems/SPEC.md.

Read first:
- RULES.md
- specs/seed_systems/SPEC.md
- specs/system_context/SPEC.md
- src/tathkira/storage/db.py
- src/tathkira/web/app.py

Files to change (only these):
- src/tathkira/storage/seed.py (new)
- src/tathkira/web/app.py (startup only)
- tests/test_seed.py (new)
- tests/test_web.py (startup test only)

Constraints:
- Follow the SPEC's contract, error message and rules exactly.
- Reuse create_system and the existing validation from db.py.
- Do not change seed/systems.json, prompts/ or specs/.
- Tests use temporary databases and temporary seed files only.
- No new dependencies.
- Run tests with: .venv\Scripts\python -m pytest
- Do NOT commit or push. Leave all changes uncommitted so I can review them.

Output:
List every changed file with one line on each, show the final pytest result, and flag any decision you made that is not in the SPEC.