Goal:
Implement specs/system_context_page/SPEC.md.

Read first:
- RULES.md
- specs/system_context_page/SPEC.md
- specs/system_context/SPEC.md (the endpoints this page uses)
- src/tathkira/web/static/index.html
- src/tathkira/web/app.py

Files to change (only these):
- src/tathkira/web/static/index.html
- tests/test_web.py

Constraints:
- Follow the SPEC's element ids, behaviour and endpoint usage exactly.
- On Approve, send system_id and system_context exactly as /api/draft returned them (null when there is no system, never "").
- Use textContent / createElement, never innerHTML.
- Plain HTML and JavaScript only. No frameworks, no new dependencies.
- Do not change any backend code, prompts/ or specs/.
- Run tests with: .venv\Scripts\python -m pytest
- Do NOT commit or push. Leave all changes uncommitted so I can review them.

Output:
List every changed file with one line on each, show the final pytest result, and flag any decision you made that is not in the SPEC.