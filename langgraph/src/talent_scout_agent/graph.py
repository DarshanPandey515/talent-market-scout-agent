import json
import operator
import os
import re
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from .adzuna import AdzunaClient, merge_postings
from .analysis import SKILL_ALIASES, compute_metrics, extract_skills
from .context import request_context, title_variants, relevance
from .brief import build_brief, default_summary, render_markdown
from .providers import run_structured, search_with_model
from .schemas import BatchAnalysis, HiringRequest, JobPosting, MarketMetrics, SearchPlan


def merge_batches(existing: list[dict], incoming: list[dict]) -> list[dict]:
    merged = {batch["batch_id"]: batch for batch in existing}
    merged.update({batch["batch_id"]: batch for batch in incoming})
    return [merged[key] for key in sorted(merged, key=int)]


class ScoutState(TypedDict, total=False):
    run_id: str
    owner_id: str
    raw_request: dict
    relevance_decisions: list[dict]
    preferences: dict
    hiring_request: dict
    clarification_round_count: int
    clarification_questions: list[str]
    search_plan: dict
    broaden_attempt_count: int
    adzuna_request_count: int
    postings: Annotated[list[dict], merge_postings]
    relevant_posting_ids: list[str]
    batch_analyses: Annotated[list[dict], merge_batches]
    failed_batch_ids: Annotated[list[str], operator.add]
    run_notes: Annotated[list[str], operator.add]
    market_metrics: dict
    market_brief: dict
    brief_markdown: str
    batch_id: str
    batch_postings: list[dict]


def country_for_location(location: str) -> str:
    text = location.lower()
    for country, tokens in {
        "in": [
            "india",
            "bangalore",
            "bengaluru",
            "mumbai",
            "delhi",
            "hyderabad",
            "pune",
        ],
        "us": [
            "usa",
            "united states",
            "texas",
            "california",
            "new york",
            "seattle",
            "austin",
        ],
        "gb": ["uk", "united kingdom", "london"],
        "ca": ["canada", "toronto"],
        "au": ["australia", "sydney"],
        "de": ["germany", "berlin"],
    }.items():
        if any(token in text for token in tokens):
            return country
    return ""


def build_graph(
    checkpointer,
    search_executor=None,
    summary_writer=None,
    batch_analyzer=None,
    cache_get=None,
    cache_put=None,
    store=None,
):
    def load_preferences(state: ScoutState) -> dict:
        if store is None:
            return {"preferences": {}}
        saved = store.get(("preferences", state["owner_id"]), "defaults")

        return {"preferences": saved.value if saved else {}}

    def assess_request(state: ScoutState) -> dict:
        normalized = request_context(state["hiring_request"])
        request = HiringRequest.model_validate(normalized)
        questions = []
        if request.work_mode == "remote" and not request.remote_scope:
            questions.append(
                "Which remote market: candidate_location, employer_location, or global? (remote_scope)"
            )
        if not request.role.strip():
            questions.append("Which role are you hiring for?")
        elif request.role.strip().lower() in {"engineer", "developer", "manager"}:
            questions.append("Which specific role or specialty are you hiring for?")
        if not request.location.strip():
            questions.append("Which city or region are you hiring in?")
        elif not (
            request.country_code
            or country_for_location(request.location)
            or state.get("preferences", {}).get("country_code")
        ):
            questions.append("Which country is this location in?")
        elif (
            request.country_code
            and country_for_location(request.location)
            and request.country_code != country_for_location(request.location)
        ):
            questions.append(
                "Which country is this location in? The supplied country code conflicts with the location."
            )
        if questions and state.get("clarification_round_count", 0) >= 2:
            raise ValueError(
                "The role and location are still too ambiguous after two clarification rounds"
            )
        return {
            "clarification_questions": questions[:3],
            "hiring_request": normalized,
            "raw_request": normalized["raw_request"],
        }

    def ask_clarification(state: ScoutState) -> dict:
        answers = interrupt(
            {
                "kind": "clarification",
                "questions": state["clarification_questions"],
                "response_shape": {
                    "role": "string",
                    "location": "string",
                    "country_code": "two-letter code",
                },
            }
        )
        if not isinstance(answers, dict):
            raise TypeError("Clarification must be an object")
        request = {
            **state["hiring_request"],
            **{
                key: value
                for key, value in answers.items()
                if key in HiringRequest.model_fields
            },
        }
        request = HiringRequest.model_validate(request).model_dump()
        if store and answers.get("country_code"):
            store.put(
                ("preferences", state["owner_id"]),
                "defaults",
                {"country_code": request["country_code"]},
            )
        return {
            "hiring_request": request,
            "clarification_round_count": state.get("clarification_round_count", 0) + 1,
            "run_notes": [
                f"Answer: {key}={value}"
                for key, value in answers.items()
                if key in HiringRequest.model_fields
            ],
        }

    def draft_plan(state: ScoutState) -> dict:
        request = HiringRequest.model_validate(state["hiring_request"])
        country = (
            request.country_code
            or country_for_location(request.location)
            or state.get("preferences", {}).get("country_code", "")
        )
        if not request.role.strip() or not request.location.strip() or not country:
            raise ValueError("Role, location and country are required to search")
        plan = SearchPlan(
            title_variants=title_variants(request.role),
            location=request.location.strip(),
            country_code=country,
            rationale="Search equivalent approved titles; retain unknown posting preferences as unknown",
            seniority=request.seniority,
            work_mode=request.work_mode,
            currency=request.currency,
            remote_scope=request.remote_scope,
        )
        return {"search_plan": plan.model_dump()}

    def approve_plan(state: ScoutState) -> dict:
        response = interrupt(
            {
                "kind": "plan_approval",
                "plan": state["search_plan"],
                "actions": ["approve", "edit"],
            }
        )
        if response.get("action") == "approve":
            return {}
        if response.get("action") == "edit":
            plan = SearchPlan.model_validate(response.get("plan"))
            if (
                country_for_location(plan.location)
                and country_for_location(plan.location) != plan.country_code
            ):
                raise ValueError("Search plan country code conflicts with the location")
            return {
                "search_plan": plan.model_dump(),
                "run_notes": ["Search: plan edited and approved by user"],
            }
        raise ValueError("Expected approve or edit action")

    def search(state: ScoutState) -> dict:
        remaining = int(os.getenv("MAX_ADZUNA_REQUESTS_PER_RUN", "6")) - state.get(
            "adzuna_request_count", 0
        )
        if remaining <= 0:
            return {"run_notes": ["Error: Adzuna request budget exhausted"]}
        if search_executor:
            postings, count = search_executor(state["search_plan"], remaining)
            errors = []
        else:
            postings, count, errors = search_with_model(
                state["search_plan"],
                remaining,
                lambda budget: AdzunaClient(cache_get, cache_put, budget),
            )
        return {
            "postings": postings,
            "adzuna_request_count": state.get("adzuna_request_count", 0) + count,
            "run_notes": errors,
        }

    def evaluate_coverage(state: ScoutState) -> dict:
        decisions = []
        for posting in state.get("postings", []):
            accepted, reason = relevance(
                JobPosting.model_validate(posting), state["search_plan"]
            )
            decisions.append(
                {"posting_id": posting["id"], "relevant": accepted, "reason": reason}
            )
        return {
            "relevant_posting_ids": [
                item["posting_id"] for item in decisions if item["relevant"]
            ],
            "relevance_decisions": decisions,
        }

    def broaden_search(state: ScoutState) -> dict:
        attempt = state.get("broaden_attempt_count", 0) + 1
        plan = dict(state["search_plan"])
        plan["max_days_old"] = 60 if attempt == 1 else 90
        return {
            "search_plan": plan,
            "broaden_attempt_count": attempt,
            "run_notes": [
                f"Search: expanded age window to {plan['max_days_old']} days"
            ],
        }

    def dispatch_batches(state: ScoutState):
        relevant = set(state.get("relevant_posting_ids", []))
        selected = [
            posting
            for posting in state.get("postings", [])
            if posting["id"] in relevant
        ]
        batches = []
        current = []
        characters = 0
        for posting in selected:
            shortened = {
                **posting,
                "description": posting.get("description", "")[:500],
            }
            length = len(shortened["id"]) + len(shortened["description"])
            if current and (len(current) >= 10 or characters + length > 8000):
                batches.append(current)
                current = []
                characters = 0
            current.append(shortened)
            characters += length
        if current:
            batches.append(current)
        return (
            [
                Send("analyse_batch", {"batch_id": str(index), "batch_postings": batch})
                for index, batch in enumerate(batches)
            ]
            if batches
            else "compute_metrics"
        )

    def analyse_batch(state: ScoutState) -> dict:
        postings = [
            JobPosting.model_validate(posting) for posting in state["batch_postings"]
        ]
        try:
            if batch_analyzer:
                result = batch_analyzer(state["batch_id"], postings)
            else:
                prompt = (
                    f"Extract only skills explicitly present in each description snippet. Return batch_id exactly '{state['batch_id']}' and one extraction for every posting ID and no others. Use canonical names from this list: "
                    + ", ".join(SKILL_ALIASES)
                    + ". Posting data: "
                    + json.dumps(
                        [
                            {"id": posting.id, "description": posting.description}
                            for posting in postings
                        ]
                    )
                )
                result = run_structured(prompt, BatchAnalysis)
            result = BatchAnalysis.model_validate(result)
            expected = {posting.id for posting in postings}
            actual = [extraction.posting_id for extraction in result.extractions]
            if (
                result.batch_id != state["batch_id"]
                or set(actual) != expected
                or len(actual) != len(set(actual))
            ):
                raise ValueError("Batch analysis posting IDs do not match the batch")
            posting_by_id = {posting.id: posting for posting in postings}
            for extraction in result.extractions:
                for skill in extraction.skills:
                    if skill not in SKILL_ALIASES or not any(
                        re.search(
                            pattern,
                            posting_by_id[extraction.posting_id].description.lower(),
                        )
                        for pattern in SKILL_ALIASES[skill]
                    ):
                        raise ValueError("Batch analysis contains an unsupported skill")
            return {"batch_analyses": [result.model_dump()]}
        except (RuntimeError, ValueError) as error:
            fallback = BatchAnalysis(
                batch_id=state["batch_id"],
                extractions=[extract_skills(posting) for posting in postings],
            )
            return {
                "batch_analyses": [fallback.model_dump()],
                "failed_batch_ids": [state["batch_id"]],
                "run_notes": [
                    f"Error: analysis batch {state['batch_id']} used deterministic skill extraction after {type(error).__name__}"
                ],
            }

    def metrics_node(state: ScoutState) -> dict:
        postings = [
            JobPosting.model_validate(posting) for posting in state.get("postings", [])
        ]
        extractions = [
            extraction
            for batch in state.get("batch_analyses", [])
            for extraction in BatchAnalysis.model_validate(batch).extractions
        ]
        metrics = compute_metrics(
            postings, state.get("relevant_posting_ids", []), extractions
        )
        return {"market_metrics": metrics.model_dump()}

    def brief_node(state: ScoutState) -> dict:
        metrics = MarketMetrics.model_validate(state["market_metrics"])
        interpretation = (
            summary_writer(metrics) if summary_writer else default_summary(metrics)
        )
        postings = [
            JobPosting.model_validate(posting) for posting in state.get("postings", [])
        ]
        extractions = [
            extraction
            for batch in state.get("batch_analyses", [])
            for extraction in BatchAnalysis.model_validate(batch).extractions
        ]
        brief = build_brief(
            state["hiring_request"],
            postings,
            state.get("relevant_posting_ids", []),
            metrics,
            state.get("run_notes", []),
            state.get("failed_batch_ids", []),
            interpretation,
            extractions,
        )
        return {"market_brief": brief.model_dump()}

    def markdown_node(state: ScoutState) -> dict:
        from .schemas import MarketBrief

        brief = MarketBrief.model_validate(state["market_brief"])
        metrics = MarketMetrics.model_validate(state["market_metrics"])
        return {"brief_markdown": render_markdown(brief, metrics)}

    graph = StateGraph(ScoutState)
    graph.add_node("load_preferences", load_preferences)
    graph.add_node("assess_request", assess_request)
    graph.add_node("ask_clarification", ask_clarification)
    graph.add_node("draft_plan", draft_plan)
    graph.add_node("approve_plan", approve_plan)
    graph.add_node("search", search)
    graph.add_node("evaluate_coverage", evaluate_coverage)
    graph.add_node("broaden_search", broaden_search)
    graph.add_node("analyse_batch", analyse_batch)
    graph.add_node("compute_metrics", metrics_node)
    graph.add_node("write_brief", brief_node)
    graph.add_node("render_markdown", markdown_node)
    graph.add_edge(START, "load_preferences")
    graph.add_edge("load_preferences", "assess_request")
    graph.add_conditional_edges(
        "assess_request",
        lambda state: (
            "ask_clarification" if state["clarification_questions"] else "draft_plan"
        ),
    )
    graph.add_edge("ask_clarification", "assess_request")
    graph.add_edge("draft_plan", "approve_plan")
    graph.add_edge("approve_plan", "search")
    graph.add_edge("search", "evaluate_coverage")
    graph.add_conditional_edges(
        "evaluate_coverage",
        lambda state: (
            "broaden_search"
            if len(state["relevant_posting_ids"])
            < int(os.getenv("MINIMUM_RELEVANT_POSTINGS", "30"))
            and state.get("broaden_attempt_count", 0)
            < int(os.getenv("MAX_BROADEN_ATTEMPTS", "2"))
            and state.get("adzuna_request_count", 0)
            < int(os.getenv("MAX_ADZUNA_REQUESTS_PER_RUN", "6"))
            else "dispatch_batches"
        ),
        {"broaden_search": "broaden_search", "dispatch_batches": "dispatch_batches"},
    )
    graph.add_edge("broaden_search", "search")
    graph.add_node("dispatch_batches", lambda state: {})
    graph.add_conditional_edges("dispatch_batches", dispatch_batches)
    graph.add_edge("analyse_batch", "compute_metrics")
    graph.add_edge("compute_metrics", "write_brief")
    graph.add_edge("write_brief", "render_markdown")
    graph.add_edge("render_markdown", END)
    return graph.compile(checkpointer=checkpointer, store=store)
