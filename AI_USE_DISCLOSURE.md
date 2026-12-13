# AI Use Disclosure — Tathkira (SWE 485)

Student: Ghali Alkhamis (solo)

## Tools and contribution
| Tool | Model | Mode | Purpose |
|---|---|---|---|
| DEVAI | PRIMARY_MODEL | Agent with GitHub access; committed directly to main | Implementation and tests for prompts 001–006 |
| Claude Code (desktop app, local) | Claude Opus 5.5 | Agent on my laptop; changes left uncommitted for my review | Implementation and tests for prompts 008–009, used while DEVAI was unavailable |
| Claude (chat) | Claude Opus 5.5 | Chat | Design options, SPEC drafts, prompts, RULES.md, README, debugging guidance, CHANGE-007 code |
| Gemini API (runtime, not a dev tool) | gemini-3.5-flash-lite | Called by the app | Drafts tickets and flags gaps |

Every design and implementation decision was proposed to me and approved by me
before it went into a SPEC or prompt. Decisions the coding tools made on their
own were listed after each prompt, reviewed, and accepted or changed by me.

| Area | AI contribution |
|---|---|
| Specs (specs/) | Substantial (Claude drafted, I approved and committed) |
| Prompts (prompts/) | Substantial (Claude drafted, I approved and committed) |
| RULES.md, README, this file | Substantial (Claude drafted, I approved) |
| Code and tests, prompts 001–006 | Primary (DEVAI) |
| CHANGE-007 fix (flag_gaps.py + tests) | Primary (Claude chat drafted, I applied and committed by hand while DEVAI was unavailable) |
| Code and tests, prompts 008–009 (system context) | Primary (Claude Code) |
| Running tests, setup, manual testing | Minor |

## Errors and rejections
- AI error 1 (runtime LLM): Gemini copied an Arabic phrase incorrectly
  ("ابياتراجع كلمة السر" instead of "ابي استرجع كلمة السر"). Detected by the
  rule that every flagged phrase must appear in the request, and confirmed by
  printing the raw LLM replies. Corrected in CHANGE-007: invalid gaps are
  dropped instead of failing the whole ticket.
- AI error 2 (runtime LLM): the draft invented "within 30 seconds" from the
  word "بسرعة" (fast). This led to the "assumed" gap design, so invented
  details are always shown to the reviewer.
- AI error 3 (DEVAI): re-uploaded .gitignore with drifted lines. Detected and
  self-corrected by DEVAI; I verified with git diff that only tathkira.db was added.
- DEVAI ran tests through its own shim, not real pytest. I ran pytest locally
  after every change.
- Changed decision (Claude Code, prompt 008): it first allowed a ticket to be
  saved with a system context but no system. I rejected that; the API now
  returns 400 in that case.
- Rejected suggestion: a 30-second timeout in llm.py. Reason: I judged it
  unnecessary at the time. Instead I diagnosed the hangs with one-off checks
  outside the code, found the cause was Gemini's free tier being overloaded
  (503), and switched to a less busy model. The remaining risk of a long wait
  is listed under Known limitations in the README.

## Provenance
- Each prompt and SPEC was committed before the code it produced.
- Raw DEVAI commits: 44c1d85, c123f1a, e18a476, c785cca, 8a9a598, b87e1ec,
  0e0d9d1, ab535d6, 27880fb, 63b6730, ef5c216, 5a11b10, eca62db
- Manually applied commit: fbb8956 (CHANGE-007, code drafted by Claude chat)
- Raw Claude Code commits: b73799c (prompt 008), "raw: 009 system context
  page (Claude Code)" (prompt 009)
- Every generated file was read and reviewed by: Ghali Alkhamis

## Data and licensing
- Only synthetic requests and an example system context were used. No real
  or personal data.
- API key kept in .env, which is git-ignored. One key was exposed in a
  screenshot shared in a chat; it was deleted and replaced immediately.
- Gemini free tier may use inputs to improve Google's models.
- Dependencies: fastapi (MIT), uvicorn (BSD), pytest (MIT), python-dotenv (BSD),
  google-genai (Apache 2.0), httpx (BSD), all installed from PyPI and verified
  by a successful install and test run.

## Cost
- Gemini: $0 (free tier), about 30–40 manual requests during development.
- DEVAI: provided by the course at no cost to me. Claude and Claude Code:
  covered by my Claude Pro plan.
- Method: counted manual test runs; automated tests use a fake LLM, so they
  cost nothing.
- One way to reduce cost: cache LLM replies for repeated requests during demos.

## Individual ownership
I can explain and defend every part of this submission that carries my name.
Areas: all (solo project).

Signed: Ghali Alkhamis