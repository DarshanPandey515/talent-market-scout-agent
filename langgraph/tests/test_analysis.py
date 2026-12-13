from datetime import UTC, datetime

from talent_scout_agent.analysis import compute_metrics, extract_skills
from talent_scout_agent.schemas import JobPosting


def test_salary_comparability_and_skill_counts():
    now = datetime(2026, 12, 13, tzinfo=UTC)
    postings = [
        JobPosting(
            id="1",
            title="Data Analyst",
            company="A",
            location="Bangalore",
            description="Python, PostgreSQL and Python",
            created=now,
            salary_min=100,
            salary_max=200,
            salary_is_predicted=False,
            salary_currency="INR",
            salary_period="year",
        ),
        JobPosting(
            id="2",
            title="Data Analyst",
            company="B",
            location="Bangalore",
            description="psql",
            created=now,
            salary_min=200,
            salary_max=300,
            salary_is_predicted=False,
            salary_currency="INR",
            salary_period="year",
        ),
        JobPosting(
            id="3",
            title="Data Analyst",
            company="B",
            location="Bangalore",
            description="SQL",
            created=now,
            salary_min=300,
            salary_max=400,
            salary_currency="INR",
            salary_period="year",
            salary_is_predicted=True,
        ),
        JobPosting(
            id="4",
            title="Data Analyst",
            company="C",
            location="Bangalore",
            description="Excel",
            created=now,
            salary_min=100,
            salary_max=200,
            salary_is_predicted=False,
            salary_currency="INR",
        ),
    ]
    metrics = compute_metrics(
        postings,
        [item.id for item in postings],
        [extract_skills(item) for item in postings],
        now=now,
    )
    assert metrics.relevant_count == 4
    assert metrics.top_skills[0] == ("postgresql", 2)
    assert metrics.salary_sample_size == 2
    assert metrics.salary_median == 200
    assert metrics.salary_predicted_count == 1
    assert metrics.salary_ambiguous_count == 1


def test_open_skills_evidence_aliases_and_negation():
    import pytest
    from talent_scout_agent.analysis import validate_extraction
    from talent_scout_agent.schemas import PostingExtraction

    posting = JobPosting(
        id="x",
        title="ML Engineer",
        company="A",
        location="India",
        description="PyTorch, TensorFlow, sklearn, Postgres, PostgreSQL, RAG and JAX. No Python required.",
    )
    extraction = PostingExtraction(
        posting_id="x",
        skills=["PyTorch", "JAX", "Postgres", "PostgreSQL"],
        skill_evidence={
            name: posting.description
            for name in ["PyTorch", "JAX", "Postgres", "PostgreSQL"]
        },
    )
    validated = validate_extraction(extraction, posting)
    assert validated.skills == ["pytorch", "jax", "postgresql"]
    assert "python" not in extract_skills(posting).skills
    with pytest.raises(ValueError):
        validate_extraction(
            PostingExtraction(
                posting_id="x", skills=["Docker"], skill_evidence={"Docker": "Docker"}
            ),
            posting,
        )


def test_salary_flags_disclosure_and_preferred_currency():
    from talent_scout_agent.adzuna import normalize_posting, parse_prediction_flag

    assert [
        parse_prediction_flag(x)
        for x in ["0", 0, False, "false", "1", 1, True, None, "unknown"]
    ] == [False, False, False, False, True, True, True, None, None]
    postings = [
        normalize_posting(
            {
                "id": str(i),
                "salary_min": 100,
                "salary_max": 200,
                "salary_is_predicted": flag,
            },
            "in",
        )
        for i, flag in enumerate(["0", "1", None])
    ]
    metrics = compute_metrics(
        postings, [p.id for p in postings], [], preferred_currency="USD"
    )
    assert metrics.salary_sample_size == 0
    assert metrics.salary_disclosed_count == 1
    assert metrics.salary_predicted_count == 1
    assert metrics.salary_unknown_count == 1
    assert metrics.pay_disclosure_share == 0.3333


def test_role_and_employer_labels_are_not_recommended_as_skills():
    import pytest
    from talent_scout_agent.analysis import validate_extraction
    from talent_scout_agent.schemas import PostingExtraction

    posting = JobPosting(
        id="1",
        title="Blockchain Reference Data Analyst",
        company="Example Employer",
        location="Bangalore",
        description="Blockchain Reference Data Analyst at Example Employer. Python required.",
    )
    for label in [posting.title, posting.company]:
        with pytest.raises(ValueError, match="labels"):
            validate_extraction(
                PostingExtraction(
                    posting_id="1", skills=[label], skill_evidence={label: label}
                ),
                posting,
            )


def test_skill_aliases_count_once_per_posting_across_extractions():
    from talent_scout_agent.schemas import PostingExtraction

    posting = JobPosting(
        id="ai",
        title="AI Engineer",
        company="A",
        location="India",
        description="AI and artificial intelligence, Python",
    )
    extractions = [
        PostingExtraction(posting_id="ai", skills=["AI", "Artificial Intelligence"]),
        PostingExtraction(posting_id="ai", skills=["artificial intelligence"]),
    ]
    metrics = compute_metrics([posting], ["ai"], extractions)
    assert metrics.top_skills == [("artificial intelligence", 1)]
    assert metrics.analysed_count == 1


def test_export_excerpt_uses_a_non_negated_skill_occurrence():
    from talent_scout_agent.analysis import skill_excerpt

    text = (
        "Python is not required. "
        + "Unrelated background. " * 10
        + "Python required for this position."
    )
    excerpt = skill_excerpt("python", text)
    assert excerpt in text
    assert "Python required" in excerpt
    assert "Python is not required" not in excerpt
    assert len(excerpt) <= 160
