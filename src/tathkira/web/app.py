"""FastAPI application for the ticket review page."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Callable

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from tathkira.agent.draft import Ticket
from tathkira.agent.flag_gaps import Gap
from tathkira.agent.llm import call_gemini
from tathkira.pipeline import PipelineResult, run_pipeline
from tathkira.storage.db import (
    DEFAULT_PATH,
    create_system,
    get_system,
    init_db,
    list_systems,
    list_tickets,
    save_ticket,
    update_system,
)
from tathkira.storage.seed import seed_systems

_STATIC_DIR = Path(__file__).parent / "static"
_SEED_PATH = Path(__file__).resolve().parents[3] / "seed" / "systems.json"
_INVALID_TICKET = "invalid ticket"
_LLM_UNAVAILABLE = "LLM unavailable, try again"
_INVALID_SYSTEM = "invalid system"
_SYSTEM_NOT_FOUND = "system not found"


class DraftRequest(BaseModel):
    """Request body for the draft endpoint."""

    text: str
    system_id: int | None = None


class SystemBody(BaseModel):
    """Request body for creating or updating a system."""

    name: str
    context: str


class TicketBody(BaseModel):
    """Ticket fields sent by the page."""

    title: str
    description: str
    acceptance_criteria: list[str]


class GapBody(BaseModel):
    """Gap fields sent by the page."""

    kind: str
    source_phrase: str
    requirement: str
    note: str


class SaveRequest(BaseModel):
    """Request body for saving an approved ticket."""

    original: str
    ticket: TicketBody
    gaps: list[GapBody]
    edited: bool
    system_id: int | None = None
    system_context: str | None = None


def get_llm() -> Callable[[str], str]:
    """Return the llm function used by the draft step."""
    return call_gemini


def get_db_path() -> str:
    """Return the SQLite database path."""
    return DEFAULT_PATH


def get_seed_path() -> str:
    """Return the path of the project's seed/systems.json."""
    return str(_SEED_PATH)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Create the tables and seed the demo systems when the app starts."""
    overrides = application.dependency_overrides
    db_path = overrides.get(get_db_path, get_db_path)()
    init_db(db_path)
    seed_systems(db_path, overrides.get(get_seed_path, get_seed_path)())
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/")
def read_index() -> FileResponse:
    """Serve the review page."""
    return FileResponse(_STATIC_DIR / "index.html")


@app.get("/api/systems")
def read_systems(db_path: str = Depends(get_db_path)) -> list[dict]:
    """Return all saved systems ordered by name."""
    return list_systems(db_path)


@app.post("/api/systems", status_code=201)
def add_system(body: SystemBody, db_path: str = Depends(get_db_path)) -> dict:
    """Save a new system and return its id."""
    try:
        system_id = create_system(db_path, body.name, body.context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=_INVALID_SYSTEM) from exc
    return {"id": system_id}


@app.put("/api/systems/{system_id}")
def edit_system(system_id: int, body: SystemBody, db_path: str = Depends(get_db_path)) -> dict:
    """Update a system's name and context and return its id."""
    try:
        update_system(db_path, system_id, body.name, body.context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=_INVALID_SYSTEM) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=_SYSTEM_NOT_FOUND) from exc
    return {"id": system_id}


@app.post("/api/draft")
def create_draft(
    body: DraftRequest,
    llm: Callable[[str], str] = Depends(get_llm),
    db_path: str = Depends(get_db_path),
) -> dict:
    """Run the pipeline on a request and return the draft with its gaps."""
    system_context = _lookup_system_context(db_path, body.system_id)
    try:
        result = run_pipeline(body.text, llm, system_context)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=_LLM_UNAVAILABLE) from exc
    return _draft_payload(result, body.system_id, system_context)


@app.post("/api/tickets", status_code=201)
def create_ticket(body: SaveRequest, db_path: str = Depends(get_db_path)) -> dict:
    """Save one approved ticket and return its id."""
    ticket = Ticket(
        title=body.ticket.title,
        description=body.ticket.description,
        acceptance_criteria=list(body.ticket.acceptance_criteria),
    )
    if not ticket.title.strip() or not ticket.description.strip():
        raise HTTPException(status_code=400, detail=_INVALID_TICKET)
    if not ticket.acceptance_criteria:
        raise HTTPException(status_code=400, detail=_INVALID_TICKET)

    if body.system_id is None and body.system_context is not None:
        raise HTTPException(status_code=400, detail=_INVALID_TICKET)
    if body.system_id is not None and get_system(db_path, body.system_id) is None:
        raise HTTPException(status_code=404, detail=_SYSTEM_NOT_FOUND)

    gaps = [Gap(**gap.model_dump()) for gap in body.gaps]
    ticket_id = save_ticket(
        db_path,
        body.original,
        ticket,
        gaps,
        body.edited,
        system_id=body.system_id,
        system_context=body.system_context,
    )
    return {"id": ticket_id}


@app.get("/api/tickets")
def read_tickets(db_path: str = Depends(get_db_path)) -> list[dict]:
    """Return all saved tickets, newest first."""
    return list_tickets(db_path)


def _lookup_system_context(db_path: str, system_id: int | None) -> str | None:
    """Return the context of the chosen system, or None; 404 if it does not exist."""
    if system_id is None:
        return None
    system = get_system(db_path, system_id)
    if system is None:
        raise HTTPException(status_code=404, detail=_SYSTEM_NOT_FOUND)
    return system["context"]


def _draft_payload(
    result: PipelineResult,
    system_id: int | None = None,
    system_context: str | None = None,
) -> dict:
    """Turn a pipeline result into the JSON the page expects."""
    return {
        "original": result.original,
        "normalised": result.normalised,
        "ticket": {
            "title": result.ticket.title,
            "description": result.ticket.description,
            "acceptance_criteria": list(result.ticket.acceptance_criteria),
        },
        "gaps": [
            {
                "kind": gap.kind,
                "source_phrase": gap.source_phrase,
                "requirement": gap.requirement,
                "note": gap.note,
            }
            for gap in result.gaps
        ],
        "system_id": system_id,
        "system_context": system_context,
    }
