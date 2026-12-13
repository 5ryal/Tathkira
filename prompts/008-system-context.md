Goal:
Implement specs/system_context/SPEC.md.

Read first:
- RULES.md
- specs/system_context/SPEC.md
- the existing specs in specs/ for the modules you change

Files to change (only these):
- src/tathkira/storage/db.py
- src/tathkira/agent/draft.py
- src/tathkira/agent/flag_gaps.py
- src/tathkira/pipeline.py
- src/tathkira/web/app.py
- tests/test_storage.py, tests/test_draft.py, tests/test_flag_gaps.py,
  tests/test_pipeline.py, tests/test_web.py

Constraints:
- Follow the SPEC's contracts, prompt wording, validation rules and error messages exactly.
- All existing tests must keep passing. Only update existing tests whose expected output must include the new fields.
- Tests use fake llm functions and temporary databases only. Expected values written by hand.
- No new dependencies.
- Do not modify anything in prompts/, specs/ or src/tathkira/web/static/index.html.
- Run tests with: .venv\Scripts\python -m pytest
- Do NOT commit or push. Leave all changes uncommitted so I can review them.

Output:
List every changed file with one line on each, show the final pytest result, and flag any decision you made that is not in the SPEC.