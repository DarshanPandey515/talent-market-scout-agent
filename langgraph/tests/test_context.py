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
    genai = p.model_copy(update={"title": "Generative AI Engineer"})
    assert relevance(genai, {"title_variants": title_variants("GenAI Engineer")})[0]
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
    assert result["__interrupt__"][0].value["kind"] == "plan_approval"
    assert result["search_plan"]["currency"] == "INR"
    assert result["search_plan"]["seniority"] == "senior"
    assert result["raw_request"] == raw
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["hiring_request"]["remote_scope"] == ""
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


def test_clear_request_does_not_require_optional_details():
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: ([], 1),
        request_interpreter=lambda request: {
            "role": "Data Analyst",
            "location": request["location"],
            "country_code": "in",
            "is_search_ready": True,
            "title_variants": ["Data Analyst"],
            "questions": [
                {
                    "field": "seniority",
                    "text": "What seniority?",
                    "reason": "Optional",
                    "necessity": "optional_preference",
                }
            ],
        },
    )
    result = graph.invoke(
        {
            "hiring_request": {"role": "Data Analyst", "location": "Bangalore"},
            "postings": [],
        },
        {"configurable": {"thread_id": str(uuid4())}},
    )
    assert result["__interrupt__"][0].value["kind"] == "plan_approval"


def test_interpreted_exclusions_and_semantic_evidence():
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: (
            [
                {
                    "id": "1",
                    "title": "LLM Developer",
                    "company": "A",
                    "location": "Bangalore",
                    "description": "Build generative AI systems with PyTorch",
                }
            ],
            1,
        ),
        request_interpreter=lambda request: {
            "role": "GenAI Engineer",
            "location": request["location"],
            "country_code": "in",
            "is_search_ready": True,
            "title_variants": ["Generative AI Engineer"],
            "exclusions": ["ML Engineer"],
        },
        relevance_evaluator=lambda postings, plan: {
            "decisions": [
                {
                    "posting_id": "1",
                    "relevant": True,
                    "reason": "Equivalent generative AI role",
                    "evidence": "Build generative AI systems",
                }
            ]
        },
        batch_analyzer=lambda batch_id, postings: {
            "batch_id": batch_id,
            "extractions": [
                {
                    "posting_id": "1",
                    "skills": ["PyTorch"],
                    "skill_evidence": {"PyTorch": "PyTorch"},
                }
            ],
        },
    )
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    result = graph.invoke(
        {
            "hiring_request": {
                "role": "GenAI Engineer not ML roles",
                "location": "Bangalore",
            },
            "postings": [],
        },
        cfg,
    )
    assert result["search_plan"]["exclusions"] == ["ML Engineer"]
    result = graph.invoke(Command(resume={"action": "approve"}), cfg)
    assert result["relevant_posting_ids"] == ["1"]
    assert result["market_brief"]["recommendations"]["lead_skills"] == ["pytorch"]


def test_reporting_preferences_cannot_become_required_job_keywords():
    from talent_scout_agent.context import constrain_interpretation

    request = request_context(
        {"role": "Data Analyst", "location": "Bangalore", "currency": "INR"}
    )
    result = constrain_interpretation(
        {
            "role": "Data Analyst",
            "inclusions": ["Data Analyst", "Bangalore", "INR", "invented"],
            "exclusions": ["ML"],
        },
        request,
    )
    assert result["inclusions"] == []
    assert result["exclusions"] == []


def test_target_and_retry_limit_remain_explicit(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "7")
    monkeypatch.setenv("MAX_BROADEN_ATTEMPTS", "20")
    searches = []
    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: (searches.append(plan) or [], 1),
    )
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    pending = graph.invoke(
        {
            "hiring_request": {"role": "Data Analyst", "location": "Bangalore"},
            "postings": [],
        },
        cfg,
    )
    assert pending["search_plan"]["target_postings"] == 7
    result = graph.invoke(
        Command(
            resume={
                "action": "edit",
                "plan": {**pending["search_plan"], "target_postings": 12},
            }
        ),
        cfg,
    )
    assert len(searches) == 3
    assert result["broaden_attempt_count"] == 2
    assert result["market_brief"]["search_context"]["target_postings"] == 12


def test_clarified_role_is_not_added_to_original_exclusions():
    from talent_scout_agent.context import constrain_interpretation

    request = request_context(
        {
            "role": "GenAI Engineer",
            "location": "Bangalore",
            "raw_request": {"role": "AI or GenAI, not ML roles"},
        }
    )
    result = constrain_interpretation(
        {"role": "GenAI Engineer", "exclusions": ["ML Engineer", "GenAI Engineer"]},
        request,
    )
    assert result["exclusions"] == ["ML Engineer"]


def test_inferred_country_is_explained_without_rewriting_original_request():
    graph = build_graph(InMemorySaver(), search_executor=lambda plan, budget: ([], 1))
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    raw = {"role": "Data Analyst", "location": "Bangalore"}
    pending = graph.invoke({"hiring_request": raw, "postings": []}, cfg)
    assert pending["hiring_request"]["country_code"] == "in"
    assert pending["hiring_request"]["raw_request"] == raw
    assert pending["search_plan"]["country_source"] == "location_inference"
    result = graph.invoke(Command(resume={"action": "approve"}), cfg)
    assert "inferred from Bangalore" in result["brief_markdown"]
