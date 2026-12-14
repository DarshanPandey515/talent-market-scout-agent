import pytest
from pydantic import ValidationError
from talent_scout_agent.analysis import compute_metrics, extract_skills
from talent_scout_agent.brief import (
    apply_interpretation,
    build_brief,
    default_summary,
    interpretation_facts,
)
from talent_scout_agent.schemas import HiringOutlook, JobPosting, PostingExtraction
from talent_scout_agent.skills import classify_candidates


def brief_for(terms):
    text = "Required capabilities and context: " + ", ".join(terms)
    posting = JobPosting(
        id="1",
        title="Professional",
        company="Employer",
        location="Texas",
        description=text,
    )
    extraction = PostingExtraction(
        posting_id="1", skills=terms, skill_evidence={s: s for s in terms}
    )
    metrics = compute_metrics([posting], ["1"], [extraction])
    return build_brief(
        {"role": "Professional", "location": "Texas"},
        [posting],
        ["1"],
        metrics,
        [],
        [],
        default_summary(metrics),
        [extraction],
    )


def test_domains_retained_but_only_evidenced_capabilities_recommended():
    categories = {
        "artificial intelligence": "domain_context",
        "healthcare": "domain_context",
        "python": "tool",
        "medical coding": "professional_competency",
        "accounting standards": "professional_competency",
    }
    brief = brief_for(list(categories))

    def classifier(payload):
        return {
            "candidates": [
                {
                    "canonical_name": p["canonical_name"],
                    "category": categories[p["canonical_name"]],
                    "confidence": "low",
                    "evidence_posting_ids": ["1"],
                }
                for p in payload
            ]
        }

    brief = classify_candidates(brief, classifier)
    assert brief.recommendations.lead_skills == [
        "accounting standards",
        "medical coding",
        "python",
    ]
    assert len(brief.skill_candidates) == 5
    assert all(c["evidence"] for c in brief.skill_candidates)
    assert brief.recommendations.lead_skills_confidence == "low"
    facts = interpretation_facts(brief)
    with pytest.raises(ValueError):
        apply_interpretation(
            brief,
            {
                "summary_fact_ids": [0, 1],
                "recommendation_fact_ids": [0],
                "suggested_title": "Professional",
                "lead_skills": ["artificial intelligence"],
            },
            facts,
            ["Professional"],
        )


def test_failed_classification_does_not_rank_by_frequency():
    brief = classify_candidates(
        brief_for(["artificial intelligence", "python"]),
        lambda _: (_ for _ in ()).throw(RuntimeError("offline")),
    )
    assert brief.recommendations.lead_skills == []
    assert all(c["category"] == "unknown" for c in brief.skill_candidates)
    assert brief.run_notes.provider_errors


def test_partial_classification_preserves_unknowns():
    brief = classify_candidates(
        brief_for(["healthcare", "medical coding"]),
        lambda _: {
            "candidates": [
                {
                    "canonical_name": "medical coding",
                    "category": "professional_competency",
                    "confidence": "medium",
                    "evidence_posting_ids": ["1"],
                }
            ]
        },
    )
    assert brief.recommendations.lead_skills == ["medical coding"]
    assert (
        next(c for c in brief.skill_candidates if c["canonical_name"] == "healthcare")[
            "category"
        ]
        == "unknown"
    )


@pytest.mark.parametrize(
    "reason", ["x" * 161, "word " * 26, "First\nSecond", "First\rSecond", "   "]
)
def test_outlook_constraints(reason):
    with pytest.raises(ValidationError):
        HiringOutlook(label="Competitive", reason=reason, evidence_sufficient=False)


def test_ai_alias_is_counted_once_before_classification():
    posting = JobPosting(
        id="1",
        title="Engineer",
        company="A",
        location="Texas",
        description="AI and artificial intelligence",
    )
    extraction = extract_skills(posting)
    metrics = compute_metrics([posting], ["1"], [extraction])
    assert dict(metrics.top_skills)["artificial intelligence"] == 1
