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
    assert "Insufficient evidence" in brief.hiring_outlook.reason
    assert "placeholder" in brief.hiring_outlook.reason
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
