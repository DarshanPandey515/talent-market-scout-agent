from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class HiringRequest(BaseModel):
    role: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=120)
    country_code: str = Field(default="", pattern=r"^$|^[a-z]{2}$")
    seniority: str = ""
    work_mode: str = ""


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(min_length=1, max_length=5)
    location: str = Field(min_length=2, max_length=120)
    country_code: str = Field(pattern=r"^[a-z]{2}$")
    max_days_old: int = Field(default=30, ge=1, le=90)
    results_per_page: int = Field(default=50, ge=1, le=50)
    rationale: str = ""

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
    salary_min: float | None = None
    salary_max: float | None = None
    salary_is_predicted: bool = False
    salary_currency: str | None = None
    salary_period: str | None = None
    url: str = ""


class PostingExtraction(BaseModel):
    posting_id: str
    skills: list[str] = []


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


class HiringOutlook(BaseModel):
    label: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str


class RunNotes(BaseModel):
    questions_and_answers: list[str]
    postings_retrieved: int
    postings_analysed: int
    failed_batches: list[str]
    assumptions: list[str]
    search_changes: list[str]
    provider_errors: list[str]


class MarketBrief(BaseModel):
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
