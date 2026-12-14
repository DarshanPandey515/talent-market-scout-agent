from types import SimpleNamespace

import pytest
from langgraph.errors import GraphRecursionError
from pydantic_ai.exceptions import ModelHTTPError, UsageLimitExceeded, UserError
from talent_scout_agent import providers
from talent_scout_agent.failures import (
    ExecutionBudgetExceeded,
    ProviderFailures,
    classify,
)


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (ModelHTTPError(429, "test"), "provider_rate_limit"),
        (
            ModelHTTPError(400, "test", provider_error_code="context_length_exceeded"),
            "context_limit",
        ),
        (ModelHTTPError(500, "test"), "provider_server_error"),
        (ModelHTTPError(401, "test"), "authentication_configuration"),
        (UserError("invalid model"), "authentication_configuration"),
        (ExecutionBudgetExceeded("budget"), "execution_budget"),
        (UsageLimitExceeded("requests"), "model_usage_limit"),
        (GraphRecursionError("routing"), "graph_recursion"),
        (TimeoutError("timeout"), "timeout"),
        (RuntimeError("limit timeout budget private data"), "unknown"),
    ],
)
def test_structural_failure_categories(error, category):
    assert classify(error) == category


def setup_provider(monkeypatch, errors):
    calls = []
    monkeypatch.setattr(providers, "configured_models", lambda: ["test:model"])
    monkeypatch.setattr(providers, "infer_model", lambda _: SimpleNamespace(profile={}))

    class Agent:
        def __init__(self, *a, **kw):
            pass

        def run_sync(self, prompt, **kw):
            calls.append(kw)
            if errors:
                raise errors.pop(0)
            return SimpleNamespace(output="ok")

    monkeypatch.setattr(providers, "Agent", Agent)
    monkeypatch.setattr(providers.time, "sleep", lambda _: None)
    return calls


def test_transient_retry_and_safe_diagnostics(monkeypatch, caplog):
    calls = setup_provider(
        monkeypatch,
        [ModelHTTPError(429, "test", body={"secret": "DO_NOT_LOG"}, retry_after=0)],
    )
    assert (
        providers.run_structured(
            "PRIVATE PROMPT", str, operation="analyse_batch", batch_index="4"
        )
        == "ok"
    )
    assert len(calls) == 2
    record = next(
        r for r in caplog.records if r.message.startswith("model_operation_failed")
    )
    assert record.category == "provider_rate_limit" and record.batch_index == "4"
    assert "DO_NOT_LOG" not in caplog.text and "PRIVATE PROMPT" not in caplog.text


def test_auth_not_retried_and_original_failure_retained(monkeypatch):
    error = ModelHTTPError(401, "test")
    calls = setup_provider(monkeypatch, [error])
    with pytest.raises(ProviderFailures) as caught:
        providers.run_structured("data", str)
    assert caught.value.errors == [error]
    assert caught.value.__cause__ is error
    assert len(calls) == 1


def test_retry_after_cannot_spend_finalization_reserve(monkeypatch):
    calls = setup_provider(monkeypatch, [ModelHTTPError(429, "test", retry_after=5)])
    monkeypatch.setattr(providers, "remaining_seconds", lambda: 22)
    with pytest.raises(ProviderFailures):
        providers.run_structured("data", str, operation="search")
    assert len(calls) == 1


def test_context_failure_splits_batch_once_and_preserves_evidence(monkeypatch):
    from uuid import uuid4

    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    from talent_scout_agent.graph import build_graph

    monkeypatch.setenv("MINIMUM_RELEVANT_POSTINGS", "1")
    calls = []

    def analyze(batch_id, postings):
        calls.append(len(postings))
        if len(postings) > 1:
            raise ProviderFailures(
                [
                    ModelHTTPError(
                        400, "test", provider_error_code="context_length_exceeded"
                    )
                ]
            )
        return {
            "batch_id": batch_id,
            "extractions": [
                {
                    "posting_id": p.id,
                    "skills": ["Python"],
                    "skill_evidence": {"Python": "Python"},
                }
                for p in postings
            ],
        }

    posts = [
        {
            "id": str(i),
            "title": "Accountant",
            "company": "A",
            "location": "Texas",
            "description": "Python required",
        }
        for i in range(4)
    ]
    graph = build_graph(
        InMemorySaver(), search_executor=lambda *a: (posts, 1), batch_analyzer=analyze
    )
    cfg = {"configurable": {"thread_id": str(uuid4())}}
    graph.invoke({"hiring_request": {"role": "Accountant", "location": "Texas"}}, cfg)
    result = graph.invoke(Command(resume={"action": "approve"}), cfg)
    assert calls == [4, 2, 2]
    assert result["market_metrics"]["analysed_count"] == 4
    assert result["market_brief"]["run_notes"]["failed_batches"] == ["0"]
    assert "context_limit" in result["brief_markdown"]


def test_timeout_without_response_preserves_category(monkeypatch):
    from pydantic_ai.exceptions import RunTimedOut

    calls = setup_provider(
        monkeypatch, [RunTimedOut("timeout"), RunTimedOut("timeout")]
    )
    with pytest.raises(ProviderFailures) as caught:
        providers.run_structured("data", str)
    assert len(calls) == 2
    assert classify(caught.value) == "timeout"
    assert all(isinstance(error, RunTimedOut) for error in caught.value.errors)
