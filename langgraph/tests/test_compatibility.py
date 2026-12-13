from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from talent_scout_agent.context import evaluate_posting
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import JobPosting


def job(title, **kwargs):
    return JobPosting(
        id=title, title=title, company="A", location="Bangalore", **kwargs
    )


@pytest.mark.parametrize(
    "title",
    [
        "Director - AI Engineer",
        "Manager - AI Engineer",
        "Director - AI Engineering",
        "Manager - AI Engineering",
        "Principal AI Engineer",
        "Staff AI Engineer",
        "Lead AI Engineer",
        "Senior AI Engineer",
    ],
)
def test_fresher_seniority_conflicts_independent_of_title_variant(title):
    result = evaluate_posting(
        job(title), {"title_variants": ["AI Engineer"], "seniority": "Fresher"}
    )
    assert result["role_relevant"]
    assert not result["relevant"]
    assert result["preference_compatibility"]["seniority"]["status"] == "conflict"
    assert result["preference_compatibility"]["seniority"]["evidence"]


def test_intern_matches_fresher_and_missing_level_remains_unknown():
    plan = {"title_variants": ["AI Engineer"], "seniority": "Fresher"}
    assert (
        evaluate_posting(job("AI Engineering Intern"), plan)[
            "preference_compatibility"
        ]["seniority"]["status"]
        == "match"
    )
    unknown = evaluate_posting(job("AI Engineer"), plan)
    assert unknown["relevant"]
    assert unknown["preference_compatibility"]["seniority"]["status"] == "unknown"


def test_global_remote_requires_explicit_evidence_and_preserves_unknown():
    plan = {
        "title_variants": ["AI Engineer"],
        "work_mode": "remote",
        "remote_scope": "global",
        "country_code": "in",
    }
    unknown = evaluate_posting(job("AI Engineer"), plan)
    assert unknown["role_relevant"] and unknown["relevant"]
    assert unknown["preference_compatibility"]["status"] == "unknown"
    confirmed = evaluate_posting(
        job(
            "AI Engineer", description="Fully remote. Work from anywhere in the world."
        ),
        plan,
    )
    assert confirmed["preference_compatibility"]["status"] == "match"
    restricted = evaluate_posting(
        job(
            "AI Engineer",
            description="Fully remote. Candidates must be based in India.",
        ),
        plan,
    )
    assert (
        restricted["preference_compatibility"]["candidate_eligibility"]["status"]
        == "not_eligible"
    )
    assert not restricted["relevant"]
    candidate = evaluate_posting(
        job(
            "AI Engineer",
            description="Fully remote. Candidates must be based in India.",
        ),
        {**plan, "remote_scope": "candidate_location"},
    )
    assert candidate["preference_compatibility"]["status"] == "match"


def test_literal_decision_retains_approved_variant_and_title_evidence():
    result = evaluate_posting(
        job("Senior Data Governance Analyst"),
        {"title_variants": ["Data Analyst", "Data Governance Analyst"]},
    )
    assert result["matched_title"] == "Data Governance Analyst"
    assert result["evidence"] == {
        "field": "title",
        "quote": "Senior Data Governance Analyst",
    }
    assert result["matching_rule"] == "approved_title_variant"


def test_semantic_model_cannot_override_explicit_seniority_conflict(monkeypatch):
    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")

    def semantic(*args):
        pytest.fail("Known seniority conflict must not be sent for semantic override")

    graph = build_graph(
        InMemorySaver(),
        search_executor=lambda plan, budget: (
            [job("Director AI Developer").model_dump()],
            1,
        ),
        relevance_evaluator=semantic,
    )
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    pending = graph.invoke(
        {
            "hiring_request": {
                "role": "AI Engineer",
                "location": "Bangalore",
                "seniority": "Fresher",
            },
            "postings": [],
        },
        cfg,
    )
    assert pending["__interrupt__"][0].value["kind"] == "plan_approval"
    result = graph.invoke(Command(resume={"action": "approve"}), cfg)
    assert result["relevant_posting_ids"] == []


def test_role_and_preference_denominators_are_disjoint():
    from talent_scout_agent.analysis import compute_metrics

    plan = {
        "title_variants": ["AI Engineer"],
        "seniority": "Fresher",
        "work_mode": "remote",
        "remote_scope": "global",
        "country_code": "in",
    }
    postings = [
        job(
            "AI Engineering Intern",
            description="Fully remote, work from anywhere in the world",
        ),
        job("AI Engineer"),
        job("Director AI Engineer"),
        job("Civil Engineer"),
    ]
    decisions = [evaluate_posting(posting, plan) for posting in postings]
    ids = [item["posting_id"] for item in decisions if item["relevant"]]
    metrics = compute_metrics(postings, ids, [], relevance_decisions=decisions)
    assert metrics.role_relevant_count == 3
    assert metrics.relevant_count == 2
    assert metrics.confirmed_preference_match_count == 1
    assert metrics.unknown_preference_count == 1
    assert metrics.preference_conflict_count == 1
    assert metrics.preferences_not_requested_count == 0


def test_arrangement_title_evidence_and_canonical_entry_level():
    plan = {
        "title_variants": ["AI Engineer"],
        "seniority": "entry",
        "work_mode": "remote",
    }
    confirmed = evaluate_posting(job("AI Engineer (Remote)", seniority="entry"), plan)
    assert confirmed["preference_compatibility"]["seniority"]["status"] == "match"
    assert (
        confirmed["preference_compatibility"]["work_arrangement"]["status"] == "match"
    )
    negative = evaluate_posting(
        job("AI Engineer", description="No remote position is available."), plan
    )
    assert (
        negative["preference_compatibility"]["work_arrangement"]["status"] == "conflict"
    )
    assert not negative["relevant"]


@pytest.mark.parametrize(
    "description",
    [
        "Fully remote. We serve customers globally.",
        "Fully remote. This role is not available to candidates worldwide.",
    ],
)
def test_global_marketing_and_negation_do_not_confirm_eligibility(description):
    result = evaluate_posting(
        job("AI Engineer", description=description),
        {
            "title_variants": ["AI Engineer"],
            "work_mode": "remote",
            "remote_scope": "global",
            "country_code": "in",
        },
    )
    assert (
        result["preference_compatibility"]["candidate_eligibility"]["status"]
        == "unknown"
    )
