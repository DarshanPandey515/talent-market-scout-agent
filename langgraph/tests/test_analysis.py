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
