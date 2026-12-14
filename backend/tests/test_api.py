import pytest
from langgraph.checkpoint.memory import InMemorySaver
from talent_scout_agent.analysis import extract_skills
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import BatchAnalysis
from talent_scout_backend.runs import views


@pytest.mark.django_db
def test_run_owner_and_resume(client, monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    posting = {
        "id": "1",
        "title": "Data Analyst",
        "company": "Example",
        "location": "Bangalore",
        "description": "Python SQL",
        "created": "2026-12-12T00:00:00+00:00",
        "salary_min": 900000,
        "salary_max": 1200000,
        "salary_currency": "INR",
        "salary_period": "year",
        "url": "https://example.com",
    }
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: ([posting], 1),
        summary_writer=lambda metrics: "One relevant posting was found.",
        batch_analyzer=lambda batch_id, postings: BatchAnalysis(
            batch_id=batch_id, extractions=[extract_skills(item) for item in postings]
        ),
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)

    created = client.post(
        "/api/runs/",
        {"role": "Data Analyst", "location": "Bangalore"},
        content_type="application/json",
    )
    assert created.status_code == 201
    run = created.json()
    assert run["pending_interrupt"]["kind"] == "plan_approval"
    run_url = f"/api/runs/{run['id']}/"
    assert client.get(run_url).json()["status"] == "WAITING_FOR_INPUT"

    from django.test import Client

    assert Client().get(run_url).status_code == 404
    completed = client.post(
        run_url + "resume/", {"action": "approve"}, content_type="application/json"
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["evidence"][0]["location"] == "Bangalore"
    assert completed.json()["evidence"][0]["created"] == posting["created"]
    assert completed.json()["evidence"][0]["salary_min"] == 900000
    assert (
        client.post(
            run_url + "resume/", {"action": "approve"}, content_type="application/json"
        ).status_code
        == 409
    )


@pytest.mark.django_db
def test_clarification_and_invalid_plan_edit_stay_waiting(client, monkeypatch):
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: ([], 1),
        summary_writer=lambda metrics: "No postings were found.",
        batch_analyzer=lambda batch_id, postings: BatchAnalysis(
            batch_id=batch_id, extractions=[]
        ),
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    created = client.post(
        "/api/runs/",
        {"role": "Engineer", "location": "Texas"},
        content_type="application/json",
    ).json()
    assert created["pending_interrupt"]["kind"] == "clarification"
    run_url = f"/api/runs/{created['id']}/"
    clarified = client.post(
        run_url + "resume/",
        {"role": "Software Engineer"},
        content_type="application/json",
    ).json()
    assert clarified["pending_interrupt"]["kind"] == "plan_approval"
    assert client.get(run_url).json()["status"] == "WAITING_FOR_INPUT"
    invalid = client.post(
        run_url + "resume/",
        {
            "action": "edit",
            "plan": {"title_variants": [], "location": "Texas", "country_code": "in"},
        },
        content_type="application/json",
    )
    assert invalid.status_code == 400
    assert client.get(run_url).json()["status"] == "WAITING_FOR_INPUT"


@pytest.mark.django_db
def test_original_preferences_survive_get_clarification_and_plan_edit(
    client, monkeypatch
):
    graph = build_graph(InMemorySaver(), search_executor=lambda plan, budget: ([], 1))
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    original = {
        "role": "ML Engineer",
        "location": "Bangalore",
        "seniority": "senior",
        "work_mode": "remote",
        "currency": "inr",
    }
    created = client.post(
        "/api/runs/", original, content_type="application/json"
    ).json()
    url = f"/api/runs/{created['id']}/"
    assert created["request"]["raw_request"] == original
    assert created["request"]["currency"] == "INR"
    pending = created
    assert pending["pending_interrupt"]["plan"]["seniority"] == "senior"
    plan = {**pending["pending_interrupt"]["plan"], "currency": "USD"}
    completed = client.post(
        url + "resume/",
        {"action": "edit", "plan": plan},
        content_type="application/json",
    ).json()
    assert completed["status"] == "COMPLETED"
    restored = client.get(url).json()
    assert restored["request"]["raw_request"] == original
    assert restored["result_json"]["request_context"]["currency"] == "USD"
    assert restored["result_json"]["run_notes"]["clarification_history"] == []
    assert restored["request"]["remote_scope"] == ""


@pytest.mark.django_db
def test_question_ids_partial_answers_and_rejected_unasked_fields(client, monkeypatch):
    def interpret(request):
        questions = (
            []
            if request["role"] == "Accountant"
            else [
                {
                    "field": field,
                    "text": f"Clarify {field}",
                    "reason": "Material ambiguity",
                    "necessity": "ambiguous_meaning",
                }
                for field in ["role", "country_code"]
            ]
        )
        return {
            "role": request["role"],
            "location": request["location"],
            "country_code": "us",
            "title_variants": [request["role"]],
            "is_search_ready": not questions,
            "questions": questions,
        }

    graph = build_graph(
        InMemorySaver(),
        request_interpreter=interpret,
        search_executor=lambda *a: ([], 1),
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    created = client.post(
        "/api/runs/",
        {"role": "Unknown", "location": "Texas"},
        content_type="application/json",
    ).json()
    url = f"/api/runs/{created['id']}/"
    items = created["pending_interrupt"]["question_items"]
    assert (
        client.post(
            url + "resume/", {"seniority": "senior"}, content_type="application/json"
        ).status_code
        == 400
    )
    partial = client.post(
        url + "resume/",
        {"answers": {items[0]["id"]: "Accountant"}},
        content_type="application/json",
    ).json()
    assert [q["id"] for q in partial["pending_interrupt"]["question_items"]] == [
        items[1]["id"]
    ]
    assert client.get(url).json()["pending_interrupt"] == partial["pending_interrupt"]
    assert (
        client.post(
            url + "resume/",
            {"answers": {items[0]["id"]: "Other"}},
            content_type="application/json",
        ).status_code
        == 400
    )
    ready = client.post(
        url + "resume/",
        {"answers": {items[1]["id"]: "us"}},
        content_type="application/json",
    ).json()
    assert ready["pending_interrupt"]["kind"] == "plan_approval"
    assert ready["request"]["seniority"] == ""


@pytest.mark.django_db
def test_retry_requires_explicit_action_and_keeps_thread(client, monkeypatch):
    from talent_scout_backend.runs.models import ScoutRun

    calls = []

    def interpret(request):
        calls.append(request)
        if len(calls) == 1:
            raise RuntimeError("Unavailable")
        return {
            "role": request["role"],
            "location": request["location"],
            "country_code": "us",
            "is_search_ready": True,
            "title_variants": [request["role"]],
        }

    graph = build_graph(
        InMemorySaver(),
        request_interpreter=interpret,
        search_executor=lambda *a: ([], 1),
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    created = client.post(
        "/api/runs/",
        {"role": "Accountant", "location": "Texas"},
        content_type="application/json",
    ).json()
    thread = ScoutRun.objects.get(id=created["id"]).thread_id
    url = f"/api/runs/{created['id']}/resume/"
    assert created["pending_interrupt"]["kind"] == "interpretation_retry"
    assert (
        client.post(
            url, {"action": "approve"}, content_type="application/json"
        ).status_code
        == 400
    )
    ready = client.post(
        url, {"action": "retry"}, content_type="application/json"
    ).json()
    assert ready["pending_interrupt"]["kind"] == "plan_approval"
    assert ScoutRun.objects.get(id=created["id"]).thread_id == thread


@pytest.mark.django_db
def test_sse_retry_interrupt_uses_same_contract(client, monkeypatch):
    graph = build_graph(
        InMemorySaver(),
        request_interpreter=lambda _: (_ for _ in ()).throw(
            RuntimeError("private prompt secret")
        ),
        search_executor=lambda *a: ([], 1),
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    response = client.post(
        "/api/runs/",
        {"role": "Unfamiliar", "location": "Texas"},
        content_type="application/json",
        HTTP_ACCEPT="text/event-stream",
    )
    body = b"".join(response.streaming_content).decode()
    assert "interpretation_retry" in body and "unknown" in body
    assert "private prompt secret" not in body
    assert "event: result" in body
