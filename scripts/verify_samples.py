"""Run real graph samples; never replace an export with an incomplete run.

Usage: uv run python scripts/verify_samples.py [clear ambiguous ai-fresher]
Requires the normal local .env; network calls use the configured providers.
"""

import json
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend/src"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "talent_scout_backend.settings")
os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
import django

django.setup()

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from talent_scout_agent.brief import render_markdown
from talent_scout_agent.budget import execution_deadline
from talent_scout_agent.graph import build_graph
from talent_scout_agent.schemas import MarketBrief

CASES = {
    "clear": {
        "role": "AI Engineer",
        "location": "Bangalore",
        "seniority": "Fresher",
        "work_mode": "remote",
    },
    "ambiguous": {"role": "Engineer", "location": "Texas"},
    "ai-fresher": {
        "role": "AI Engineer",
        "location": "Bangalore",
        "seniority": "Fresher",
        "work_mode": "remote",
        "remote_scope": "global",
        "currency": "USD",
    },
}


def verify(name):
    graph = build_graph(InMemorySaver())
    thread = str(uuid4())
    config = {"configurable": {"thread_id": thread}, "max_concurrency": 3}
    graph_input = {"hiring_request": CASES[name], "postings": [], "run_notes": []}
    events = []
    retries = 0
    for _ in range(8):
        token = execution_deadline.set(time.monotonic() + 90)
        try:
            result = graph.invoke(graph_input, config)
        finally:
            execution_deadline.reset(token)
        if not result.get("__interrupt__"):
            break
        pending = result["__interrupt__"][0].value
        (Path(tempfile.gettempdir()) / f"scout-pending-{name}.json").write_text(
            json.dumps(pending, default=str)
        )
        events.append(
            {
                "thread_id": thread,
                "kind": pending["kind"],
                "category": pending.get("category"),
                "questions": pending.get("question_items", []),
            }
        )
        print(
            json.dumps(
                {
                    "sample": name,
                    "interrupt": pending["kind"],
                    "category": pending.get("category"),
                }
            ),
            flush=True,
        )
        if pending["kind"] == "interpretation_retry" and retries < 1:
            retries += 1
            events.append(
                {"thread_id": thread, "action": "Command(resume)", "retry": True}
            )
            graph_input = Command(resume={"action": "retry"})
        elif pending["kind"] == "clarification" and name == "ambiguous":
            answer_values = {"role": "Software Engineer", "country_code": "us"}
            if any(q["field"] not in answer_values for q in pending["question_items"]):
                raise ValueError(
                    "Unexpected question in ambiguous sample; do not fabricate an answer"
                )
            answers = {
                q["id"]: answer_values[q["field"]] for q in pending["question_items"]
            }
            events.append(
                {"thread_id": thread, "action": "Command(resume)", "answers": answers}
            )
            graph_input = Command(resume={"answers": answers})
        elif pending["kind"] == "plan_approval":
            if name == "ambiguous":
                assert any(e.get("answers") for e in events), (
                    "Ambiguous request skipped clarification"
                )
            events.append(
                {"thread_id": thread, "action": "Command(resume)", "approval": True}
            )
            graph_input = Command(resume={"action": "approve"})
        else:
            raise RuntimeError("Sample remains paused; existing exports were preserved")
    diagnostic_path = Path(tempfile.gettempdir()) / f"scout-verified-{name}.json"
    diagnostic_path.write_text(
        json.dumps({"state": result, "events": events}, default=str)
    )
    write_verified_result(name, result, events)


def write_verified_result(name, result, events):
    brief = MarketBrief.model_validate(result["market_brief"])
    assert brief.request_context["raw_request"] == CASES[name], (
        "Original request changed"
    )
    history = brief.run_notes.clarification_history
    assert all(q["status"] == "answered" and q["answer"] for q in history), (
        "Unanswered question in final report"
    )
    if name == "ambiguous":
        assert history and any(q["field"] == "role" for q in history)
        assert (
            not brief.request_context["seniority"]
            and not brief.request_context["remote_scope"]
        )
    else:
        assert not history
    if name == "clear":
        assert not brief.request_context["remote_scope"]
    assert render_markdown(brief, brief.metrics) == result["brief_markdown"], (
        "JSON Markdown mismatch"
    )
    postings = {p["id"]: p for p in result["postings"]}
    retained = {
        d["posting_id"]
        for d in brief.search_context["relevance_decisions"]
        if d["relevant"]
    }
    assert retained == {s["id"] for s in brief.sources}, "Retained source IDs differ"
    for source in brief.sources:
        for quote in source["skill_evidence"].values():
            assert quote in postings[source["id"]]["description"], (
                "Source quote mismatch"
            )
    assert len(brief.hiring_outlook.reason.split()) <= 25
    assert not brief.hiring_outlook.evidence_sufficient
    assert "artificial intelligence" not in brief.recommendations.lead_skills, (
        "Domain context recommended as a capability"
    )
    brief.run_notes.execution_trace = events
    markdown = render_markdown(brief, brief.metrics)
    target = ROOT / "samples" / name
    target.mkdir(exist_ok=True)
    (target / "brief.json").write_text(brief.model_dump_json(indent=2) + "\n")
    (target / "brief.md").write_text(markdown)
    (target / "run-notes.json").write_text(
        brief.run_notes.model_dump_json(indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "sample": name,
                "status": "complete",
                "retrieved": brief.metrics.retrieved_count,
                "retained": brief.metrics.relevant_count,
                "failed_batches": len(brief.run_notes.failed_batches),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    logging.getLogger("httpx").setLevel(logging.WARNING)
    failed = False
    for sample in sys.argv[1:] or CASES:
        if sample not in CASES:
            raise ValueError("Unknown sample name")
        try:
            verify(sample)
        except (RuntimeError, ValueError, KeyError, AssertionError) as error:
            print(
                json.dumps(
                    {
                        "sample": sample,
                        "status": "incomplete",
                        "error_type": type(error).__name__,
                        "check": str(error)
                        if isinstance(error, AssertionError)
                        else None,
                    }
                ),
                flush=True,
            )
            failed = True
    raise SystemExit(int(failed))
