"""Tests for the flag gaps step (specs/flag_gaps/SPEC.md + CHANGE-007.md)."""

from typing import Callable

import pytest

from tathkira.agent.draft import Ticket
from tathkira.agent.flag_gaps import Gap, flag_gaps

REQUEST = "ابي استرجع كلمة السر بسرعة"

TICKET = Ticket(
    title="Restore the expired password reset link",
    description="Users cannot reset their password. The link should stay valid longer.",
    acceptance_criteria=[
        "The reset link stays valid for 30 minutes.",
        "An expired link shows a clear error message.",
    ],
)

ASSUMED_REPLY = """{
  "gaps": [
    {
      "kind": "assumed",
      "source_phrase": "بسرعة",
      "requirement": "The reset link stays valid for 30 minutes.",
      "note": "Treated as a 30 minute link lifetime."
    }
  ]
}"""

UNCLEAR_REPLY = """{
  "gaps": [
    {
      "kind": "unclear",
      "source_phrase": "بسرعة",
      "requirement": "",
      "note": "No lifetime or deadline is given."
    }
  ]
}"""

EXPECTED_PROMPT = (
    "You are reviewing a developer ticket drafted from an informal Arabic "
    "request. Find vague or ambiguous phrases in the request. For each one, "
    'use kind "assumed" if the ticket includes a reasonable interpretation of '
    'it, or "unclear" if it is too vague to interpret and the ticket leaves it '
    'out. Return only JSON: {"gaps": [{"kind", "source_phrase" (exact words '
    'copied from the request), "requirement" (the exact acceptance criterion '
    'it produced, or "" if unclear), "note" (short English explanation)}]}. '
    "Return at most 5 gaps, or an empty list if the request is clear. "
    "Request: ابي استرجع كلمة السر بسرعة\n"
    'Ticket: {"title": "Restore the expired password reset link", '
    '"description": "Users cannot reset their password. The link should stay '
    'valid longer.", "acceptance_criteria": ["The reset link stays valid for '
    '30 minutes.", "An expired link shows a clear error message."]}'
)


def _fake_llm(reply: str) -> Callable[[str], str]:
    """Return a fake llm that always replies with the given text."""

    def llm(prompt: str) -> str:
        return reply

    return llm


def _capturing_llm(reply: str) -> tuple[Callable[[str], str], list[str]]:
    """Return a fake llm plus the list of prompts it was given."""
    prompts: list[str] = []

    def llm(prompt: str) -> str:
        prompts.append(prompt)
        return reply

    return llm, prompts


# --- Acceptance criteria ---------------------------------------------------


def test_returns_assumed_gap() -> None:
    """A valid assumed gap is returned as a Gap."""
    gaps = flag_gaps(REQUEST, TICKET, _fake_llm(ASSUMED_REPLY))

    assert gaps == [
        Gap(
            kind="assumed",
            source_phrase="بسرعة",
            requirement="The reset link stays valid for 30 minutes.",
            note="Treated as a 30 minute link lifetime.",
        )
    ]


def test_returns_unclear_gap() -> None:
    """A valid unclear gap is returned with an empty requirement."""
    gaps = flag_gaps(REQUEST, TICKET, _fake_llm(UNCLEAR_REPLY))

    assert gaps == [
        Gap(
            kind="unclear",
            source_phrase="بسرعة",
            requirement="",
            note="No lifetime or deadline is given.",
        )
    ]


def test_empty_gaps_returns_empty_list() -> None:
    """An empty gaps list means the request is clear."""
    assert flag_gaps(REQUEST, TICKET, _fake_llm('{"gaps": []}')) == []


def test_sends_the_spec_instruction_with_request_and_ticket() -> None:
    """The llm receives the spec instruction, the request and the ticket JSON."""
    llm, prompts = _capturing_llm('{"gaps": []}')

    flag_gaps(REQUEST, TICKET, llm)

    assert prompts == [EXPECTED_PROMPT]


# --- Invalid single gaps are dropped (CHANGE-007) -------------------------

_VALID_GAP = (
    '{"kind": "unclear", "source_phrase": "بسرعة", '
    '"requirement": "", "note": "No lifetime or deadline is given."}'
)

_INVALID_GAPS = {
    "assumed_requirement_not_in_ticket": '{"kind": "assumed", "source_phrase": "بسرعة", "requirement": "The reset link stays valid for 10 minutes.", "note": "Guessed."}',
    "unclear_with_requirement": '{"kind": "unclear", "source_phrase": "بسرعة", "requirement": "The reset link stays valid for 30 minutes.", "note": "Should be empty."}',
    "source_phrase_not_in_request": '{"kind": "unclear", "source_phrase": "بشكل جميل", "requirement": "", "note": "Not in request."}',
    "mangled_source_phrase": '{"kind": "unclear", "source_phrase": "ابياتراجع كلمة السر", "requirement": "", "note": "Mangled copy."}',
    "empty_source_phrase": '{"kind": "unclear", "source_phrase": "", "requirement": "", "note": "Nothing."}',
    "unknown_kind": '{"kind": "guess", "source_phrase": "بسرعة", "requirement": "", "note": "Wrong kind."}',
    "missing_note": '{"kind": "unclear", "source_phrase": "بسرعة", "requirement": ""}',
    "empty_note": '{"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": ""}',
    "not_an_object": '"بسرعة"',
}


@pytest.mark.parametrize("bad_gap", list(_INVALID_GAPS.values()), ids=list(_INVALID_GAPS))
def test_invalid_gap_alone_is_dropped(bad_gap: str) -> None:
    """A single invalid gap is dropped, leaving an empty list."""
    reply = '{"gaps": [' + bad_gap + "]}"
    assert flag_gaps(REQUEST, TICKET, _fake_llm(reply)) == []


@pytest.mark.parametrize("bad_gap", list(_INVALID_GAPS.values()), ids=list(_INVALID_GAPS))
def test_invalid_gap_dropped_valid_gap_kept(bad_gap: str) -> None:
    """An invalid gap is dropped and the valid gap next to it is kept."""
    reply = '{"gaps": [' + bad_gap + ", " + _VALID_GAP + "]}"
    assert flag_gaps(REQUEST, TICKET, _fake_llm(reply)) == [
        Gap(
            kind="unclear",
            source_phrase="بسرعة",
            requirement="",
            note="No lifetime or deadline is given.",
        )
    ]


# --- Invalid reply shapes still raise --------------------------------------


def test_invalid_json_raises() -> None:
    """A reply that is not JSON is rejected."""
    with pytest.raises(ValueError) as excinfo:
        flag_gaps(REQUEST, TICKET, _fake_llm("not json"))
    assert str(excinfo.value) == "invalid llm reply"


def test_missing_gaps_key_raises() -> None:
    """A reply without the gaps key is rejected."""
    with pytest.raises(ValueError) as excinfo:
        flag_gaps(REQUEST, TICKET, _fake_llm('{"items": []}'))
    assert str(excinfo.value) == "invalid llm reply"


def test_gaps_not_a_list_raises() -> None:
    """A gaps value that is not a list is rejected."""
    with pytest.raises(ValueError) as excinfo:
        flag_gaps(REQUEST, TICKET, _fake_llm('{"gaps": {}}'))
    assert str(excinfo.value) == "invalid llm reply"


# --- Gap count boundaries -----------------------------------------------


def test_five_gaps_is_accepted() -> None:
    """Five gaps is the upper bound and is accepted."""
    reply = """{
      "gaps": [
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "One."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Two."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Three."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Four."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Five."}
      ]
    }"""
    gaps = flag_gaps(REQUEST, TICKET, _fake_llm(reply))

    assert [gap.note for gap in gaps] == ["One.", "Two.", "Three.", "Four.", "Five."]


def test_six_gaps_raises() -> None:
    """Six gaps is above the limit and is rejected."""
    reply = """{
      "gaps": [
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "One."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Two."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Three."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Four."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Five."},
        {"kind": "unclear", "source_phrase": "بسرعة", "requirement": "", "note": "Six."}
      ]
    }"""
    with pytest.raises(ValueError) as excinfo:
        flag_gaps(REQUEST, TICKET, _fake_llm(reply))
    assert str(excinfo.value) == "invalid llm reply"

# --- System context (specs/system_context/SPEC.md) -------------------------

PROMPT_WITH_CONTEXT = (
    "You are reviewing a developer ticket drafted from an informal Arabic "
    "request. Find vague or ambiguous phrases in the request. For each one, "
    'use kind "assumed" if the ticket includes a reasonable interpretation of '
    'it, or "unclear" if it is too vague to interpret and the ticket leaves it '
    'out. Return only JSON: {"gaps": [{"kind", "source_phrase" (exact words '
    'copied from the request), "requirement" (the exact acceptance criterion '
    'it produced, or "" if unclear), "note" (short English explanation)}]}. '
    "Return at most 5 gaps, or an empty list if the request is clear. "
    "Do not flag phrases that this background on the system already explains. "
    "System context: Reset links expire after 10 minutes {by default}.\n"
    "Request: ابي استرجع كلمة السر بسرعة\n"
    'Ticket: {"title": "Restore the expired password reset link", '
    '"description": "Users cannot reset their password. The link should stay '
    'valid longer.", "acceptance_criteria": ["The reset link stays valid for '
    '30 minutes.", "An expired link shows a clear error message."]}'
)


def test_prompt_unchanged_when_context_is_none() -> None:
    """Passing system_context=None sends the original prompt."""
    llm, prompts = _capturing_llm('{"gaps": []}')

    flag_gaps(REQUEST, TICKET, llm, system_context=None)

    assert prompts == [EXPECTED_PROMPT]


def test_prompt_unchanged_when_context_is_blank() -> None:
    """An empty system context is treated as no context."""
    llm, prompts = _capturing_llm('{"gaps": []}')

    flag_gaps(REQUEST, TICKET, llm, system_context="")

    assert prompts == [EXPECTED_PROMPT]


def test_prompt_contains_context_block_as_written() -> None:
    """The context block sits right before "Request:" with the context unaltered."""
    llm, prompts = _capturing_llm('{"gaps": []}')

    flag_gaps(
        REQUEST,
        TICKET,
        llm,
        system_context="Reset links expire after 10 minutes {by default}.",
    )

    assert prompts == [PROMPT_WITH_CONTEXT]


def test_context_does_not_rescue_invalid_reply() -> None:
    """With a context, an invalid reply is still rejected."""
    with pytest.raises(ValueError) as excinfo:
        flag_gaps(REQUEST, TICKET, _fake_llm("not json"), system_context="Booking app")
    assert str(excinfo.value) == "invalid llm reply"
