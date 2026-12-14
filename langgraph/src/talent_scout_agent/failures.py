"""Safe failure metadata; original exceptions stay internal, never in reports."""

import httpx
from langgraph.errors import GraphRecursionError
from pydantic import ValidationError
from pydantic_ai.exceptions import (
    UnexpectedModelBehavior,
    UsageLimitExceeded,
    UserError,
)


class ExecutionBudgetExceeded(RuntimeError):
    pass


class ConfigurationFailure(RuntimeError):
    pass


class ProviderFailures(RuntimeError):
    def __init__(self, errors: list[Exception]):
        self.errors = errors
        super().__init__(
            "Configured providers failed: "
            + ", ".join(dict.fromkeys(classify(e) for e in errors))
        )


def classify(error: Exception) -> str:
    if isinstance(error, ProviderFailures):
        categories = list(dict.fromkeys(classify(e) for e in error.errors))
        return categories[0] if len(categories) == 1 else "multiple_provider_failures"
    if isinstance(error, ExecutionBudgetExceeded):
        return "execution_budget"
    if isinstance(error, GraphRecursionError):
        return "graph_recursion"
    if isinstance(error, UsageLimitExceeded):
        return "model_usage_limit"
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(error, (ConfigurationFailure, UserError)):
        return "authentication_configuration"
    status = getattr(error, "status_code", None)
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
    code = getattr(error, "provider_error_code", None)
    if code in {
        "context_length_exceeded",
        "context_window_exceeded",
        "max_tokens_exceeded",
        "prompt_too_long",
    }:
        return "context_limit"
    if status == 429:
        return "provider_rate_limit"
    if status in {401, 403}:
        return "authentication_configuration"
    if isinstance(status, int) and 500 <= status <= 599:
        return "provider_server_error"
    if isinstance(error, (ValidationError, UnexpectedModelBehavior, ValueError)):
        return "output_validation"
    if error.__cause__ is not None:
        return classify(error.__cause__)
    return "unknown"


def contains_category(error: Exception, category: str) -> bool:
    return (
        any(contains_category(e, category) for e in error.errors)
        if isinstance(error, ProviderFailures)
        else classify(error) == category
    )
