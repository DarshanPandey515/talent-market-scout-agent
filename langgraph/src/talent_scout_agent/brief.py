import json

from .analysis import normalize_skill, skill_excerpt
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
        f"The retrieved sample contains {metrics.role_relevant_count} role-relevant postings among {metrics.retrieved_count} unique postings; {metrics.relevant_count} remain for analysis after known preference conflicts are excluded. "
        f"Of these, {metrics.recent_30_count} were posted within 30 days; {metrics.distinct_employer_count} employers appear in the retained relevant analysis sample. "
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
    history = plan.get("search_history", [])
    platform_counts = list(
        dict.fromkeys(
            item["provider_matching_count"]
            for item in history
            if isinstance(item.get("provider_matching_count"), int)
        )
    )
    outlook_details = (
        "Insufficient evidence for a comparative hiring outlook. Competitive is an unassessed schema placeholder, not a supported conclusion about hiring conditions. "
        + (
            "No relevant postings were retained. "
            if not ids
            else f"The retained analysis sample contains {metrics.relevant_count} postings across {metrics.distinct_employer_count} employers, indicating platform-specific demand breadth. "
        )
        + (
            "Adzuna reported "
            + ", ".join(map(str, platform_counts))
            + " matching advertisements for the recorded queries; these counts include unassessed results and must not be added across overlapping searches. "
            if platform_counts
            else "No provider-wide matching count is available. "
        )
        + "Posting recency is descriptive of the selected date windows, not independent evidence of unusually high demand. No comparative demand benchmark, candidate-supply, or time-to-hire evidence is available."
    )
    reason = "Insufficient comparable market and candidate-supply data; hiring difficulty remains unassessed."
    notes = [*notes, "Assumption: " + outlook_details]
    band = SalaryBand(
        low=metrics.salary_p25,
        high=metrics.salary_p75,
        median=metrics.salary_median,
        currency=metrics.salary_currency,
        period=metrics.salary_period,
        sample_size=metrics.salary_sample_size,
    )
    excerpts = {}
    for item in extractions:
        if item.posting_id not in set(ids):
            continue
        posting = next(posting for posting in relevant if posting.id == item.posting_id)
        for original in item.skills:
            skill = normalize_skill(original)
            quote = skill_excerpt(skill, posting.description)
            if quote:
                excerpts.setdefault(item.posting_id, {})[skill] = quote
    insights = [
        Insight(
            statement=f"The retained analysis sample contains {metrics.relevant_count} role-relevant postings without known preference conflicts; {metrics.recent_30_count} were posted within 30 days. Unknown compatibility is not a confirmed preference match.",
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
                if skill in {normalize_skill(value) for value in item.skills}
                and item.posting_id in set(ids)
            }
        )
        insights.append(
            Insight(
                statement=f"{skill} is evidenced in {count} of {metrics.analysed_count} analysed relevant posting snippets.",
                confidence=confidence(len(supporting), bool(failed_batches)),
                evidence_count=len(supporting),
                evidence_posting_ids=supporting,
                evidence_excerpts=[
                    {
                        "posting_id": identifier,
                        "skill": skill,
                        "quote": excerpts[identifier][skill],
                    }
                    for identifier in supporting
                    if skill in excerpts.get(identifier, {})
                ],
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
        "Role relevance and preference compatibility are independent. Unknown seniority, arrangement and candidate eligibility are not confirmed matches; retained analysis includes unknowns but excludes known conflicts.",
        "Salary percentiles describe disclosed range midpoints in one currency and period; predicted and unknown-provenance pay are excluded.",
        "No currency conversion is performed. Candidate supply and time-to-hire are not measured.",
    ]
    if request.get("currency") and metrics.salary_currency != request["currency"]:
        assumptions.append(
            f"Requested reporting currency {request['currency']} has no comparable disclosed sample; no conversion or relabelling was performed."
        )
    if request.get("work_mode") == "remote":
        assumptions.append(
            f"Remote market requested: {request.get('remote_scope') or 'unspecified'}. Actual queries are limited to {plan.get('location', request['location'])}, {plan.get('country_code', request.get('country_code', 'unknown country')).upper()} on Adzuna; this is not a global remote search. Advertisement location does not prove candidate eligibility; only explicit compatibility evidence confirms preferences."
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
    skill_confidence = min(
        (
            confidence(count, bool(failed_batches))
            for _, count in metrics.top_skills[:5]
        ),
        key={"low": 0, "medium": 1, "high": 2}.get,
        default="low",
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
                "created": posting.created.isoformat() if posting.created else None,
                "skill_evidence": excerpts.get(posting.id, {}),
            }
            for posting in relevant
        ],
        recommendation_reason=recommendation_reason,
        insights=insights,
        recommendations=Recommendations(
            suggested_title=request["role"],
            salary_band=band,
            lead_skills=[],
            lead_skills_confidence=skill_confidence,
        ),
        hiring_outlook=HiringOutlook(
            label="Competitive", reason=reason, evidence_sufficient=False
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
    if brief.metrics is not None and brief.metrics != metrics:
        raise ValueError("Markdown metrics must match the validated report")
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
        f"- Actual search scope: {brief.search_context.get('location', context.get('location', 'unknown'))}, {brief.search_context.get('country_code', context.get('country_code', 'unknown'))}; country source: {brief.search_context.get('country_source') or 'not recorded'}"
    ]
    lines += [
        "",
        "## Market evidence",
        "",
        f"- Retrieved unique postings: {metrics.retrieved_count}",
        f"- Role-relevant postings before preference conflicts: {metrics.role_relevant_count}",
        f"- Retained analysis sample (unknown compatibility included): {metrics.relevant_count}",
        f"- Confirmed preference matches: {metrics.confirmed_preference_match_count}",
        f"- Preference conflicts among role-relevant postings: {metrics.preference_conflict_count}",
        f"- Unknown preference compatibility among role-relevant postings: {metrics.unknown_preference_count}",
        f"- Role-relevant postings with no preferences requested: {metrics.preferences_not_requested_count}",
        f"- Recency calculated as of: {metrics.analysis_as_of or 'Not recorded'}",
        f"- Posted in 7 / 14 / 30 days: {metrics.recent_7_count} / {metrics.recent_14_count} / {metrics.recent_30_count}",
        f"- Distinct employers in the retained analysis sample: {metrics.distinct_employer_count}",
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
        f"- Lead skills ({brief.recommendations.lead_skills_confidence} confidence): {', '.join(brief.recommendations.lead_skills) or 'Insufficient evidence'}",
        f"- Salary band: {salary_text}",
        f"- Rationale: {brief.recommendation_reason}",
        f"- Hiring outlook: {brief.hiring_outlook.label if brief.hiring_outlook.evidence_sufficient else 'Hiring difficulty unassessed'}. {brief.hiring_outlook.reason}",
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
    lines += ["", "## Skill classification", ""]
    for candidate in brief.skill_candidates:
        lines.append(
            f"- {candidate['canonical_name']}: {candidate['category']}; {candidate['posting_count']} postings; extraction confidence {candidate['extraction_confidence']}; classification confidence {candidate['classification_confidence']}; recommendation eligible: {candidate['recommendation_eligible']}"
        )
    lines += ["", "## Clarification records", ""]
    for question in brief.run_notes.clarification_history:
        lines.append(
            f"- {question['id']} ({question['field']}): {question['text']} Status: {question['status']}; answer: {question.get('answer') or 'unanswered'}; reason: {question['reason']}"
        )
    if brief.run_notes.execution_trace:
        lines += ["", "## Verification execution trace", ""]
        lines += [
            f"- {json.dumps(event, ensure_ascii=False)}"
            for event in brief.run_notes.execution_trace
        ]
    lines += ["", "## Sources", ""]
    for source in brief.sources:
        url = source["url"]
        lines.append(
            f"- {source['id']}: {source['title']} ({source['company']}) — posted {source.get('created') or 'date unavailable'} — {url if url.startswith(('https://', 'http://')) else 'URL unavailable'}"
        )
        for skill, quote in source.get("skill_evidence", {}).items():
            lines.append(f"  - {skill}: {quote!r}")
    lines += ["", "## Relevance decisions", ""]
    for decision in brief.search_context.get("relevance_decisions", []):
        lines.append(
            f"- {decision['posting_id']}: {decision.get('posting_title', 'Title unavailable')}; role relevant: {decision.get('role_relevant', False)}; retained for analysis: {decision['relevant']}; matched variant: {decision.get('matched_title') or 'none'}; rule: {decision.get('matching_rule', 'not recorded')}; {decision['reason']}"
        )
        evidence = decision.get("evidence", {})
        if isinstance(evidence, dict) and evidence.get("quote"):
            lines.append(f"  - {evidence['field']} evidence: {evidence['quote']!r}")
        checks = decision.get("preference_compatibility", {})
        for name in ("seniority", "work_arrangement", "candidate_eligibility"):
            check = checks.get(name, {})
            lines.append(
                f"  - {name}: {check.get('status', 'unknown')}; evidence: {check.get('evidence') or 'not disclosed'}"
            )
    lines += ["", "Source: Adzuna Search API. Descriptions may be snippets."]
    return "\n".join(lines) + "\n"


def interpretation_facts(brief: MarketBrief) -> list[str]:
    metrics = brief.metrics
    facts = [insight.statement for insight in brief.insights]
    facts += [
        f"Employer-disclosed pay appears in {metrics.salary_disclosed_count} of {metrics.relevant_count} relevant postings ({metrics.pay_disclosure_share:.1%}).",
        f"The retained analysis sample includes {metrics.distinct_employer_count} distinct employers; top employers are "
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
    skills = {
        candidate["canonical_name"]
        for candidate in brief.skill_candidates
        if candidate.get("recommendation_eligible")
    }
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
    counts = {c["canonical_name"]: c["posting_count"] for c in brief.skill_candidates}
    brief.recommendations.lead_skills = sorted(
        selection.lead_skills, key=lambda name: (-counts[name], name)
    )
    brief.recommendations.lead_skills_confidence = min(
        (
            value
            for candidate in brief.skill_candidates
            if candidate["canonical_name"] in selection.lead_skills
            for value in (
                candidate["extraction_confidence"],
                candidate["classification_confidence"],
            )
        ),
        key={"low": 0, "medium": 1, "high": 2}.get,
        default="low",
    )
    return brief
