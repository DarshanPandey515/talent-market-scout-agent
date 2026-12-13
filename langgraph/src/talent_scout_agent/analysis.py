import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from statistics import median

from .context import words
from .schemas import JobPosting, MarketMetrics, PostingExtraction

SKILL_ALIASES = {
    "artificial intelligence": (r"\b(?:ai|artificial intelligence)\b",),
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
    "kubernetes": (r"\b(?:kubernetes|k8s)\b",),
    "pytorch": (r"\bpytorch\b",),
    "tensorflow": (r"\btensorflow\b",),
    "scikit-learn": (r"\b(?:scikit[- ]learn|sklearn)\b",),
    "rag": (r"\b(?:rag|retrieval[- ]augmented generation)\b",),
    "llm": (r"\b(?:llms?|large language models?)\b",),
    "embeddings": (r"\bembeddings?\b",),
    "fine-tuning": (r"\bfine[- ]tuning\b",),
}


def normalize_skill(skill: str) -> str:
    skill = skill.strip().lower()
    return next(
        (
            name
            for name, patterns in SKILL_ALIASES.items()
            if any(re.fullmatch(pattern, skill) for pattern in patterns)
        ),
        skill,
    )


def supported_skill(skill: str, text: str) -> bool:
    patterns = SKILL_ALIASES.get(skill, (r"(?<!\w)" + re.escape(skill) + r"(?!\w)",))
    for pattern in patterns:
        for match in re.finditer(pattern, text.lower()):
            before = text[max(0, match.start() - 35) : match.start()].lower()
            after = text[match.end() : match.end() + 30].lower()
            if re.search(
                r"(?:no|without|not|does not require|not required[: ]*)\s*$", before
            ) or re.match(r"\s+(?:is |experience is )?not (?:required|needed)", after):
                continue
            return True
    return False


def skill_excerpt(skill: str, text: str) -> str:
    patterns = SKILL_ALIASES.get(skill, (r"(?<!\w)" + re.escape(skill) + r"(?!\w)",))
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            start = max(0, match.start() - 48)
            end = min(len(text), max(match.end(), start + 160))
            return text[start:end]
    return ""


def validate_extraction(
    extraction: PostingExtraction, posting: JobPosting
) -> PostingExtraction:
    evidence = {}
    quotes = {
        normalize_skill(key): value for key, value in extraction.skill_evidence.items()
    }
    for original in extraction.skills:
        skill = normalize_skill(original)
        if not skill:
            raise ValueError("Skill name must not be empty")
        if words(skill) in {
            words(posting.title),
            words(posting.company),
            words(posting.location),
        }:
            raise ValueError("Posting labels are not skill requirements")
        quote = quotes.get(skill, "")
        if not quote:
            raise ValueError("Skill extraction requires a supporting quote")
        if (
            quote.casefold() not in posting.description.casefold()
            or not supported_skill(skill, quote)
        ):
            raise ValueError("Skill evidence does not support the extracted skill")
        if not supported_skill(skill, posting.description):
            raise ValueError("Skill requirement is negated")
        evidence[skill] = skill_excerpt(skill, posting.description)
    return extraction.model_copy(
        update={"skills": list(evidence), "skill_evidence": evidence}
    )


def extract_skills(posting: JobPosting) -> PostingExtraction:
    skills = [
        name for name in SKILL_ALIASES if supported_skill(name, posting.description)
    ]
    return PostingExtraction(
        posting_id=posting.id,
        skills=skills,
        skill_evidence={
            name: skill_excerpt(name, posting.description) for name in skills
        },
    )


def is_relevant(posting: JobPosting, titles: list[str]) -> bool:
    title_words = set(words(posting.title).split())
    return any(set(words(title).split()) <= title_words for title in titles)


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
    preferred_currency: str = "",
    relevance_decisions: list[dict] | None = None,
) -> MarketMetrics:
    now = now or datetime.now(UTC)
    role_decisions = [
        item for item in relevance_decisions or [] if item.get("role_relevant")
    ]
    preference_counts = Counter(
        item["preference_compatibility"]["status"] for item in role_decisions
    )
    relevant = [posting for posting in postings if posting.id in set(relevant_ids)]
    employers = Counter(
        posting.company
        for posting in relevant
        if posting.company and posting.company != "Unknown"
    )
    skills_by_posting = {}
    for extraction in extractions:
        if extraction.posting_id in set(relevant_ids):
            skills_by_posting.setdefault(extraction.posting_id, set()).update(
                normalize_skill(value) for value in extraction.skills if value.strip()
            )
    skills = Counter(skill for values in skills_by_posting.values() for skill in values)
    salary_values = []
    ambiguous_count = 0
    predicted_count = 0
    unknown_count = 0
    disclosed_count = 0
    currency_period = Counter(
        (posting.salary_currency, posting.salary_period)
        for posting in relevant
        if posting.salary_currency
        and posting.salary_period
        and posting.salary_is_predicted is False
        and posting.salary_min is not None
        and posting.salary_max is not None
        and posting.salary_min <= posting.salary_max
        and (not preferred_currency or posting.salary_currency == preferred_currency)
    )
    comparable = (
        currency_period.most_common(1)[0][0] if currency_period else (None, None)
    )
    for posting in relevant:
        if posting.salary_is_predicted:
            predicted_count += 1
        elif posting.salary_is_predicted is None:
            unknown_count += 1
        elif posting.salary_min is not None or posting.salary_max is not None:
            disclosed_count += 1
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
        role_relevant_count=len(role_decisions)
        if relevance_decisions is not None
        else len(relevant),
        confirmed_preference_match_count=preference_counts["match"],
        preference_conflict_count=preference_counts["conflict"],
        unknown_preference_count=preference_counts["unknown"],
        preferences_not_requested_count=preference_counts["not_requested"]
        if relevance_decisions is not None
        else len(relevant),
        analysis_as_of=now.isoformat(),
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
        salary_disclosed_count=disclosed_count,
        salary_unknown_count=unknown_count,
        pay_disclosure_share=round(disclosed_count / len(relevant), 4)
        if relevant
        else 0,
        analysed_count=len(
            {
                item.posting_id
                for item in extractions
                if item.posting_id in set(relevant_ids)
            }
        ),
        salary_ambiguous_count=ambiguous_count,
        salary_predicted_count=predicted_count,
        salary_median=round(median(salary_values), 2) if salary_values else None,
        salary_p25=percentile(salary_values, 0.25) if salary_values else None,
        salary_p75=percentile(salary_values, 0.75) if salary_values else None,
        salary_currency=comparable[0] if salary_values else None,
        salary_period=comparable[1] if salary_values else None,
    )
