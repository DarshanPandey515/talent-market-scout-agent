from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from talent_scout_agent.context import relevance, request_context, title_variants
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import JobPosting


def test_aliases_preferences_and_unknown_evidence():
    p = JobPosting(
        id="1", title="Machine Learning Engineer", company="A", location="India"
    )
    plan = {
        "title_variants": title_variants("ML engineer"),
        "work_mode": "remote",
        "seniority": "senior",
    }
    assert relevance(p, plan)[0]
    assert p.work_mode is None
    assert not relevance(p.model_copy(update={"seniority": "junior"}), plan)[0]
    assert not relevance(p, {**plan, "exclusions": ["machine learning"]})[0]
    raw = {"role": "Senior ML Engineer", "location": "Bangalore", "currency": "inr"}
    request = request_context(raw)
    assert request["raw_request"] == raw
    assert request["currency"] == "INR"
    assert request["seniority"] == "senior"


def test_remote_clarification_and_context_survive_resume():
    graph = build_graph(InMemorySaver(), search_executor=lambda plan, budget: ([], 1))
    config = {"configurable": {"thread_id": str(uuid4())}}
    raw = {
        "role": "ML engineer",
        "location": "Bangalore",
        "work_mode": "remote",
        "seniority": "senior",
        "currency": "INR",
    }
    result = graph.invoke({"hiring_request": raw, "postings": []}, config)
    assert "remote_scope" in result["__interrupt__"][0].value["questions"][0]
    result = graph.invoke(
        Command(resume={"remote_scope": "candidate_location"}), config
    )
    assert result["search_plan"]["currency"] == "INR"
    assert result["search_plan"]["seniority"] == "senior"
    assert result["raw_request"] == raw
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["hiring_request"]["remote_scope"] == "candidate_location"
    assert result["raw_request"] == raw


def test_plan_edits_change_effective_context_not_original_input():
    graph = build_graph(InMemorySaver(), search_executor=lambda plan, budget: ([], 1))
    config = {"configurable": {"thread_id": str(uuid4())}}
    raw = {"role": "Data Analyst", "location": "Bangalore", "currency": "USD"}
    result = graph.invoke({"hiring_request": raw, "postings": []}, config)
    plan = {**result["search_plan"], "currency": "INR", "seniority": "senior"}
    result = graph.invoke(Command(resume={"action": "edit", "plan": plan}), config)
    assert result["hiring_request"]["currency"] == "INR"
    assert result["hiring_request"]["seniority"] == "senior"
    assert result["hiring_request"]["raw_request"] == raw
    assert result["market_brief"]["request_context"]["currency"] == "INR"
