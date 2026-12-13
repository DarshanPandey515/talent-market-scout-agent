import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from statistics import median

from .schemas import JobPosting, MarketMetrics, PostingExtraction

SKILL_ALIASES = {
    "python": (r"\bpython\b",),
    "sql": (r"\bsql\b",),
    "postgresql": (r"\bpostgres(?:ql)?\b", r"\bpsql\b"),
    "excel": (r"\bexcel\b",),
    "tableau": (r"\btableau\b",),
    "power bi": (r"\bpower\s*bi\b",),
    "react": (r"\breact(?:\.js)?\b",),
    "typescript": (r"\btypescript\b",),
    "aws": (r"\baws\b",),
    "docker": (r"\bdocker\b",),
    "kubernetes": (r"\bkubernetes\b",),
}


def extract_skills(posting: JobPosting) -> PostingExtraction:
    text = posting.description.lower()
    return PostingExtraction(
        posting_id=posting.id,
        skills=[
            name
            for name, patterns in SKILL_ALIASES.items()
            if any(re.search(pattern, text) for pattern in patterns)
        ],
    )


def is_relevant(posting: JobPosting, titles: list[str]) -> bool:
    title_words = set(re.findall(r"\w+", posting.title.lower()))
    return any(
        set(re.findall(r"\w+", title.lower())) <= title_words for title in titles
    )


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    weight = position - lower
    return round(
        ordered[lower] * (1 - weight)
        + ordered[min(lower + 1, len(ordered) - 1)] * weight,
        2,
    )


def compute_metrics(
    postings: list[JobPosting],
    relevant_ids: list[str],
    extractions: list[PostingExtraction],
    now: datetime | None = None,
) -> MarketMetrics:
    now = now or datetime.now(UTC)
    relevant = [posting for posting in postings if posting.id in set(relevant_ids)]
    employers = Counter(posting.company for posting in relevant if posting.company)
    skills = Counter(
        skill
        for extraction in extractions
        if extraction.posting_id in set(relevant_ids)
        for skill in set(extraction.skills)
    )
    salary_values = []
    ambiguous_count = 0
    predicted_count = 0
    currency_period = Counter(
        (posting.salary_currency, posting.salary_period)
        for posting in relevant
        if posting.salary_currency
        and posting.salary_period
        and not posting.salary_is_predicted
    )
    comparable = (
        currency_period.most_common(1)[0][0] if currency_period else (None, None)
    )
    for posting in relevant:
        if posting.salary_is_predicted:
            predicted_count += 1
        elif posting.salary_min is not None or posting.salary_max is not None:
            if (
                posting.salary_min is not None
                and posting.salary_max is not None
                and posting.salary_min <= posting.salary_max
                and (posting.salary_currency, posting.salary_period) == comparable
                and all(comparable)
            ):
                salary_values.append((posting.salary_min + posting.salary_max) / 2)
            else:
                ambiguous_count += 1

    def recent(days: int) -> int:
        return sum(
            bool(
                posting.created
                and now - timedelta(days=days)
                <= posting.created.replace(tzinfo=posting.created.tzinfo or UTC)
                <= now
            )
            for posting in relevant
        )

    return MarketMetrics(
        retrieved_count=len(postings),
        relevant_count=len(relevant),
        recent_7_count=recent(7),
        recent_14_count=recent(14),
        recent_30_count=recent(30),
        distinct_employer_count=len(employers),
        top_employers=sorted(employers.items(), key=lambda item: (-item[1], item[0]))[
            :10
        ],
        top_skills=sorted(skills.items(), key=lambda item: (-item[1], item[0]))[:10],
        salary_sample_size=len(salary_values),
        salary_ambiguous_count=ambiguous_count,
        salary_predicted_count=predicted_count,
        salary_median=round(median(salary_values), 2) if salary_values else None,
        salary_p25=percentile(salary_values, 0.25) if salary_values else None,
        salary_p75=percentile(salary_values, 0.75) if salary_values else None,
        salary_currency=comparable[0] if salary_values else None,
        salary_period=comparable[1] if salary_values else None,
    )
