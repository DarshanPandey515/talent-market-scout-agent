import json
import time
from types import SimpleNamespace

import pytest
from django.test import Client
from langgraph.checkpoint.memory import InMemorySaver
from talent_scout_agent.analysis import extract_skills
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import BatchAnalysis
from talent_scout_backend.runs import views


def graph_for(monkeypatch, postings=None, failing=False):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    if postings is None:
        postings = [
            {
                "id": "1",
                "title": "Data Analyst",
                "company": "Example",
                "location": "Bangalore",
                "description": "Python SQL",
                "url": "https://example.com/job",
            }
        ]

    def analyse(batch_id, batch):
        if failing:
            raise RuntimeError("private provider response")
        return BatchAnalysis(
            batch_id=batch_id, extractions=[extract_skills(item) for item in batch]
        )

    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: (postings, 1),
        summary_writer=lambda metrics: "A market brief based on retrieved postings.",
        batch_analyzer=analyse,
    )
    monkeypatch.setattr(views, "get_graph", lambda: graph)
    return graph


def events(response):
    assert response["Content-Type"] == "text/event-stream"
    assert response["X-Accel-Buffering"] == "no"
    result = []
    for chunk in response.streaming_content:
        frame = chunk.decode()
        kind, data = frame.strip().split("\n", 1)
        result.append(
            (kind.removeprefix("event: "), json.loads(data.removeprefix("data: ")))
        )
    return result


def start(client, **request):
    return client.post(
        "/api/runs/",
        {"role": "Data Analyst", "location": "Bangalore", **request},
        content_type="application/json",
        HTTP_ACCEPT="text/event-stream",
    )


@pytest.mark.django_db(transaction=True)
def test_stream_live_activity_and_persisted_result(client, monkeypatch):
    graph_for(monkeypatch)
    created = events(start(client))
    assert created[0][0] == "run"
    run = created[-1][1]
    assert run["pending_interrupt"]["kind"] == "plan_approval"
    path = f"/api/runs/{run['id']}/"
    assert Client().get(path).status_code == 404
    resumed = events(
        client.post(
            path + "resume/",
            {"action": "approve"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )
    assert resumed[0][0] == "run"
    assert resumed[-1][0] == "result"
    final = resumed[-1][1]
    assert final["status"] == "COMPLETED"
    records = [data for kind, data in resumed if kind == "activity"]
    assert any(
        item["node"] == "search" and item["status"] == "running" for item in records
    )
    assert any(item["counts"].get("postings") == 1 for item in records)
    assert all(
        set(item)
        == {
            "sequence",
            "task_id",
            "stage",
            "node",
            "status",
            "message",
            "timestamp",
            "counts",
        }
        for item in records
    )
    assert client.get(path).json()["activity"] == final["activity"]
    assert [item["sequence"] for item in final["activity"]] == list(
        range(1, len(final["activity"]) + 1)
    )
    assert (
        client.post(
            path + "resume/", {"action": "approve"}, content_type="application/json"
        ).status_code
        == 409
    )


@pytest.mark.django_db(transaction=True)
def test_stream_clarification_and_invalid_edit(client, monkeypatch):
    graph_for(monkeypatch)
    run = events(start(client, role="Engineer", location="Texas"))[-1][1]
    path = f"/api/runs/{run['id']}/"
    assert run["pending_interrupt"]["kind"] == "clarification"
    restored = client.get(path).json()
    assert restored["pending_interrupt"] == run["pending_interrupt"]
    clarified = events(
        client.post(
            path + "resume/",
            {"role": "Software Engineer"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )[-1][1]
    assert clarified["pending_interrupt"]["kind"] == "plan_approval"
    response = client.post(
        path + "resume/",
        {"action": "edit", "plan": {}},
        content_type="application/json",
        HTTP_ACCEPT="text/event-stream",
    )
    assert response.status_code == 400
    assert client.get(path).json()["status"] == "WAITING_FOR_INPUT"


@pytest.mark.django_db(transaction=True)
def test_stream_close_records_failure(client, monkeypatch):
    graph_for(monkeypatch)
    response = start(client)
    iterator = iter(response.streaming_content)
    initial = next(iterator).decode()
    run = json.loads(initial.split("data: ", 1)[1])
    response.close()
    saved = client.get(f"/api/runs/{run['id']}/").json()
    assert saved["status"] == "FAILED"
    assert saved["error_code"] == "STREAM_DISCONNECTED"


@pytest.mark.django_db(transaction=True)
def test_stream_reports_partial_analysis_without_private_payload(client, monkeypatch):
    graph_for(monkeypatch, failing=True)
    run = events(start(client))[-1][1]
    completed = events(
        client.post(
            f"/api/runs/{run['id']}/resume/",
            {"action": "approve"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )
    assert completed[-1][1]["status"] == "COMPLETED"
    assert any(
        data["status"] == "warning" for kind, data in completed if kind == "activity"
    )
    assert "private provider response" not in json.dumps(completed)


@pytest.mark.django_db(transaction=True)
def test_zero_results_stream_broadening(client, monkeypatch):
    graph_for(monkeypatch, postings=[])
    run = events(start(client))[-1][1]
    completed = events(
        client.post(
            f"/api/runs/{run['id']}/resume/",
            {"action": "approve"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )
    assert completed[-1][1]["status"] == "COMPLETED"
    assert any(
        data["node"] == "broaden_search"
        for kind, data in completed
        if kind == "activity"
    )
    assert completed[-1][1]["evidence"] == []


@pytest.mark.django_db(transaction=True)
def test_stream_execution_failure_clears_pending_and_hides_details(client, monkeypatch):
    graph_for(monkeypatch)
    run = events(start(client))[-1][1]

    def fail():
        raise RuntimeError("private provider payload")

    monkeypatch.setattr(views, "get_graph", fail)
    failed = events(
        client.post(
            f"/api/runs/{run['id']}/resume/",
            {"action": "approve"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )
    assert failed[-1][0] == "error"
    assert failed[-1][1]["status"] == "FAILED"
    assert failed[-1][1]["pending_interrupt"] is None
    assert "private provider payload" not in json.dumps(failed)


@pytest.mark.django_db(transaction=True)
def test_stream_tracks_parallel_analysis_tasks(client, monkeypatch):
    postings = [
        {
            "id": str(index),
            "title": "Data Analyst",
            "location": "Bangalore",
            "company": "Example",
            "description": "Python SQL",
        }
        for index in range(25)
    ]
    graph_for(monkeypatch, postings=postings)
    run = events(start(client))[-1][1]
    completed = events(
        client.post(
            f"/api/runs/{run['id']}/resume/",
            {"action": "approve"},
            content_type="application/json",
            HTTP_ACCEPT="text/event-stream",
        )
    )
    batches = [
        data
        for kind, data in completed
        if kind == "activity" and data["node"] == "analyse_batch"
    ]
    started = {item["task_id"] for item in batches if item["status"] == "running"}
    finished = {item["task_id"] for item in batches if item["status"] == "completed"}
    assert len(started) == 5
    assert started == finished
    assert completed[-1][1]["status"] == "COMPLETED"


@pytest.mark.django_db(transaction=True)
def test_stream_emits_keepalive_while_graph_waits(client, monkeypatch):
    class SlowGraph:
        def stream(self, *args, **kwargs):
            time.sleep(0.05)
            yield "values", {}
            yield (
                "updates",
                {
                    "__interrupt__": [
                        SimpleNamespace(value={"kind": "plan_approval", "plan": {}})
                    ]
                },
            )

    monkeypatch.setattr(views, "get_graph", lambda: SlowGraph())
    monkeypatch.setattr(views, "HEARTBEAT_SECONDS", 0.01)
    chunks = [chunk.decode() for chunk in start(client).streaming_content]
    assert any(chunk.startswith(": keepalive") for chunk in chunks)
