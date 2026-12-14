from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from talent_scout_agent.graph import build_graph
from talent_scout_agent.intake import validate_answers


def decision(request, questions=(), **changes):
    return {
        "is_search_ready": not questions,
        "role": request["role"],
        "location": request["location"],
        "country_code": "us" if request["location"] == "Texas" else "in",
        "title_variants": [request["role"]],
        "questions": list(questions),
        **changes,
    }


def question(field):
    return {
        "field": field,
        "text": f"Clarify {field}",
        "reason": "Multiple plausible meanings",
        "necessity": "ambiguous_meaning",
    }


def config():
    return {"configurable": {"thread_id": str(uuid4())}}


@pytest.mark.parametrize(
    "role",
    [
        "AI Engineer",
        "Accountant",
        "Product Manager",
        "Civil Engineer",
        "Cybersecurity Analyst",
        "Clinical Research Associate",
        "Sales Executive",
    ],
)
def test_clear_roles_do_not_gain_optional_preferences(role):
    graph = build_graph(
        InMemorySaver(),
        request_interpreter=lambda r: decision(r),
        search_executor=lambda *args: ([], 1),
    )
    raw = {"role": role, "location": "Texas"}
    result = graph.invoke({"hiring_request": raw}, config())
    assert result["__interrupt__"][0].value["kind"] == "plan_approval"
    assert result["raw_request"] == raw
    for field in ["seniority", "work_mode", "currency", "remote_scope"]:
        assert result["hiring_request"][field] == ""
    assert result["search_plan"]["location"] == "Texas"


@pytest.mark.parametrize(
    "role", ["Engineer", "GTM", "Data role", "Unfamiliar ambiguous occupation"]
)
def test_arbitrary_ambiguity_is_not_gated_by_title(role):
    graph = build_graph(
        InMemorySaver(),
        request_interpreter=lambda r: decision(r, [question("role")]),
        search_executor=lambda *a: pytest.fail("Search before clarification"),
    )
    result = graph.invoke(
        {"hiring_request": {"role": role, "location": "Bangalore"}}, config()
    )
    assert result["__interrupt__"][0].value["question_items"][0]["field"] == "role"


def test_partial_answers_refresh_and_same_thread_resume():
    def interpret(request):
        return decision(
            request,
            [question("role"), question("country_code")]
            if request["role"] == "Ambiguous"
            else [],
        )

    saver = InMemorySaver()
    graph = build_graph(
        saver, request_interpreter=interpret, search_executor=lambda *a: ([], 1)
    )
    cfg = config()
    raw = {"role": "Ambiguous", "location": "Texas"}
    pending = graph.invoke({"hiring_request": raw}, cfg)
    items = pending["__interrupt__"][0].value["question_items"]
    partial = graph.invoke(
        Command(resume={"answers": {items[0]["id"]: "Software Engineer"}}), cfg
    )
    assert partial["__interrupt__"][0].value["question_items"] == [items[1]]
    graph = build_graph(
        saver, request_interpreter=interpret, search_executor=lambda *a: ([], 1)
    )
    ready = graph.invoke(Command(resume={"answers": {items[1]["id"]: "us"}}), cfg)
    assert ready["__interrupt__"][0].value["kind"] == "plan_approval"
    completed = graph.invoke(Command(resume={"action": "approve"}), cfg)
    history = completed["market_brief"]["run_notes"]["clarification_history"]
    assert [q["answer"] for q in history] == ["Software Engineer", "us"]
    assert completed["raw_request"] == raw
    assert completed["hiring_request"]["seniority"] == ""
    assert completed["hiring_request"]["remote_scope"] == ""
    assert len(completed["market_brief"]["run_notes"]["questions_and_answers"]) == 4


@pytest.mark.parametrize(
    "payload",
    [
        {"answers": {"unasked": "x"}},
        {"seniority": "senior"},
        {"answers": {"q1-role": ""}},
        {"answers": {"q1-role": "Engineer"}, "role": "Other"},
        {"answers": {"q1-role": 4}},
    ],
)
def test_bad_answers_are_rejected(payload):
    with pytest.raises(ValueError):
        validate_answers(
            payload,
            [{"id": "q1-role", "field": "role"}],
            {"role": "Engineer", "location": "Texas"},
        )


def test_interpretation_failure_waits_for_explicit_retry():
    calls = []

    def interpreter(request):
        calls.append(request)
        if len(calls) == 1:
            raise RuntimeError("Unavailable")
        return decision(request)

    graph = build_graph(
        InMemorySaver(),
        request_interpreter=interpreter,
        search_executor=lambda *a: ([], 1),
    )
    cfg = config()
    result = graph.invoke(
        {"hiring_request": {"role": "Accountant", "location": "Bangalore"}}, cfg
    )
    assert result["__interrupt__"][0].value["kind"] == "interpretation_retry"
    assert len(calls) == 1
    result = graph.invoke(Command(resume={"action": "retry"}), cfg)
    assert result["__interrupt__"][0].value["kind"] == "plan_approval"
    assert len(calls) == 2


def test_unsupported_country_is_not_substituted():
    graph = build_graph(
        InMemorySaver(),
        request_interpreter=lambda r: decision(
            r, [question("role")], country_code="np"
        ),
        search_executor=lambda *a: ([], 1),
    )
    result = graph.invoke(
        {"hiring_request": {"role": "Data role", "location": "Nepal"}}, config()
    )
    items = result["__interrupt__"][0].value["question_items"]
    assert {q["field"] for q in items} == {"role", "location"}
    assert result["hiring_request"]["location"] == "Nepal"


def test_unrequested_optional_questions_are_discarded():
    graph = build_graph(
        InMemorySaver(),
        request_interpreter=lambda r: decision(
            r, [question("seniority"), question("remote_scope")], is_search_ready=True
        ),
        search_executor=lambda *a: ([], 1),
    )
    result = graph.invoke(
        {"hiring_request": {"role": "Accountant", "location": "Bangalore"}}, config()
    )
    assert result["__interrupt__"][0].value["kind"] == "plan_approval"


def test_repeated_unresolved_answer_keeps_id_and_stops_after_two_rounds():
    def interpret(request):
        return decision(request, [{**question("role"), "answer_unresolved": True}])

    graph = build_graph(
        InMemorySaver(),
        request_interpreter=interpret,
        search_executor=lambda *a: pytest.fail("Unresolved request searched"),
    )
    cfg = config()
    first = graph.invoke(
        {"hiring_request": {"role": "Ambiguous", "location": "Texas"}}, cfg
    )
    q = first["__interrupt__"][0].value["question_items"][0]
    second = graph.invoke(
        Command(resume={"answers": {q["id"]: "Still ambiguous"}}), cfg
    )
    assert second["__interrupt__"][0].value["question_items"][0]["id"] == q["id"]
    stopped = graph.invoke(Command(resume={"answers": {q["id"]: "Still unclear"}}), cfg)
    assert stopped["__interrupt__"][0].value["kind"] == "intake_incomplete"
    assert stopped["clarification_history"][0]["status"] == "pending"
    assert stopped["clarification_history"][0]["answer_history"] == [
        "Still ambiguous",
        "Still unclear",
    ]


def test_supported_replacement_does_not_retain_unsupported_country():
    def interpret(request):
        return decision(
            request, country_code="np" if request["location"] == "Nepal" else "us"
        )

    graph = build_graph(
        InMemorySaver(),
        request_interpreter=interpret,
        search_executor=lambda *a: ([], 1),
    )
    cfg = config()
    first = graph.invoke(
        {
            "hiring_request": {
                "role": "Accountant",
                "location": "Nepal",
                "country_code": "np",
            }
        },
        cfg,
    )
    q = first["__interrupt__"][0].value["question_items"][0]
    ready = graph.invoke(Command(resume={"answers": {q["id"]: "Texas"}}), cfg)
    assert ready["search_plan"]["country_code"] == "us"
    assert ready["raw_request"]["country_code"] == "np"


def test_location_substrings_and_role_domains_are_not_preferences():
    from talent_scout_agent.context import request_context
    from talent_scout_agent.graph import country_for_location

    assert country_for_location("Indianapolis") == ""
    assert (
        request_context({"role": "Remote Sensing Scientist", "location": "Texas"})[
            "work_mode"
        ]
        == ""
    )
    assert (
        request_context({"role": "Product Manager", "location": "Texas"})["seniority"]
        == ""
    )
