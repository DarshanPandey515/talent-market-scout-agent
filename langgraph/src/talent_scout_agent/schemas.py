from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HiringRequest(BaseModel):
    role: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=120)
    country_code: str = Field(default="", pattern=r"^$|^[a-z]{2}$")
    seniority: str = Field(default="", max_length=60)
    work_mode: Literal["", "any", "remote", "hybrid", "onsite"] = ""
    currency: str = Field(default="", pattern=r"^$|^[A-Z]{3}$")
    remote_scope: Literal["", "candidate_location", "employer_location", "global"] = ""
    raw_request: dict = Field(default_factory=dict)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        return (value or "").strip().upper()


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(min_length=1, max_length=5)
    location: str = Field(min_length=2, max_length=120)
    country_code: str = Field(pattern=r"^[a-z]{2}$")
    max_days_old: int = Field(default=30, ge=1, le=90)
    results_per_page: int = Field(default=50, ge=1, le=50)
    country_source: str = ""
    rationale: str = ""
    target_postings: int = Field(default=50, ge=1, le=500)
    seniority: str = Field(default="", max_length=60)
    work_mode: Literal["", "any", "remote", "hybrid", "onsite"] = ""
    currency: str = Field(default="", pattern=r"^$|^[A-Z]{3}$")
    remote_scope: Literal["", "candidate_location", "employer_location", "global"] = ""
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)

    @field_validator("title_variants")
    @classmethod
    def validate_titles(cls, titles: list[str]) -> list[str]:
        if any(not title.strip() or len(title) > 100 for title in titles):
            raise ValueError("Each title must contain 1–100 characters")
        return titles


class JobPosting(BaseModel):
    id: str
    title: str
    company: str
    location: str
    description: str = ""
    created: datetime | None = None
    salary_min: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    salary_max: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    salary_is_predicted: bool | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    url: str = ""
    seniority: str | None = None
    work_mode: str | None = None
    eligibility: str | None = None


class PostingExtraction(BaseModel):
    posting_id: str
    skills: list[str] = Field(default_factory=list)
    skill_evidence: dict[str, str] = Field(default_factory=dict)


class BatchAnalysis(BaseModel):
    batch_id: str
    extractions: list[PostingExtraction]


class MarketMetrics(BaseModel):
    retrieved_count: int
    relevant_count: int
    recent_7_count: int
    recent_14_count: int
    recent_30_count: int
    distinct_employer_count: int
    top_employers: list[tuple[str, int]]
    top_skills: list[tuple[str, int]]
    salary_sample_size: int
    salary_disclosed_count: int = 0
    salary_unknown_count: int = 0
    pay_disclosure_share: float = 0
    analysed_count: int = 0
    role_relevant_count: int = 0
    confirmed_preference_match_count: int = 0
    preference_conflict_count: int = 0
    unknown_preference_count: int = 0
    preferences_not_requested_count: int = 0
    analysis_as_of: str = ""
    salary_ambiguous_count: int
    salary_predicted_count: int
    salary_median: float | None
    salary_p25: float | None
    salary_p75: float | None
    salary_currency: str | None
    salary_period: str | None


class Insight(BaseModel):
    statement: str
    confidence: Literal["high", "medium", "low"]
    evidence_count: int
    evidence_posting_ids: list[str]
    confidence_reason: str = ""
    evidence_excerpts: list[dict] = Field(default_factory=list)


class SalaryBand(BaseModel):
    low: float | None
    high: float | None
    median: float | None
    currency: str | None
    period: str | None
    sample_size: int


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: SalaryBand
    lead_skills: list[str]
    lead_skills_confidence: Literal["high", "medium", "low"] = "low"


class BriefInterpretation(BaseModel):
    summary_fact_ids: list[int] = Field(min_length=2, max_length=3)
    suggested_title: str
    lead_skills: list[str] = Field(max_length=5)
    recommendation_fact_ids: list[int] = Field(min_length=1, max_length=3)


class ClarificationQuestion(BaseModel):
    field: Literal[
        "role",
        "location",
        "country_code",
        "seniority",
        "work_mode",
        "currency",
        "remote_scope",
    ]
    text: str = Field(min_length=1, max_length=300)
    reason: str = Field(min_length=1, max_length=400)
    necessity: Literal[
        "ambiguous_meaning",
        "required_field",
        "unsupported_market",
        "optional_preference",
    ]
    answer_unresolved: bool = False


class RequestInterpretation(BaseModel):
    is_search_ready: bool
    ambiguity_reason: str | None = None
    role: str
    location: str
    country_code: str = Field(default="", pattern=r"^$|^[a-z]{2}$")
    title_variants: list[str] = Field(min_length=1, max_length=5)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=3)


class HiringOutlook(BaseModel):
    label: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str = Field(min_length=1, max_length=160)
    evidence_sufficient: bool = False

    @field_validator("reason")
    @classmethod
    def concise_reason(cls, value):
        if (
            not value.strip()
            or "\n" in value
            or "\r" in value
            or len(value.split()) > 25
        ):
            raise ValueError("Outlook reason must be one line of at most 25 words")
        return value


class RunNotes(BaseModel):
    execution_trace: list[dict] = Field(default_factory=list)
    clarification_history: list[dict] = Field(default_factory=list)
    questions_and_answers: list[str]
    postings_retrieved: int
    postings_analysed: int
    failed_batches: list[str]
    assumptions: list[str]
    search_changes: list[str]
    provider_errors: list[str]


class SkillClassification(BaseModel):
    canonical_name: str
    category: Literal[
        "technical_skill",
        "tool",
        "methodology",
        "professional_competency",
        "domain_context",
        "role_label",
        "generic_term",
        "unknown",
    ]
    confidence: Literal["high", "medium", "low"]
    evidence_posting_ids: list[str] = Field(min_length=1)


class SkillClassifications(BaseModel):
    candidates: list[SkillClassification]


class MarketBrief(BaseModel):
    skill_candidates: list[dict] = Field(default_factory=list)
    summary: str
    request_context: dict = Field(default_factory=dict)
    search_context: dict = Field(default_factory=dict)
    metrics: MarketMetrics | None = None
    sources: list[dict] = Field(default_factory=list)
    recommendation_reason: str = ""
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes


class RelevanceDecision(BaseModel):
    relation: Literal["equivalent", "adjacent", "unrelated"] = "equivalent"
    posting_id: str
    relevant: bool
    reason: str
    evidence: str


class RelevanceBatch(BaseModel):
    decisions: list[RelevanceDecision]
