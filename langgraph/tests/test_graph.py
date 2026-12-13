from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from talent_scout_agent.analysis import extract_skills
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import BatchAnalysis


def posting(identifier: str) -> dict:
    return {
        "id": identifier,
        "title": "Data Analyst",
        "company": "Example",
        "location": "Bangalore",
        "description": "Python SQL PostgreSQL",
        "created": "2026-12-12T00:00:00+00:00",
        "salary_min": 100000,
        "salary_max": 120000,
        "salary_is_predicted": False,
        "salary_currency": "INR",
        "salary_period": "year",
        "url": "https://example.com/job",
    }


def test_clear_and_ambiguous_request_resume_same_thread(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    searches = []

    def search(plan, remaining):
        searches.append((plan, remaining))
        return [posting("job-1")], 1

    graph = build_graph(
        InMemorySaver(),
        search_executor=search,
        summary_writer=lambda metrics: (
            "The market has measurable demand based on the retrieved postings."
        ),
        batch_analyzer=lambda batch_id, postings: BatchAnalysis(
            batch_id=batch_id,
            extractions=[extract_skills(posting) for posting in postings],
        ),
    )
    for request in [
        {"role": "Data Analyst", "location": "Bangalore"},
        {"role": "Data Analyst", "location": ""},
    ]:
        config = {"configurable": {"thread_id": str(uuid4())}, "max_concurrency": 3}
        result = graph.invoke(
            {
                "run_id": str(uuid4()),
                "owner_id": "test",
                "hiring_request": request,
                "postings": [],
                "batch_analyses": [],
                "run_notes": [],
            },
            config,
        )
        if not request["location"]:
            assert result["__interrupt__"][0].value["kind"] == "clarification"
            result = graph.invoke(Command(resume={"location": "Bangalore"}), config)
        assert result["__interrupt__"][0].value["kind"] == "plan_approval"
        result = graph.invoke(Command(resume={"action": "approve"}), config)
        assert result["market_metrics"]["relevant_count"] == 1
        assert result["market_brief"]["insights"][0]["evidence_posting_ids"] == [
            "job-1"
        ]
        assert "Source: Adzuna" in result["brief_markdown"]
    assert len(searches) == 2


def test_send_batches_merge_450_postings(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    batches = []
    postings = [posting(str(index)) for index in range(450)]

    def analyze(batch_id, items):
        batches.append((batch_id, len(items)))
        return BatchAnalysis(
            batch_id=batch_id, extractions=[extract_skills(item) for item in items]
        )

    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: (postings, 1),
        summary_writer=lambda metrics: (
            "The retrieved postings show demand for this role."
        ),
        batch_analyzer=analyze,
    )
    config = {"configurable": {"thread_id": str(uuid4())}, "max_concurrency": 3}
    graph.invoke(
        {
            "run_id": str(uuid4()),
            "owner_id": "test",
            "hiring_request": {"role": "Data Analyst", "location": "Bangalore"},
            "postings": [],
            "batch_analyses": [],
            "run_notes": [],
        },
        config,
    )
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["market_metrics"]["relevant_count"] == 450
    assert dict(result["market_metrics"]["top_skills"])["python"] == 450
    assert sum(size for _, size in batches) == 450
    assert all(size <= 100 for _, size in batches)


def test_failed_batch_is_disclosed(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: ([posting("job-1")], 1),
        summary_writer=lambda metrics: "Demand is visible in one posting.",
        batch_analyzer=lambda batch_id, postings: (_ for _ in ()).throw(
            RuntimeError("provider unavailable")
        ),
    )
    config = {"configurable": {"thread_id": str(uuid4())}}
    graph.invoke(
        {
            "run_id": str(uuid4()),
            "owner_id": "test",
            "hiring_request": {"role": "Data Analyst", "location": "Bangalore"},
            "postings": [],
            "batch_analyses": [],
            "run_notes": [],
        },
        config,
    )
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["market_brief"]["run_notes"]["failed_batches"] == ["0"]
    assert result["market_brief"]["run_notes"]["postings_analysed"] == 1
    assert dict(result["market_metrics"]["top_skills"])["python"] == 1
    assert result["market_brief"]["insights"][0]["confidence"] == "low"


def test_invalid_skill_does_not_discard_other_valid_open_vocabulary(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    item = {**posting("1"), "description": "JAX and PyTorch required"}
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: ([item], 1),
        batch_analyzer=lambda batch_id, posts: {
            "batch_id": batch_id,
            "extractions": [
                {
                    "posting_id": "1",
                    "skills": ["JAX", "Docker"],
                    "skill_evidence": {"jax": "JAX", "Docker": "Docker"},
                }
            ],
        },
    )
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    graph.invoke(
        {
            "hiring_request": {"role": "Data Analyst", "location": "Bangalore"},
            "postings": [],
        },
        cfg,
    )
    result = graph.invoke(Command(resume={"action": "approve"}), cfg)
    assert result["market_brief"]["recommendations"]["lead_skills"] == ["jax"]
    assert result["failed_batch_ids"] == ["0"]
    assert "rejected 1 unsupported" in result["brief_markdown"]
