# Tathkira

Turns informal Arabic requests into structured developer tickets in English.
An LLM drafts the ticket and flags vague phrases; a human reviewer approves,
edits or rejects it. Nothing is saved until it is approved.

## How it works
0. System context (optional): choose a saved system; both LLM steps use its
   background so tickets fit that system's features, terms and technology
1. Normalise (rules): cleans the Arabic text
2. Draft (LLM): writes title, description and acceptance criteria
3. Flag gaps (LLM): marks phrases the ticket assumed or could not interpret
4. Human approval: the reviewer approves, edits or rejects
5. Save (rules): approved tickets are stored in SQLite with their system
   and a copy of the context used

## Setup
Requires Git and Python 3.12.

    git clone https://github.com/5ryal/Tathkira.git
    cd Tathkira
    python -m venv .venv
    .venv\Scripts\activate          (Windows)
    source .venv/bin/activate       (macOS/Linux)
    pip install -r requirements.txt

If Windows PowerShell blocks the activate script, run this once:

    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

Create a .env file in the project root (see .env.example):

    LLM_API_KEY=your-gemini-api-key
    LLM_MODEL=gemini-3.5-flash-lite

Get a free key at aistudio.google.com.

## Run
    uvicorn tathkira.web.app:app --app-dir src

Open http://127.0.0.1:8000

## Tests
    pytest

Tests use fake LLM functions and a temporary database; no API key needed.

## API
- GET /                   the web page
- GET /api/systems        saved systems, A–Z
- POST /api/systems       {"name", "context"} → 201 {"id"}; 400 if invalid
- PUT /api/systems/{id}   {"name", "context"} → 200; 400 if invalid,
                          404 if not found
- POST /api/draft         {"text", "system_id"?} → ticket, gaps, system_id,
                          system_context; 400 for invalid input or LLM reply,
                          404 if the system does not exist, 503 if the LLM fails
- POST /api/tickets       {"original", "ticket", "gaps", "edited",
                          "system_id"?, "system_context"?} → 201 {"id"};
                          400 if invalid, 404 if the system does not exist
- GET /api/tickets        saved tickets, newest first, with system name
                          and the context copy

## Project structure
- src/tathkira/agent/     normalise, draft, flag_gaps, llm
- src/tathkira/storage/   SQLite storage (tickets and systems)
- src/tathkira/web/       FastAPI app and page
- specs/                  one SPEC.md per feature
- prompts/                every prompt sent to the AI coding tools, in order
- RULES.md                rules the AI coding tools follow

## Known limitations
- Gemini's free tier is sometimes overloaded; requests can wait a long time
  because there is no timeout
- The LLM sometimes copies Arabic phrases incorrectly; such gaps are dropped
- Systems cannot be deleted yet
- No login; anyone with access to the page can approve tickets
- Saved tickets cannot be edited or deleted
- Free-tier data may be used by Google; use synthetic requests only