from .schemas import (
    HiringOutlook,
    Insight,
    JobPosting,
    MarketBrief,
    MarketMetrics,
    PostingExtraction,
    Recommendations,
    RunNotes,
    SalaryBand,
)


def default_summary(metrics: MarketMetrics) -> str:
    return (
        f"The search found {metrics.relevant_count} relevant jobs among "
        f"{metrics.retrieved_count} retrieved postings. "
        f"{metrics.recent_30_count} relevant jobs were posted in the past 30 days "
        f"by {metrics.distinct_employer_count} distinct employers. "
        + (
            f"The comparable salary sample contains {metrics.salary_sample_size} postings."
            if metrics.salary_sample_size
            else "Comparable salary data was unavailable for this sample."
        )
    )


def confidence(count: int, has_failure: bool = False) -> str:
    if has_failure or count < 10:
        return "low"
    return "high" if count >= 30 else "medium"


def build_brief(
    request: dict,
    postings: list[JobPosting],
    relevant_ids: list[str],
    metrics: MarketMetrics,
    notes: list[str],
    failed_batches: list[str],
    interpretation: str,
    extractions: list[PostingExtraction],
) -> MarketBrief:
    relevant = [posting for posting in postings if posting.id in set(relevant_ids)]
    ids = [posting.id for posting in relevant]
    label = (
        "Hard to fill"
        if metrics.relevant_count >= 30 and metrics.distinct_employer_count >= 15
        else "Competitive"
        if metrics.relevant_count >= 10
        else "Favourable"
    )
    reason = f"Demand-side indicator from {metrics.relevant_count} relevant postings across {metrics.distinct_employer_count} employers; candidate supply is not measured."
    band = SalaryBand(
        low=metrics.salary_p25,
        high=metrics.salary_p75,
        median=metrics.salary_median,
        currency=metrics.salary_currency,
        period=metrics.salary_period,
        sample_size=metrics.salary_sample_size,
    )
    insights = [
        Insight(
            statement=f"{metrics.relevant_count} relevant jobs were found; {metrics.recent_30_count} were posted within 30 days.",
            confidence=confidence(metrics.relevant_count, bool(failed_batches)),
            evidence_count=len(ids),
            evidence_posting_ids=ids,
        )
    ]
    if metrics.top_skills:
        skill = metrics.top_skills[0][0]
        supporting = [
            extraction.posting_id
            for extraction in extractions
            if skill in extraction.skills and extraction.posting_id in set(ids)
        ]
        insights.append(
            Insight(
                statement=f"{skill} appears in {metrics.top_skills[0][1]} analysed posting snippets.",
                confidence=confidence(len(supporting), bool(failed_batches)),
                evidence_count=len(supporting),
                evidence_posting_ids=supporting,
            )
        )
    brief = MarketBrief(
        summary=interpretation,
        insights=insights,
        recommendations=Recommendations(
            suggested_title=request["role"],
            salary_band=band,
            lead_skills=[skill for skill, _ in metrics.top_skills[:5]],
        ),
        hiring_outlook=HiringOutlook(label=label, reason=reason),
        run_notes=RunNotes(
            questions_and_answers=[
                note for note in notes if note.startswith("Answer:")
            ],
            postings_retrieved=metrics.retrieved_count,
            postings_analysed=len(extractions),
            failed_batches=failed_batches,
            assumptions=[note for note in notes if note.startswith("Assumption:")],
            search_changes=[note for note in notes if note.startswith("Search:")],
            provider_errors=[note for note in notes if note.startswith("Error:")],
        ),
    )
    valid_ids = {posting.id for posting in postings}
    for insight in brief.insights:
        if (
            insight.evidence_count != len(set(insight.evidence_posting_ids))
            or not set(insight.evidence_posting_ids) <= valid_ids
        ):
            raise ValueError("Invalid brief evidence")
    return brief


def render_markdown(brief: MarketBrief, metrics: MarketMetrics) -> str:
    salary = brief.recommendations.salary_band
    salary_text = (
        f"{salary.currency} {salary.low:,.0f}–{salary.high:,.0f} {salary.period} (n={salary.sample_size})"
        if salary.low is not None and salary.high is not None
        else f"Insufficient comparable salary data (n={salary.sample_size}; {metrics.salary_ambiguous_count} ambiguous, {metrics.salary_predicted_count} predicted)"
    )
    lines = [
        "# Talent market brief",
        "",
        brief.summary,
        "",
        "## Market evidence",
        "",
        f"- Relevant jobs: {metrics.relevant_count} of {metrics.retrieved_count} retrieved",
        f"- Posted in 7 / 14 / 30 days: {metrics.recent_7_count} / {metrics.recent_14_count} / {metrics.recent_30_count}",
        f"- Distinct employers: {metrics.distinct_employer_count}",
        f"- Comparable salary: {salary_text}",
        "",
        "## Insights",
        "",
    ]
    lines.extend(
        f"- {insight.statement} Confidence: {insight.confidence}; evidence: {insight.evidence_count} posting IDs ({', '.join(insight.evidence_posting_ids[:10])})."
        for insight in brief.insights
    )
    lines.extend(
        [
            "",
            "## Recommendation",
            "",
            f"- Suggested title: {brief.recommendations.suggested_title}",
            f"- Lead skills: {', '.join(brief.recommendations.lead_skills) or 'Insufficient evidence'}",
            f"- Hiring outlook: {brief.hiring_outlook.label}. {brief.hiring_outlook.reason}",
            "",
            "## Limitations",
            "",
            "Adzuna descriptions may be snippets. This report measures job demand, not candidate supply. Salary statistics exclude predicted and ambiguous pay periods.",
            "",
            "Source: Adzuna Search API.",
        ]
    )
    return "\n".join(lines) + "\n"
