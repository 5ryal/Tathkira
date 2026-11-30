Repository: 5ryal/Tathkira (branch: main)

Goal:
Implement specs/flag_gaps/CHANGE-007.md.

Read first:
- RULES.md
- specs/flag_gaps/SPEC.md
- specs/flag_gaps/CHANGE-007.md

Files to change (only these):
- src/tathkira/agent/flag_gaps.py
- tests/test_flag_gaps.py

Constraints:
- Change only the validation behaviour described in CHANGE-007. Keep the prompt text, contract and dataclasses unchanged.
- Update existing tests that expected a ValueError for a single bad gap so they now expect that gap to be dropped.
- Tests use fake llm functions only. Expected values written by hand.
- No new dependencies.
- Do not modify anything in prompts/ or specs/.

Acceptance:
- All acceptance criteria in CHANGE-007 pass as tests.
- pytest passes with no failures, including existing tests.

Output:
List every changed file with one line on each. Flag any decision you made that is not in the change.