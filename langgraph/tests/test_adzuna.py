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
