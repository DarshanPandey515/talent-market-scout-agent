import os

import httpx
from pydantic_ai import Agent, Tool, UsageLimits
from pydantic_ai.exceptions import AgentRunError

from .budget import remaining_seconds


def configured_models() -> list[str]:
    candidates = [
        ("GROQ_API_KEY", "GROQ_MODEL", "groq"),
        ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "openrouter"),
        ("GOOGLE_API_KEY", "GEMINI_MODEL", "google"),
    ]
    return [
        f"{provider}:{os.getenv(model_name) or 'openai/gpt-oss-20b'}"
        for key_name, model_name, provider in candidates
        if os.getenv(key_name) and (os.getenv(model_name) or provider == "groq")
    ]


def run_structured(prompt: str, output_type: type, tools: list[Tool] | None = None):
    models = configured_models()
    if not models:
        raise RuntimeError("No LLM provider and model are configured")
    errors = []
    for model in models:
        timeout = min(
            float(os.getenv("LLM_TIMEOUT_SECONDS", "30")), remaining_seconds()
        )
        try:
            agent = Agent(
                model,
                output_type=output_type,
                tools=tools or [],
                retries=1,
                model_settings={"request_timeout": timeout},
            )
            return agent.run_sync(
                prompt,
                usage_limits=UsageLimits(request_limit=4, tool_calls_limit=4),
                timeout=timeout,
            ).output
        except (AgentRunError, httpx.HTTPError, TimeoutError) as error:
            errors.append(f"{model.split(':', 1)[0]}: {failure_category(error)}")
    raise RuntimeError("All configured LLM providers failed: " + ", ".join(errors))


def search_with_model(plan: dict, remaining_requests: int, client_factory):
    from .adzuna import make_search_tool

    client = client_factory(remaining_requests)
    collector = []
    search_tool = make_search_tool(client, plan, collector)

    def search_adzuna_jobs(
        country_code: str,
        page: int,
        title: str,
        location: str,
        max_days_old: int,
        results_per_page: int,
    ) -> dict:
        return search_tool.invoke(
            {
                "country_code": country_code,
                "page": page,
                "title": title,
                "location": location,
                "max_days_old": max_days_old,
                "results_per_page": results_per_page,
            }
        )

    tool = Tool(
        search_adzuna_jobs,
        name="search_adzuna_jobs",
        description="Search Adzuna jobs using the approved plan. Call once for the first title and page; use another approved title only if needed.",
    )
    prompt = f"Search real job postings. Approved plan: {plan}. Call search_adzuna_jobs at least once. Use only approved parameters, no more than {remaining_requests} tool calls. Summarize what you searched."
    errors = []
    try:
        run_structured(prompt, str, tools=[tool])
    except RuntimeError as error:
        if not collector:
            raise
        errors.append(
            f"Error: search stopped after partial results ({type(error).__name__})"
        )
    if not client.request_count and not collector:
        raise RuntimeError("Search agent did not call Adzuna")
    return collector, client.request_count, errors


def failure_category(error: Exception) -> str:
    name = type(error).__name__.lower()
    message = str(error).lower()
    if "timeout" in name or "timed out" in message or "timeout" in message:
        return "timeout"
    if "budget" in message or "usage" in name or "limit" in name:
        return "budget exhaustion"
    if (
        isinstance(error, ValueError)
        or "unexpectedmodel" in name
        or "validation" in name
    ):
        return "output validation failure"
    return "provider failure"
