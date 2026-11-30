# CHANGE 007: Drop invalid gaps instead of failing

Applies to specs/flag_gaps/SPEC.md. This replaces its "Validation" section.

## Validation
Raise ValueError("invalid llm reply") only if:
- The reply is not valid JSON, is not an object, or "gaps" is missing or not a list
- There are more than 5 gaps

Drop (skip) any single gap that:
- Is not an object, or has a missing or non-string field
- Has an empty kind, source_phrase or note
- Has a kind that is not "assumed" or "unclear"
- Has a source_phrase that does not appear in the normalised request
- Is "assumed" and its requirement does not exactly match a ticket criterion
- Is "unclear" and its requirement is not ""

Return the remaining valid gaps in their original order.

## Acceptance criteria
- Given one valid gap and one gap whose source_phrase is not in the request
  → only the valid gap is returned
- Given only invalid gaps → empty list returned
- Failure path: "not json" → ValueError("invalid llm reply")
- Boundary: 6 gaps → ValueError("invalid llm reply")

## Reason
A live run returned a mangled source_phrase ("ابياتراجع كلمة السر" instead of
"ابي استرجع كلمة السر"). One bad gap should not discard the whole ticket.