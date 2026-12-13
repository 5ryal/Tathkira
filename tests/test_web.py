"""Tests for the web page endpoints (specs/web/SPEC.md)."""

from contextlib import contextmanager
from typing import Callable, Iterator

from fastapi.testclient import TestClient

from tathkira.web.app import app, get_db_path, get_llm, get_seed_path

REQUEST = "  ابي  أسترجع كلمة السر بسرعة ١٠ ثواني  "

DRAFT_REPLY = """{
  "title": "Restore the expired password reset link",
  "description": "Users cannot reset their password because the link expires too quickly. The link should stay valid longer.",
  "acceptance_criteria": [
    "The reset link stays valid for 30 minutes.",
    "An expired link shows a clear error message."
  ]
}"""

GAPS_REPLY = """{
  "gaps": [
    {
      "kind": "assumed",
      "source_phrase": "بسرعة",
      "requirement": "The reset link stays valid for 30 minutes.",
      "note": "Treated as a 30 minute link lifetime."
    }
  ]
}"""


def _scripted_llm(replies: list[str]) -> Callable[[str], str]:
    """Return a fake llm that replies in order."""
    prompts: list[str] = []

    def llm(prompt: str) -> str:
        prompts.append(prompt)
        return replies[len(prompts) - 1]

    return llm


def _failing_llm() -> Callable[[str], str]:
    """Return a fake llm that fails the way a network error would."""

    def llm(prompt: str) -> str:
        raise RuntimeError("network down")

    return llm


@contextmanager
def _client(tmp_path, llm: Callable[[str], str]) -> Iterator[TestClient]:
    """Yield a client wired to the fake llm and a temporary database."""
    app.dependency_overrides[get_db_path] = lambda: str(tmp_path / "tickets.db")
    app.dependency_overrides[get_llm] = lambda: llm
    app.dependency_overrides[get_seed_path] = lambda: str(tmp_path / "no_seed.json")
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db_path, None)
        app.dependency_overrides.pop(get_llm, None)
        app.dependency_overrides.pop(get_seed_path, None)


def test_index_returns_html(tmp_path) -> None:
    """GET / serves the review page."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Generate ticket" in response.text


def test_draft_returns_ticket_and_gaps(tmp_path) -> None:
    """A valid request comes back as the draft and its gaps."""
    llm = _scripted_llm([DRAFT_REPLY, GAPS_REPLY])

    with _client(tmp_path, llm) as client:
        response = client.post("/api/draft", json={"text": REQUEST})

    assert response.status_code == 200
    assert response.json() == {
        "original": "  ابي  أسترجع كلمة السر بسرعة ١٠ ثواني  ",
        "normalised": "ابي استرجع كلمة السر بسرعة 10 ثواني",
        "ticket": {
            "title": "Restore the expired password reset link",
            "description": (
                "Users cannot reset their password because the link expires too "
                "quickly. The link should stay valid longer."
            ),
            "acceptance_criteria": [
                "The reset link stays valid for 30 minutes.",
                "An expired link shows a clear error message.",
            ],
        },
        "gaps": [
            {
                "kind": "assumed",
                "source_phrase": "بسرعة",
                "requirement": "The reset link stays valid for 30 minutes.",
                "note": "Treated as a 30 minute link lifetime.",
            }
        ],
        "system_id": None,
        "system_context": None,
    }


def test_draft_empty_request_returns_400(tmp_path) -> None:
    """A whitespace-only request is a 400 with the step's message."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/draft", json={"text": "   "})

    assert response.status_code == 400
    assert response.json() == {"detail": "empty request"}


def test_draft_too_long_request_returns_400(tmp_path) -> None:
    """A request over the limit is a 400 with the step's message."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/draft", json={"text": "ا" * 2001})

    assert response.status_code == 400
    assert response.json() == {"detail": "request too long"}


def test_draft_invalid_reply_returns_400(tmp_path) -> None:
    """A malformed llm reply is a 400, not a 503."""
    with _client(tmp_path, _scripted_llm(["not json"])) as client:
        response = client.post("/api/draft", json={"text": REQUEST})

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid llm reply"}


def test_draft_llm_error_returns_503(tmp_path) -> None:
    """Any other llm failure is a 503 with a fixed message."""
    with _client(tmp_path, _failing_llm()) as client:
        response = client.post("/api/draft", json={"text": REQUEST})

    assert response.status_code == 503
    assert response.json() == {"detail": "LLM unavailable, try again"}


def test_save_then_list_returns_the_ticket(tmp_path) -> None:
    """An approved ticket is saved and then listed."""
    body = {
        "original": "ابي استرجع كلمة السر بسرعة",
        "ticket": {
            "title": "Restore the expired password reset link",
            "description": "The link should stay valid longer.",
            "acceptance_criteria": [
                "The reset link stays valid for 30 minutes.",
                "An expired link shows a clear error message.",
            ],
        },
        "gaps": [
            {
                "kind": "assumed",
                "source_phrase": "بسرعة",
                "requirement": "The reset link stays valid for 30 minutes.",
                "note": "Treated as a 30 minute link lifetime.",
            }
        ],
        "edited": True,
    }

    with _client(tmp_path, _scripted_llm([])) as client:
        saved = client.post("/api/tickets", json=body)
        listed = client.get("/api/tickets")

    assert saved.status_code == 201
    assert saved.json() == {"id": 1}
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) == 1
    assert rows[0]["id"] == 1
    assert rows[0]["original"] == "ابي استرجع كلمة السر بسرعة"
    assert rows[0]["title"] == "Restore the expired password reset link"
    assert rows[0]["description"] == "The link should stay valid longer."
    assert rows[0]["acceptance_criteria"] == [
        "The reset link stays valid for 30 minutes.",
        "An expired link shows a clear error message.",
    ]
    assert rows[0]["gaps"] == [
        {
            "kind": "assumed",
            "source_phrase": "بسرعة",
            "requirement": "The reset link stays valid for 30 minutes.",
            "note": "Treated as a 30 minute link lifetime.",
        }
    ]
    assert rows[0]["edited"] is True


def test_save_with_empty_criteria_returns_400(tmp_path) -> None:
    """A ticket without acceptance criteria is rejected."""
    body = {
        "original": "ابي تقرير",
        "ticket": {
            "title": "Weekly report",
            "description": "Send a weekly report.",
            "acceptance_criteria": [],
        },
        "gaps": [],
        "edited": False,
    }

    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/tickets", json=body)

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid ticket"}


def test_save_with_empty_title_returns_400(tmp_path) -> None:
    """A ticket with a blank title is rejected."""
    body = {
        "original": "ابي تقرير",
        "ticket": {
            "title": "   ",
            "description": "Send a weekly report.",
            "acceptance_criteria": ["The report arrives on Sunday."],
        },
        "gaps": [],
        "edited": False,
    }

    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/tickets", json=body)

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid ticket"}


# --- Systems (specs/system_context/SPEC.md) --------------------------------

SAVE_BODY = {
    "original": "ابي استرجع كلمة السر بسرعة",
    "ticket": {
        "title": "Restore the expired password reset link",
        "description": "The link should stay valid longer.",
        "acceptance_criteria": [
            "The reset link stays valid for 30 minutes.",
            "An expired link shows a clear error message.",
        ],
    },
    "gaps": [],
    "edited": False,
}


def _capturing_scripted_llm(replies: list[str]) -> tuple[Callable[[str], str], list[str]]:
    """Return a fake llm that replies in order, plus the prompts it saw."""
    prompts: list[str] = []

    def llm(prompt: str) -> str:
        prompts.append(prompt)
        return replies[len(prompts) - 1]

    return llm, prompts


def test_create_and_list_systems(tmp_path) -> None:
    """Created systems are returned by GET, ordered by name."""
    with _client(tmp_path, _scripted_llm([])) as client:
        first = client.post("/api/systems", json={"name": "Payroll", "context": "Salaries."})
        second = client.post("/api/systems", json={"name": "Auth", "context": "Login."})
        listed = client.get("/api/systems")

    assert first.status_code == 201
    assert first.json() == {"id": 1}
    assert second.json() == {"id": 2}
    assert listed.status_code == 200
    rows = listed.json()
    assert [(r["id"], r["name"], r["context"]) for r in rows] == [
        (2, "Auth", "Login."),
        (1, "Payroll", "Salaries."),
    ]


def test_list_systems_empty(tmp_path) -> None:
    """With no systems, GET returns an empty list."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.get("/api/systems")

    assert response.status_code == 200
    assert response.json() == []


def test_create_invalid_system_returns_400(tmp_path) -> None:
    """A blank name is a 400 with the spec's message."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/systems", json={"name": "  ", "context": "Login."})

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid system"}


def test_create_system_with_long_context_returns_400(tmp_path) -> None:
    """A context over 3000 characters is a 400."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/systems", json={"name": "Auth", "context": "س" * 3001})

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid system"}


def test_update_system(tmp_path) -> None:
    """PUT replaces the name and context and returns the id."""
    with _client(tmp_path, _scripted_llm([])) as client:
        client.post("/api/systems", json={"name": "Auth", "context": "Login."})
        updated = client.put("/api/systems/1", json={"name": "Identity", "context": "SSO."})
        listed = client.get("/api/systems")

    assert updated.status_code == 200
    assert updated.json() == {"id": 1}
    row = listed.json()[0]
    assert (row["name"], row["context"]) == ("Identity", "SSO.")


def test_update_unknown_system_returns_404(tmp_path) -> None:
    """PUT on an id that does not exist is a 404."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.put("/api/systems/7", json={"name": "Auth", "context": "Login."})

    assert response.status_code == 404
    assert response.json() == {"detail": "system not found"}


def test_update_system_invalid_returns_400(tmp_path) -> None:
    """PUT with a blank context is a 400."""
    with _client(tmp_path, _scripted_llm([])) as client:
        client.post("/api/systems", json={"name": "Auth", "context": "Login."})
        response = client.put("/api/systems/1", json={"name": "Auth", "context": ""})

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid system"}


def test_draft_with_system_uses_its_context(tmp_path) -> None:
    """A draft with a system_id sends its context to both prompts and returns it."""
    llm, prompts = _capturing_scripted_llm([DRAFT_REPLY, GAPS_REPLY])

    with _client(tmp_path, llm) as client:
        client.post("/api/systems", json={"name": "Auth", "context": "تطبيق Django"})
        response = client.post("/api/draft", json={"text": REQUEST, "system_id": 1})

    assert response.status_code == 200
    body = response.json()
    assert body["system_id"] == 1
    assert body["system_context"] == "تطبيق Django"
    assert len(prompts) == 2
    assert "System context: تطبيق Django\nRequest: " in prompts[0]
    assert "System context: تطبيق Django\nRequest: " in prompts[1]


def test_draft_with_null_system_id_has_no_context(tmp_path) -> None:
    """system_id null behaves like no system."""
    llm, prompts = _capturing_scripted_llm([DRAFT_REPLY, GAPS_REPLY])

    with _client(tmp_path, llm) as client:
        response = client.post("/api/draft", json={"text": REQUEST, "system_id": None})

    assert response.status_code == 200
    assert response.json()["system_id"] is None
    assert response.json()["system_context"] is None
    assert all("System context:" not in prompt for prompt in prompts)


def test_draft_with_unknown_system_returns_404(tmp_path) -> None:
    """A draft with a system_id that does not exist is a 404 and calls no llm."""
    llm, prompts = _capturing_scripted_llm([DRAFT_REPLY, GAPS_REPLY])

    with _client(tmp_path, llm) as client:
        response = client.post("/api/draft", json={"text": REQUEST, "system_id": 5})

    assert response.status_code == 404
    assert response.json() == {"detail": "system not found"}
    assert prompts == []


def test_ticket_saved_with_system_is_listed_with_its_name(tmp_path) -> None:
    """A ticket saved with a system comes back with its id, name and context."""
    body = {**SAVE_BODY, "system_id": 1, "system_context": "Login."}

    with _client(tmp_path, _scripted_llm([])) as client:
        client.post("/api/systems", json={"name": "Auth", "context": "Login."})
        saved = client.post("/api/tickets", json=body)
        listed = client.get("/api/tickets")

    assert saved.status_code == 201
    row = listed.json()[0]
    assert row["system_id"] == 1
    assert row["system_name"] == "Auth"
    assert row["system_context"] == "Login."


def test_ticket_saved_without_system_has_null_fields(tmp_path) -> None:
    """A ticket saved without system fields lists them as null."""
    with _client(tmp_path, _scripted_llm([])) as client:
        client.post("/api/tickets", json=SAVE_BODY)
        row = client.get("/api/tickets").json()[0]

    assert row["system_id"] is None
    assert row["system_name"] is None
    assert row["system_context"] is None


def test_ticket_with_unknown_system_returns_404(tmp_path) -> None:
    """Saving a ticket with a system_id that does not exist is a 404 and saves nothing."""
    body = {**SAVE_BODY, "system_id": 3, "system_context": "Login."}

    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/tickets", json=body)
        listed = client.get("/api/tickets")

    assert response.status_code == 404
    assert response.json() == {"detail": "system not found"}
    assert listed.json() == []


def test_ticket_with_context_but_no_system_returns_400(tmp_path) -> None:
    """A system_context without a system_id is rejected and nothing is saved."""
    body = {**SAVE_BODY, "system_id": None, "system_context": "Login."}

    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/tickets", json=body)
        listed = client.get("/api/tickets")

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid ticket"}
    assert listed.json() == []


def test_ticket_with_context_and_missing_system_id_returns_400(tmp_path) -> None:
    """Leaving system_id out while sending a context is also rejected."""
    body = {**SAVE_BODY, "system_context": "Login."}

    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.post("/api/tickets", json=body)

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid ticket"}


PAGE_IDS = [
    "systems-section",
    "system-form",
    "system-name",
    "system-context",
    "system-save",
    "system-new",
    "system-select",
    "review-system",
]


def test_index_contains_system_context_ids(tmp_path) -> None:
    """GET / serves a page with every element id from SPEC 009."""
    with _client(tmp_path, _scripted_llm([])) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    for element_id in PAGE_IDS:
        assert f'id="{element_id}"' in response.text, element_id


def test_index_system_inputs_have_spec_limits(tmp_path) -> None:
    """The system name and context inputs carry the SPEC's length limits."""
    with _client(tmp_path, _scripted_llm([])) as client:
        page = client.get("/").text

    assert '<input id="system-name" type="text" maxlength="100">' in page
    assert '<textarea id="system-context" rows="4" maxlength="3000" dir="auto">' in page


def test_index_does_not_use_inner_html(tmp_path) -> None:
    """The page builds all text with textContent, never innerHTML."""
    with _client(tmp_path, _scripted_llm([])) as client:
        page = client.get("/").text

    assert "innerHTML" not in page
    assert "textContent" in page


def test_startup_seeds_systems_from_seed_file(tmp_path) -> None:
    """On startup the app seeds the systems in the seed file into the database."""
    seed = tmp_path / "systems.json"
    seed.write_text('[{"name": "Mashtal", "context": "Plant shop app."}]', encoding="utf-8")
    app.dependency_overrides[get_db_path] = lambda: str(tmp_path / "tickets.db")
    app.dependency_overrides[get_seed_path] = lambda: str(seed)
    try:
        with TestClient(app) as client:
            response = client.get("/api/systems")
    finally:
        app.dependency_overrides.pop(get_db_path, None)
        app.dependency_overrides.pop(get_seed_path, None)

    assert response.status_code == 200
    assert [(r["id"], r["name"], r["context"]) for r in response.json()] == [
        (1, "Mashtal", "Plant shop app."),
    ]


def test_default_seed_path_is_the_project_seed_file() -> None:
    """get_seed_path points at seed/systems.json in the project root, whatever the cwd."""
    from pathlib import Path

    expected = Path(__file__).resolve().parents[1] / "seed" / "systems.json"
    assert Path(get_seed_path()) == expected
    assert Path(get_seed_path()).is_file()
