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
        f"The retrieved sample contains {metrics.relevant_count} relevant jobs among {metrics.retrieved_count} unique postings. "
        f"Of these, {metrics.recent_30_count} were posted within 30 days; {metrics.distinct_employer_count} employers appear across the full sample. "
        + (
            f"Comparable disclosed pay is available for {metrics.salary_sample_size} postings."
            if metrics.salary_sample_size
            else "No comparable disclosed salary band is available."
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
    search_plan: dict | None = None,
    relevance_decisions: list[dict] | None = None,
) -> MarketBrief:
    relevant = [posting for posting in postings if posting.id in set(relevant_ids)]
    ids = [posting.id for posting in relevant]
    plan = search_plan or {}
    sufficient = metrics.relevant_count >= 30
    recent_share = metrics.recent_30_count / metrics.relevant_count if ids else 0
    employer_share = (
        metrics.distinct_employer_count / metrics.relevant_count if ids else 0
    )
    label = (
        "Hard to fill"
        if sufficient and recent_share >= 0.8 and employer_share >= 0.8
        else "Competitive"
    )
    reason = (
        "Insufficient evidence: no relevant postings were retrieved after the recorded search attempts. Competitive is an unassessed schema placeholder, not a conclusion about hiring conditions."
        if not ids
        else f"Provisional demand proxy: {metrics.recent_30_count}/{metrics.relevant_count} recent postings and {metrics.distinct_employer_count}/{metrics.relevant_count} distinct employers in this sample. "
        "Candidate supply, time-to-hire and market pay premiums are unmeasured; this is not a labour-market census."
    )
    if ids and not sufficient:
        reason += " The sample is too small for a supported outlook."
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
            statement=f"The retrieved sample contains {metrics.relevant_count} relevant postings; {metrics.recent_30_count} were posted within 30 days.",
            confidence=confidence(len(ids)),
            evidence_count=len(ids),
            evidence_posting_ids=ids,
            confidence_reason="Verified unique posting IDs and available dates; confidence applies to this sample, not market coverage.",
        )
    ]
    for skill, count in metrics.top_skills[:5]:
        supporting = sorted(
            {
                item.posting_id
                for item in extractions
                if skill in item.skills and item.posting_id in set(ids)
            }
        )
        insights.append(
            Insight(
                statement=f"{skill} is evidenced in {count} of {metrics.analysed_count} analysed relevant posting snippets.",
                confidence=confidence(len(supporting), bool(failed_batches)),
                evidence_count=len(supporting),
                evidence_posting_ids=supporting,
                confidence_reason=f"Exact supporting text; {metrics.analysed_count}/{metrics.relevant_count} relevant postings analysed. "
                + (
                    "Some batches required fallback or rejection of unsupported skill claims."
                    if failed_batches
                    else "Snippets may omit requirements from full descriptions."
                ),
            )
        )
    assumptions = [note for note in notes if note.startswith("Assumption:")]
    assumptions += [
        "Retrieved postings are a bounded sample, not the total number of open jobs.",
        "Unknown seniority, arrangement and candidate eligibility are retained as unknown, not inferred from user preferences.",
        "Salary percentiles describe disclosed range midpoints in one currency and period; predicted and unknown-provenance pay are excluded.",
        "No currency conversion is performed. Candidate supply and time-to-hire are not measured.",
    ]
    if request.get("currency") and metrics.salary_currency != request["currency"]:
        assumptions.append(
            f"Requested reporting currency {request['currency']} has no comparable disclosed sample; no conversion or relabelling was performed."
        )
    if request.get("work_mode") == "remote":
        assumptions.append(
            f"Remote market requested: {request.get('remote_scope') or 'unresolved'}. Adzuna location is an advertisement location, not proof of candidate eligibility; remote coverage is incomplete."
        )
    if len(ids) < plan.get("target_postings", 50):
        assumptions.append(
            f"Target of {plan.get('target_postings', 50)} relevant postings was not reached; analysis uses available evidence."
        )
    recommendation_reason = (
        f"Use the approved role {request['role']}; prioritize only the skills evidenced below for {request['location']}. "
        + (
            "Review the disclosed midpoint distribution before setting a salary band."
            if band.sample_size
            else "Obtain comparable employer-disclosed pay before recommending compensation."
        )
    )
    brief = MarketBrief(
        summary=f"For {request['role']} in {request['location']}: " + interpretation,
        request_context=request,
        search_context={**plan, "relevance_decisions": relevance_decisions or []},
        metrics=metrics,
        sources=[
            {
                "id": posting.id,
                "title": posting.title,
                "url": posting.url,
                "company": posting.company,
            }
            for posting in relevant
        ],
        recommendation_reason=recommendation_reason,
        insights=insights,
        recommendations=Recommendations(
            suggested_title=request["role"],
            salary_band=band,
            lead_skills=[skill for skill, _ in metrics.top_skills[:5]],
        ),
        hiring_outlook=HiringOutlook(
            label=label, reason=reason, evidence_sufficient=sufficient
        ),
        run_notes=RunNotes(
            questions_and_answers=[
                note for note in notes if note.startswith(("Question:", "Answer:"))
            ],
            postings_retrieved=metrics.retrieved_count,
            postings_analysed=metrics.analysed_count,
            failed_batches=failed_batches,
            assumptions=assumptions,
            search_changes=[note for note in notes if note.startswith("Search:")],
            provider_errors=[note for note in notes if note.startswith("Error:")],
        ),
    )
    valid_ids = {posting.id for posting in relevant}
    for insight in brief.insights:
        if (
            insight.evidence_count != len(set(insight.evidence_posting_ids))
            or not set(insight.evidence_posting_ids) <= valid_ids
        ):
            raise ValueError("Invalid brief evidence")
    return brief


def render_markdown(brief: MarketBrief, metrics: MarketMetrics) -> str:
    salary = brief.recommendations.salary_band
    context = brief.request_context
    salary_text = (
        f"{salary.currency} {salary.low:,.0f}–{salary.high:,.0f} {salary.period}; median {salary.median:,.0f} (n={salary.sample_size}; disclosed range midpoints)"
        if salary.low is not None
        and salary.high is not None
        and salary.median is not None
        else f"Insufficient comparable salary data (n={salary.sample_size}; {metrics.salary_ambiguous_count} ambiguous, {metrics.salary_predicted_count} predicted, {metrics.salary_unknown_count} unknown provenance)"
    )
    lines = ["# Talent market brief", "", brief.summary, "", "## Hiring context", ""]
    for key in (
        "role",
        "location",
        "country_code",
        "seniority",
        "work_mode",
        "remote_scope",
        "currency",
    ):
        lines.append(
            f"- {key.replace('_', ' ').capitalize()}: {context.get(key) or 'Not specified'}"
        )
    lines += [
        "",
        "## Market evidence",
        "",
        f"- Relevant retrieved sample: {metrics.relevant_count} of {metrics.retrieved_count} unique postings",
        f"- Posted in 7 / 14 / 30 days: {metrics.recent_7_count} / {metrics.recent_14_count} / {metrics.recent_30_count}",
        f"- Distinct employers across the sample: {metrics.distinct_employer_count}",
        "- Top employers: "
        + (
            ", ".join(f"{name} ({count})" for name, count in metrics.top_employers)
            or "Insufficient evidence"
        ),
        f"- Employer-disclosed pay: {metrics.salary_disclosed_count}/{metrics.relevant_count} ({metrics.pay_disclosure_share:.1%})",
        f"- Comparable salary: {salary_text}",
        "",
        "## Insights",
        "",
    ]
    for insight in brief.insights:
        lines.append(
            f"- {insight.statement} Confidence: {insight.confidence}; evidence: {insight.evidence_count} posting IDs ({', '.join(insight.evidence_posting_ids) or 'none'}). {insight.confidence_reason}"
        )
    lines += [
        "",
        "## Recommendation",
        "",
        f"- Suggested title: {brief.recommendations.suggested_title}",
        f"- Lead skills: {', '.join(brief.recommendations.lead_skills) or 'Insufficient evidence'}",
        f"- Salary band: {salary_text}",
        f"- Rationale: {brief.recommendation_reason}",
        f"- Hiring outlook: {brief.hiring_outlook.label}. {brief.hiring_outlook.reason}",
        f"- Outlook evidence sufficient: {'yes' if brief.hiring_outlook.evidence_sufficient else 'no'}",
        "",
        "## Run notes",
        "",
        f"- Postings retrieved: {brief.run_notes.postings_retrieved}",
        f"- Postings analysed: {brief.run_notes.postings_analysed}",
        f"- Degraded analysis batches: {', '.join(brief.run_notes.failed_batches) or 'None'}",
    ]
    for heading, entries in (
        ("Clarification history", brief.run_notes.questions_and_answers),
        ("Search changes", brief.run_notes.search_changes),
        ("Assumptions and limitations", brief.run_notes.assumptions),
        ("Processing failures", brief.run_notes.provider_errors),
    ):
        lines += ["", f"### {heading}", ""] + [
            f"- {entry}" for entry in entries or ["None"]
        ]
    lines += ["", "## Sources", ""]
    for source in brief.sources:
        url = source["url"]
        lines.append(
            f"- {source['id']}: {source['title']} ({source['company']}) — {url if url.startswith(('https://', 'http://')) else 'URL unavailable'}"
        )
    lines += ["", "Source: Adzuna Search API. Descriptions may be snippets."]
    return "\n".join(lines) + "\n"


def interpretation_facts(brief: MarketBrief) -> list[str]:
    metrics = brief.metrics
    facts = [insight.statement for insight in brief.insights]
    facts += [
        f"Employer-disclosed pay appears in {metrics.salary_disclosed_count} of {metrics.relevant_count} relevant postings ({metrics.pay_disclosure_share:.1%}).",
        f"The sample includes {metrics.distinct_employer_count} distinct employers; top employers are "
        + (
            ", ".join(f"{name} ({count})" for name, count in metrics.top_employers[:3])
            or "unavailable"
        )
        + ".",
        brief.recommendation_reason,
        brief.hiring_outlook.reason,
    ]
    return facts


def apply_interpretation(
    brief: MarketBrief, selection, facts: list[str], allowed_titles: list[str]
) -> MarketBrief:
    from .schemas import BriefInterpretation

    selection = BriefInterpretation.model_validate(selection)
    indexes = selection.summary_fact_ids + selection.recommendation_fact_ids
    if any(index < 0 or index >= len(facts) for index in indexes):
        raise ValueError("Interpretation references an unknown fact")
    if any(index >= len(brief.insights) + 2 for index in selection.summary_fact_ids):
        raise ValueError("Summary must select two or three measured fact sentences")
    if len(set(selection.summary_fact_ids)) != len(selection.summary_fact_ids):
        raise ValueError("Duplicate summary fact")
    if selection.suggested_title not in allowed_titles:
        raise ValueError("Interpretation changes the approved role")
    skills = {skill for skill, _ in brief.metrics.top_skills}
    if not set(selection.lead_skills) <= skills or len(
        set(selection.lead_skills)
    ) != len(selection.lead_skills):
        raise ValueError("Interpretation recommends unsupported skills")
    brief.summary = (
        f"For {brief.request_context['role']} in {brief.request_context['location']}: "
        + " ".join(facts[index] for index in selection.summary_fact_ids)
    )
    brief.recommendation_reason = " ".join(
        facts[index] for index in selection.recommendation_fact_ids
    )
    brief.recommendations.suggested_title = selection.suggested_title
    brief.recommendations.lead_skills = selection.lead_skills
    return brief
