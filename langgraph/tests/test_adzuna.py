import httpx
import pytest
from talent_scout_agent.adzuna import AdzunaClient, SearchInput

SEARCH = SearchInput(
    country_code="in",
    page=1,
    title="Data Analyst",
    location="Bangalore",
    max_days_old=30,
    results_per_page=20,
)


def test_cache_hit_avoids_second_http_request(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    requests = []
    cache = {}

    def handle(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "count": 1,
                "results": [
                    {
                        "id": "123",
                        "title": "Data Analyst",
                        "company": {"display_name": "Example"},
                        "location": {"display_name": "Bangalore"},
                    }
                ],
            },
        )

    client = AdzunaClient(
        cache.get,
        cache.__setitem__,
        max_requests=1,
        transport=httpx.MockTransport(handle),
    )
    first = client.search(SEARCH)
    second = client.search(SEARCH)
    assert first == second
    assert first["postings"][0]["id"] == "123"
    assert client.request_count == len(requests) == 1


def test_retry_counts_against_request_budget(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    attempts = []

    def handle(request):
        attempts.append(request)
        return httpx.Response(429, headers={"Retry-After": "0"})

    client = AdzunaClient(max_requests=2, transport=httpx.MockTransport(handle))
    with pytest.raises(RuntimeError, match="HTTP 429"):
        client.search(SEARCH)
    assert client.request_count == len(attempts) == 2
    with pytest.raises(RuntimeError, match="budget exhausted"):
        client.search(SEARCH)


def test_failed_search_model_uses_only_approved_fallback(monkeypatch):
    from talent_scout_agent import providers
    from talent_scout_agent.adzuna import make_search_tool

    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    monkeypatch.setattr(
        providers,
        "run_structured",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("provider timeout")),
    )
    seen = []

    def handle(request):
        seen.append(request)
        return httpx.Response(200, json={"count": 0, "results": []})

    plan = {
        "title_variants": ["ML Engineer"],
        "location": "Bangalore",
        "country_code": "in",
        "max_days_old": 30,
        "results_per_page": 50,
    }
    client = AdzunaClient(max_requests=1, transport=httpx.MockTransport(handle))
    result = providers.search_with_model(plan, 1, lambda budget: client)
    assert result[0] == [] and result[1] == 1
    assert "fallback" in result[2][-1]
    assert result[3][0]["provider_matching_count"] == 0
    assert seen[0].url.params["what"] == "ML Engineer"
    with pytest.raises(ValueError):
        make_search_tool(client, plan, []).invoke(
            {
                "country_code": "us",
                "page": 1,
                "title": "ML Engineer",
                "location": "Bangalore",
                "max_days_old": 30,
                "results_per_page": 50,
            }
        )


def test_old_normalized_cache_cannot_reintroduce_salary_bug(monkeypatch):
    import hashlib
    import json

    monkeypatch.setenv("ADZUNA_APP_ID", "test-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "test-key")
    old_key = hashlib.sha256(
        json.dumps(SEARCH.model_dump(), sort_keys=True).encode()
    ).hexdigest()
    cache = {
        old_key: {"count": 1, "postings": [{"id": "old", "salary_is_predicted": True}]}
    }
    client = AdzunaClient(
        cache.get,
        cache.__setitem__,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "count": 1,
                    "results": [
                        {
                            "id": "new",
                            "salary_is_predicted": "0",
                            "salary_currency": "usd",
                        }
                    ],
                },
            )
        ),
    )
    result = client.search(SEARCH)
    assert result["postings"][0]["salary_is_predicted"] is False
    assert result["postings"][0]["salary_currency"] == "USD"
    assert client.request_count == 1


def test_malformed_salary_does_not_destroy_valid_posting_evidence():
    from talent_scout_agent.adzuna import normalize_posting

    for value in [-1, "unknown", "NaN", float("inf"), True]:
        posting = normalize_posting(
            {
                "id": "1",
                "salary_min": value,
                "salary_max": "200",
                "salary_is_predicted": "0",
            },
            "in",
        )
        assert posting.id == "1"
        assert posting.salary_min is None
        assert posting.salary_max == 200
        assert posting.salary_is_predicted is False
