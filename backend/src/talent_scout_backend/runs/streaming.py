import json

from rest_framework.renderers import JSONRenderer


class EventStreamRenderer(JSONRenderer):
    media_type = "text/event-stream"
    format = "sse"


def encode_event(kind, payload):
    if kind == "keepalive":
        return ": keepalive\n\n"
    return f"event: {kind}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


STAGES = {
    "load_preferences": ("understand", "Loading saved preferences"),
    "assess_request": ("understand", "Understanding the hiring request"),
    "retry_interpretation": ("understand", "Waiting to retry request interpretation"),
    "incomplete_intake": ("understand", "Request needs more detail"),
    "ask_clarification": ("understand", "Clarifying the hiring request"),
    "draft_plan": ("plan", "Preparing the search plan"),
    "approve_plan": ("plan", "Reviewing search permission"),
    "search": ("search", "Searching Adzuna postings"),
    "evaluate_coverage": ("search", "Checking posting coverage"),
    "broaden_search": ("search", "Broadening the search"),
    "dispatch_batches": ("analyse", "Preparing analysis batches"),
    "analyse_batch": ("analyse", "Analysing a posting batch"),
    "compute_metrics": ("analyse", "Calculating market metrics"),
    "write_brief": ("brief", "Preparing the market brief"),
    "render_markdown": ("brief", "Validating and formatting the brief"),
}


def task_activity(task):
    name = task.get("name")
    if name not in STAGES:
        return None
    stage, message = STAGES[name]
    finished = "result" in task
    status = "completed" if finished else "running"
    if task.get("interrupts"):
        status = "waiting"
        message = (
            "Your input is needed"
            if stage == "understand"
            else "Search plan ready for review"
        )
    elif task.get("error"):
        status, message = "failed", "This step could not complete"
    counts = {}
    result = task.get("result") or {}
    if name == "search" and finished:
        counts["postings"] = len(result.get("postings", []))
        message = f"Retrieved {counts['postings']} postings"
    if name == "evaluate_coverage" and finished:
        counts["relevant"] = len(result.get("relevant_posting_ids", []))
        message = f"Found {counts['relevant']} relevant postings"
    if name == "broaden_search" and finished:
        days = result.get("search_plan", {}).get("max_days_old")
        if days:
            message = f"Broadened search to the last {days} days"
    if name == "analyse_batch" and finished:
        counts["batches"] = 1
        if result.get("failed_batch_ids"):
            status, message = (
                "warning",
                "Rejected unsupported skill claims; retained verified evidence"
                if any("rejected" in note for note in result.get("run_notes", []))
                else "Batch used deterministic fallback after model analysis failed",
            )
        else:
            message = "Posting batch analysed"
    if (
        finished
        and status == "completed"
        and name
        not in {"search", "evaluate_coverage", "broaden_search", "analyse_batch"}
    ):
        message += " · done"
    return {
        "task_id": task["id"],
        "stage": stage,
        "node": name,
        "status": status,
        "message": message,
        "counts": counts,
    }
