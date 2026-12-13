# SPEC 009: System context (page)

## Goal
Let users manage systems and choose one per request from the web page,
using the endpoints from SPEC 008.

## Source files
- src/tathkira/web/static/index.html
- tests/test_web.py

## Systems section (top of the page, id="systems-section")
- Lists saved systems from GET /api/systems (A–Z, as returned)
- Clicking a system loads it into the form for editing
- "New system" button (id="system-new") clears the form
- Form (id="system-form"):
  - Name input (id="system-name", maxlength 100)
  - Context textarea (id="system-context", maxlength 3000, dir="auto")
  - Save button (id="system-save"):
    - new system  → POST /api/systems
    - edit system → PUT /api/systems/{id}
  - Shows "Saved" on success; errors shown in red
- After saving, the list and the dropdown refresh

## Request section
- Dropdown (id="system-select") above the request box:
  - First option "No system" (value empty)
  - Then all systems A–Z
- Generate sends {"text", "system_id"}; system_id is null for "No system"
- The selection is not remembered after a page reload

## Review section
- Shows "System: <name>" (id="review-system"), or "System: none"
- Approve sends back system_id and system_context exactly as returned
  by /api/draft (null when there is no system, never "")

## Approved tickets section
- Each ticket shows its system name, or "No system"
- A collapsible "Show context" (<details>) shows the saved system_context,
  only when it is not null

## Safety
- Build all text with textContent / createElement, never innerHTML

## Acceptance criteria
- GET / returns 200 HTML containing the ids: systems-section, system-form,
  system-name, system-context, system-save, system-new, system-select,
  review-system
- All existing tests keep passing
- Behaviour is checked manually (no JavaScript test framework)

## Non-goals
- Deleting systems, remembering the selection, any backend change