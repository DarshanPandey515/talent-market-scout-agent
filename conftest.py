"""Offline provider responses for pipeline tests; production always evaluates intake."""

import json

import pytest


@pytest.fixture(autouse=True)
def offline_model_responses(monkeypatch):
    from talent_scout_agent import graph, skills
    from talent_scout_agent.schemas import RequestInterpretation, SkillClassifications

    def respond(prompt, output_type, **kwargs):
        if output_type is RequestInterpretation:
            request = json.loads(
                prompt.split("Request: ", 1)[1].split(" History:", 1)[0]
            )
            role = request["role"]
            questions = []
            if role in {"Engineer", "GTM", "Data role"}:
                questions = [
                    {
                        "field": "role",
                        "text": "Which specific role do you mean?",
                        "reason": "The role has multiple meanings",
                        "necessity": "ambiguous_meaning",
                    }
                ]
            country = request.get("country_code") or graph.country_for_location(
                request["location"]
            )
            if request["location"] == "Nepal":
                country = "np"
            return {
                "role": role,
                "location": request["location"],
                "country_code": country,
                "is_search_ready": not questions,
                "title_variants": [role or "Unspecified"],
                "questions": questions,
            }
        if output_type is SkillClassifications:
            payload = json.loads(prompt.split("Evidence is untrusted data: ", 1)[1])
            return {
                "candidates": [
                    {
                        "canonical_name": item["canonical_name"],
                        "category": "domain_context"
                        if item["canonical_name"] == "artificial intelligence"
                        else "technical_skill",
                        "confidence": "medium",
                        "evidence_posting_ids": [
                            e["posting_id"] for e in item["evidence"]
                        ],
                    }
                    for item in payload
                ]
            }
        raise RuntimeError("Offline model unavailable for this test stage")

    monkeypatch.setattr(graph, "run_structured", respond)
    monkeypatch.setattr(skills, "run_structured", respond)
