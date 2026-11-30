# Tathkira

Turns informal Arabic requests into structured developer tickets in English.
An LLM drafts the ticket and flags vague phrases; a human reviewer approves,
edits or rejects it. Nothing is saved until it is approved.

## How it works
1. Normalise (rules): cleans the Arabic text
2. Draft (LLM): writes title, description and acceptance criteria
3. Flag gaps (LLM): marks phrases the ticket assumed or could not interpret
4. Human approval: the reviewer approves, edits or rejects
5. Save (rules): approved tickets are stored in SQLite

## Setup
Requires Git and Python 3.12.

    git clone https://github.com/5ryal/Tathkira.git
    cd Tathkira
    python -m venv .venv
    .venv\Scripts\activate          (Windows)
    source .venv/bin/activate       (macOS/Linux)
    pip install -r requirements.txt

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
- GET /                 the web page
- POST /api/draft       {"text": str} → ticket and gaps
                        400 for invalid input or LLM reply, 503 if the LLM fails
- POST /api/tickets     {"original", "ticket", "gaps", "edited"} → 201 {"id"}
- GET /api/tickets      saved tickets, newest first

## Project structure
- src/tathkira/agent/   normalise, draft, flag_gaps, llm
- src/tathkira/storage/ SQLite storage
- src/tathkira/web/     FastAPI app and page
- specs/                one SPEC.md per feature
- prompts/              every prompt sent to the AI coding tool, in order
- RULES.md              rules the AI coding tool follows

## Known limitations
- Gemini's free tier is sometimes overloaded; requests can wait a long time
  because there is no timeout
- The LLM sometimes copies Arabic phrases incorrectly; such gaps are dropped
- No login; anyone with access to the page can approve tickets
- Saved tickets cannot be edited or deleted
- Free-tier data may be used by Google; use synthetic requests only