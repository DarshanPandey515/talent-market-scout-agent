"""Validated clarification state shared by the graph and resume API."""

from .schemas import HiringRequest, RequestInterpretation

SUPPORTED_COUNTRIES = frozenset(
    [
        "at",
        "au",
        "be",
        "br",
        "ca",
        "ch",
        "de",
        "es",
        "fr",
        "gb",
        "in",
        "it",
        "mx",
        "nl",
        "nz",
        "pl",
        "sg",
        "us",
        "za",
    ]
)
OPTIONAL_FIELDS = {"seniority", "work_mode", "currency", "remote_scope"}


def prepare_questions(
    decision: RequestInterpretation,
    request: dict,
    history: list[dict],
    round_number: int,
) -> list[dict]:
    proposals = list(decision.questions)
    from .schemas import ClarificationQuestion

    for field, text in [
        ("role", "Which role are you hiring for?"),
        ("location", "Which location should the search cover?"),
    ]:
        if not request.get(field, "").strip():
            proposals = [q for q in proposals if q.field != field]
            proposals.append(
                ClarificationQuestion(
                    field=field,
                    text=text,
                    reason="Required search field is missing",
                    necessity="required_field",
                )
            )
    country = request.get("country_code") or decision.country_code
    if country and country not in SUPPORTED_COUNTRIES:
        proposals = [
            q for q in proposals if q.field not in {"location", "country_code"}
        ]
        proposals.append(
            ClarificationQuestion(
                field="location",
                text="This market is not supported by Adzuna. Which supported location should the search cover?",
                reason=f"Unsupported search country: {country}",
                necessity="unsupported_market",
            )
        )
    elif request.get("location") and not country:
        proposals.append(
            ClarificationQuestion(
                field="country_code",
                text="Which country should the search cover?",
                reason="A supported country is required by Adzuna",
                necessity="required_field",
            )
        )
    pending = []
    for question in proposals:
        if question.field in OPTIONAL_FIELDS and not request.get(question.field):
            continue
        if question.necessity == "optional_preference":
            continue
        if (
            question.field == "location"
            and request.get("location")
            and question.necessity not in {"ambiguous_meaning", "unsupported_market"}
        ):
            continue
        if any(item["field"] == question.field for item in pending):
            continue
        previous = next(
            (item for item in reversed(history) if item["field"] == question.field),
            None,
        )
        if previous and previous["status"] == "answered":
            # Repeating an already answered field requires an explicit unresolved judgement.
            if not question.answer_unresolved:
                continue
            pending.append({**previous, "status": "pending"})
        else:
            pending.append(
                {
                    **question.model_dump(),
                    "id": f"q{round_number}-{question.field}",
                    "round": round_number,
                    "status": "pending",
                    "answer": None,
                    "answer_history": [],
                }
            )
    if len(pending) > 3:
        raise ValueError("At most three required questions may be active")
    if not decision.is_search_ready and not pending:
        raise ValueError(
            "Not-ready interpretation must identify a material unresolved question"
        )
    return pending


def validate_answers(
    payload: dict, questions: list[dict], request: dict
) -> dict[str, str]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("Provide answers to pending questions")
    by_id = {q["id"]: q for q in questions if q.get("status", "pending") == "pending"}
    if "answers" in payload:
        if set(payload) != {"answers"} or not isinstance(payload["answers"], dict):
            raise ValueError("Use only the answers object keyed by question ID")
        answers = payload["answers"]
    else:
        answers = {}
        for field, value in payload.items():
            matches = [q for q in by_id.values() if q["field"] == field]
            if len(matches) != 1:
                raise ValueError("Answer field does not identify one pending question")
            answers[matches[0]["id"]] = value
    if not answers or not set(answers) <= by_id.keys():
        raise ValueError("Unknown or already answered question ID")
    fields = {}
    for identifier, value in answers.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Answers must be nonempty strings")
        field = by_id[identifier]["field"]
        if field in fields:
            raise ValueError("Duplicate answers for the same field")
        fields[field] = value.strip()
    validated = HiringRequest.model_validate({**request, **fields})
    return {
        identifier: getattr(validated, by_id[identifier]["field"])
        for identifier in answers
    }
