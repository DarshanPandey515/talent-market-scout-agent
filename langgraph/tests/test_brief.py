from talent_scout_agent.analysis import compute_metrics, extract_skills
from talent_scout_agent.brief import build_brief, default_summary, render_markdown
from talent_scout_agent.schemas import JobPosting


def report(count=0, failed=False):
    postings = [
        JobPosting(
            id=str(i),
            title="ML Engineer",
            company=f"Company {i}",
            location="Bangalore",
            description="PyTorch and Python",
            salary_min=100,
            salary_max=200,
            salary_is_predicted=False,
            salary_currency="INR",
            salary_period="year",
        )
        for i in range(count)
    ]
    ids = [p.id for p in postings]
    extractions = [extract_skills(p) for p in postings]
    metrics = compute_metrics(postings, ids, extractions)
    brief = build_brief(
        {"role": "ML Engineer", "location": "Bangalore", "currency": "USD"},
        postings,
        ids,
        metrics,
        [
            "Question: Which role?",
            "Answer: ML Engineer",
            "Search: expanded age window to 60 days",
            "Error: provider timeout",
        ],
        ["0"] if failed else [],
        default_summary(metrics),
        extractions,
    )
    return brief, metrics


def test_zero_evidence_is_not_favourable():
    brief, metrics = report()
    assert brief.hiring_outlook.label == "Competitive"
    assert not brief.hiring_outlook.evidence_sufficient
    assert "Insufficient comparable" in brief.hiring_outlook.reason
    assert "unassessed" in brief.hiring_outlook.reason
    assert brief.recommendations.salary_band.low is None
    assert "Insufficient evidence" in render_markdown(brief, metrics)


def test_failures_do_not_downgrade_independent_counts_and_exports_are_complete():
    brief, metrics = report(50, failed=True)
    assert brief.insights[0].confidence == "high"
    assert brief.insights[1].confidence == "low"
    assert brief.metrics.pay_disclosure_share == 1
    markdown = render_markdown(brief, metrics)
    for value in [
        "ML Engineer",
        "Bangalore",
        "Company 49",
        "100.0%",
        "Question: Which role?",
        "Answer: ML Engineer",
        "Search: expanded age window to 60 days",
        "Error: provider timeout",
        "Postings analysed: 50",
        "49",
    ]:
        assert value in markdown
    assert len(brief.insights[0].evidence_posting_ids) == 50
    assert "Requested reporting currency USD" in markdown


def test_interpretation_cannot_invent_claims_or_skills():
    import pytest
    from talent_scout_agent.brief import apply_interpretation, interpretation_facts

    brief, _ = report(12)
    facts = interpretation_facts(brief)
    selection = {
        "summary_fact_ids": [0, 1],
        "recommendation_fact_ids": [0],
        "suggested_title": "ML Engineer",
        "lead_skills": ["python"],
    }
    from talent_scout_agent.skills import classify_candidates

    brief = classify_candidates(brief)
    result = apply_interpretation(brief, selection, facts, ["ML Engineer"])
    assert facts[0] in result.summary
    with pytest.raises(ValueError):
        apply_interpretation(
            brief, {**selection, "lead_skills": ["invented"]}, facts, ["ML Engineer"]
        )
    with pytest.raises(ValueError):
        apply_interpretation(
            brief, {**selection, "summary_fact_ids": [999]}, facts, ["ML Engineer"]
        )


def test_date_selected_sample_does_not_establish_hiring_difficulty():
    brief, metrics = report(50)
    from talent_scout_agent.brief import build_brief, default_summary
    from talent_scout_agent.schemas import MarketMetrics

    selected = MarketMetrics.model_validate(
        {**metrics.model_dump(), "recent_30_count": 49, "distinct_employer_count": 44}
    )
    result = build_brief(
        brief.request_context,
        [
            JobPosting(
                id=str(i),
                title="ML Engineer",
                company=f"Employer {i}",
                location="Bangalore",
            )
            for i in range(50)
        ],
        [str(i) for i in range(50)],
        selected,
        [],
        [],
        default_summary(selected),
        [],
        {"max_days_old": 30, "search_history": [{"provider_matching_count": 197}]},
    )
    assert result.hiring_outlook.label == "Competitive"
    assert not result.hiring_outlook.evidence_sufficient
    assert "197" in " ".join(result.run_notes.assumptions)
    assert "not independent evidence" in " ".join(result.run_notes.assumptions)
    assert "comparative demand benchmark" in " ".join(result.run_notes.assumptions)


def test_exports_retain_skill_excerpts_dates_and_recommendation_confidence():
    from datetime import UTC, datetime

    from talent_scout_agent.context import evaluate_posting

    posting = JobPosting(
        id="ai",
        title="AI Engineer",
        company="Employer",
        location="Bangalore",
        description="Experience with AI and artificial intelligence is required.",
        created=datetime(2026, 12, 13, tzinfo=UTC),
    )
    extraction = extract_skills(posting)
    plan = {
        "title_variants": ["AI Engineer"],
        "location": "Bangalore",
        "country_code": "in",
        "work_mode": "remote",
        "remote_scope": "global",
    }
    decisions = [evaluate_posting(posting, plan)]
    metrics = compute_metrics(
        [posting], ["ai"], [extraction], relevance_decisions=decisions
    )
    brief = build_brief(
        {
            "role": "AI Engineer",
            "location": "Bangalore",
            "work_mode": "remote",
            "remote_scope": "global",
        },
        [posting],
        ["ai"],
        metrics,
        [],
        ["0"],
        default_summary(metrics),
        [extraction],
        plan,
        decisions,
    )
    assert brief.insights[1].evidence_count == 1
    assert brief.insights[1].evidence_excerpts[0]["quote"] in posting.description
    assert brief.sources[0]["created"] == "2026-12-13T00:00:00+00:00"
    markdown = render_markdown(brief, metrics)
    for value in [
        "Confirmed preference matches: 0",
        "Unknown preference compatibility among role-relevant postings: 1",
        "Lead skills (low confidence)",
        "2026-12-13",
        "AI and artificial intelligence",
        "matched variant: AI Engineer",
        "not a global remote search",
    ]:
        assert value in markdown
    assert "full sample" not in brief.summary


def test_markdown_rejects_a_different_metrics_object():
    import pytest

    brief, metrics = report(1)
    with pytest.raises(ValueError, match="validated report"):
        render_markdown(brief, metrics.model_copy(update={"relevant_count": 99}))
