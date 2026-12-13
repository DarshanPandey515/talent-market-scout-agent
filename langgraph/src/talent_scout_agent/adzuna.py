import hashlib
import json
import math
import os
import time
from collections.abc import Callable
from datetime import datetime

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .budget import remaining_seconds
from .schemas import JobPosting


class SearchInput(BaseModel):
    country_code: str = Field(
        pattern=r"^[a-z]{2}$", description="Approved Adzuna country code"
    )
    page: int = Field(ge=1, le=10, description="Search page")
    title: str = Field(min_length=1, max_length=100, description="Approved job title")
    location: str = Field(min_length=2, max_length=120, description="Approved location")
    max_days_old: int = Field(ge=1, le=90, description="Maximum posting age")
    results_per_page: int = Field(ge=1, le=50, description="Results on this page")


def parse_prediction_flag(value) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, str)):
        normalized = str(value).strip().lower()
        if normalized in {"0", "false"}:
            return False
        if normalized in {"1", "true"}:
            return True
    return None


def salary_amount(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        amount = float(value)
        return amount if math.isfinite(amount) and amount >= 0 else None
    except (TypeError, ValueError):
        return None


def normalize_posting(raw: dict, country_code: str) -> JobPosting:
    currencies = {
        "in": "INR",
        "us": "USD",
        "gb": "GBP",
        "ca": "CAD",
        "au": "AUD",
        "de": "EUR",
        "fr": "EUR",
        "nl": "EUR",
    }
    created = raw.get("created")
    try:
        created_at = datetime.fromisoformat(created) if created else None
    except (ValueError, TypeError):
        created_at = None
    return JobPosting(
        id=str(raw["id"]),
        title=raw.get("title") or "Untitled",
        company=(raw.get("company") or {}).get("display_name") or "Unknown",
        location=(raw.get("location") or {}).get("display_name") or "Unknown",
        description=raw.get("description") or "",
        created=created_at,
        salary_min=salary_amount(raw.get("salary_min")),
        salary_max=salary_amount(raw.get("salary_max")),
        salary_is_predicted=parse_prediction_flag(raw.get("salary_is_predicted")),
        salary_currency=(
            str(raw.get("salary_currency")).upper()
            if raw.get("salary_currency")
            else currencies.get(country_code)
        ),
        salary_period=raw.get("salary_period")
        if raw.get("salary_period") in {"hour", "day", "month", "year"}
        else None,
        url=raw.get("redirect_url") or "",
    )


def merge_postings(existing: list[dict], incoming: list[dict]) -> list[dict]:
    merged = {posting["id"]: posting for posting in existing}
    merged.update({posting["id"]: posting for posting in incoming})
    return list(merged.values())


class AdzunaClient:
    def __init__(
        self,
        cache_get: Callable[[str], dict | None] | None = None,
        cache_put: Callable[[str, dict], None] | None = None,
        max_requests: int = 6,
        transport: httpx.BaseTransport | None = None,
    ):
        self.cache_get = cache_get or (lambda key: None)
        self.cache_put = cache_put or (lambda key, response: None)
        self.max_requests = max_requests
        self.request_count = 0
        self.coverage = []
        self.transport = transport

    def search(self, search: SearchInput) -> dict:
        parameters = search.model_dump()
        cache_key = hashlib.sha256(
            json.dumps(
                {"normalization_version": 2, "search": parameters}, sort_keys=True
            ).encode()
        ).hexdigest()
        cached = self.cache_get(cache_key)
        if cached is not None:
            return cached
        if self.request_count >= self.max_requests:
            raise RuntimeError("Adzuna request budget exhausted")
        app_id = os.getenv("ADZUNA_APP_ID") or os.getenv("ADZUNA_APPLICATION_ID")
        app_key = os.getenv("ADZUNA_APP_KEY") or os.getenv("ADZUNA_API_KEY")
        if not app_id or not app_key:
            raise RuntimeError("Adzuna credentials are not configured")
        seconds = min(
            float(os.getenv("ADZUNA_TIMEOUT_SECONDS", "15")), remaining_seconds()
        )
        timeout = httpx.Timeout(seconds, connect=min(5, seconds))
        with httpx.Client(timeout=timeout, transport=self.transport) as client:
            for attempt in range(2):
                if self.request_count >= self.max_requests:
                    raise RuntimeError("Adzuna request budget exhausted")
                self.request_count += 1
                try:
                    response = client.get(
                        f"https://api.adzuna.com/v1/api/jobs/{search.country_code}/search/{search.page}",
                        params={
                            "app_id": app_id,
                            "app_key": app_key,
                            "what": search.title,
                            "where": search.location,
                            "max_days_old": search.max_days_old,
                            "results_per_page": search.results_per_page,
                            "content-type": "application/json",
                        },
                    )
                except httpx.TimeoutException as error:
                    if attempt == 0:
                        continue
                    raise RuntimeError("Adzuna request timed out") from error
                except httpx.TransportError as error:
                    if attempt == 0:
                        continue
                    raise RuntimeError("Adzuna connection failed") from error
                if response.status_code in {429, 500, 502, 503, 504} and attempt == 0:
                    try:
                        delay = min(
                            float(response.headers.get("Retry-After", "0.5")), 2.0
                        )
                    except ValueError:
                        delay = 0.5
                    time.sleep(max(0, min(delay, remaining_seconds() - 0.1)))
                    continue
                if response.status_code >= 400:
                    raise RuntimeError(f"Adzuna returned HTTP {response.status_code}")
                break
        try:
            payload = response.json()
        except ValueError as error:
            raise RuntimeError("Adzuna returned invalid JSON") from error
        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise TypeError("Unexpected Adzuna response")
        result = {
            "count": payload.get("count", 0),
            "postings": [
                normalize_posting(item, search.country_code).model_dump(mode="json")
                for item in payload["results"]
            ],
        }
        self.cache_put(cache_key, result)
        return result


def make_search_tool(client: AdzunaClient, approved_plan: dict, collector: list[dict]):
    @tool(
        "search_adzuna_jobs",
        args_schema=SearchInput,
        description="Search real Adzuna job postings using only an approved title and location. Returns counts and posting IDs; full postings are retained for analysis.",
    )
    def search_adzuna_jobs(
        country_code: str,
        page: int,
        title: str,
        location: str,
        max_days_old: int,
        results_per_page: int,
    ) -> dict:
        search = SearchInput(
            country_code=country_code,
            page=page,
            title=title,
            location=location,
            max_days_old=max_days_old,
            results_per_page=results_per_page,
        )
        if (
            search.page > int(os.getenv("MAX_PAGES_PER_SEARCH", "2"))
            or search.country_code != approved_plan["country_code"]
            or search.location != approved_plan["location"]
            or search.title not in approved_plan["title_variants"]
            or search.max_days_old > approved_plan["max_days_old"]
            or search.results_per_page > approved_plan["results_per_page"]
        ):
            raise ValueError("Search is outside the approved plan")
        result = client.search(search)
        client.coverage.append(
            {
                "title": title,
                "location": location,
                "country_code": country_code,
                "page": page,
                "max_days_old": max_days_old,
                "provider_matching_count": result["count"],
                "returned_count": len(result["postings"]),
            }
        )
        collector.extend(result["postings"])
        return {
            "count": result["count"],
            "posting_ids": [posting["id"] for posting in result["postings"]],
        }

    return search_adzuna_jobs
