from types import SimpleNamespace

from pydantic_ai import NativeOutput
from talent_scout_agent import providers
from talent_scout_agent.schemas import BatchAnalysis


def test_native_output_without_function_tools_and_bounded_settings(monkeypatch):
    captured = []
    monkeypatch.setattr(providers, "configured_models", lambda: ["test:model"])
    monkeypatch.setattr(
        providers,
        "infer_model",
        lambda name: SimpleNamespace(
            profile={"supports_json_schema_output": True, "supports_thinking": True}
        ),
    )

    class Agent:
        def __init__(self, model, **kwargs):
            captured.append(kwargs)

        def run_sync(self, prompt, **kwargs):
            assert kwargs["timeout"] <= 8
            return SimpleNamespace(output="valid")

    monkeypatch.setattr(providers, "Agent", Agent)
    assert providers.run_structured("data", BatchAnalysis, max_seconds=8) == "valid"
    assert isinstance(captured[0]["output_type"], NativeOutput)
    assert captured[0]["model_settings"]["thinking"] == "low"
    providers.run_structured("search", str, tools=["tool"], max_seconds=8)
    assert captured[1]["output_type"] is str


def test_failure_categories_never_return_raw_provider_text():
    assert (
        providers.failure_category(TimeoutError("private provider detail")) == "timeout"
    )
    assert (
        providers.failure_category(ValueError("private prompt"))
        == "output validation failure"
    )
    assert (
        providers.failure_category(RuntimeError("budget exhausted"))
        == "budget exhaustion"
    )
    assert providers.failure_category(RuntimeError("private key")) == "provider failure"
