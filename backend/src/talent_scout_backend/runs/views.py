import logging
import os
import queue
import threading
import time
from contextvars import copy_context
from datetime import timedelta

from django.db import close_old_connections, transaction
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from langgraph.types import Command
from rest_framework import status
from rest_framework.decorators import api_view, renderer_classes, throttle_classes
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from talent_scout_agent.budget import execution_deadline
from talent_scout_agent.failures import classify
from talent_scout_agent.graph import country_for_location
from talent_scout_agent.intake import validate_answers
from talent_scout_agent.schemas import HiringRequest, SearchPlan

from .models import ScoutRun, ScoutRunPosting
from .runtime import get_graph
from .streaming import EventStreamRenderer, encode_event, task_activity
from .throttles import RunCreateThrottle, RunResumeThrottle

HEARTBEAT_SECONDS = 15


def owner_id(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def serialize_run(run):
    evidence = (
        [
            {
                "id": item.source_job_id,
                "title": item.posting.get("title"),
                "company": item.posting.get("company"),
                "location": item.posting.get("location"),
                "created": item.posting.get("created"),
                "salary_min": item.posting.get("salary_min"),
                "salary_max": item.posting.get("salary_max"),
                "salary_currency": item.posting.get("salary_currency"),
                "salary_period": item.posting.get("salary_period"),
                "url": item.posting.get("url"),
            }
            for item in run.postings.all()
        ]
        if run.status == ScoutRun.Status.COMPLETED
        else []
    )
    return {
        "id": str(run.id),
        "status": run.status,
        "request": run.request_data,
        "pending_interrupt": run.pending_interrupt,
        "result_json": run.result_json,
        "result_markdown": run.result_markdown,
        "run_notes": run.run_notes,
        "activity": run.activity,
        "evidence": evidence,
        "error_code": run.error_code,
        "error_message": run.error_message,
    }


def append_activity(run, event):
    record = {
        **event,
        "sequence": len(run.activity) + 1,
        "timestamp": timezone.now().isoformat(),
    }
    run.activity = [*run.activity, record]
    run.save(update_fields=["activity", "updated_at"])
    return record


def execute(run, graph_input):
    budget_seconds = int(os.getenv("RUN_EXECUTION_BUDGET_SECONDS", "90"))
    run.status = ScoutRun.Status.RUNNING
    run.started_at = run.started_at or timezone.now()
    run.lease_expires_at = timezone.now() + timedelta(seconds=budget_seconds)
    run.save(update_fields=["status", "started_at", "lease_expires_at", "updated_at"])
    deadline_token = execution_deadline.set(time.monotonic() + budget_seconds)
    try:
        yield "run", serialize_run(run)
        graph = get_graph()
        config = {
            "configurable": {"thread_id": str(run.thread_id)},
            "max_concurrency": int(os.getenv("MAX_LLM_CONCURRENCY", "3")),
        }
        result = {}
        interrupted = []
        pending = queue.Queue()
        stop = threading.Event()

        def pump():
            stream = graph.stream(
                graph_input, config, stream_mode=["tasks", "values", "updates"]
            )
            try:
                for item in stream:
                    if stop.is_set():
                        break
                    pending.put(item)
            except Exception as error:  # noqa: BLE001
                pending.put((None, error))
            finally:
                stream.close()
                close_old_connections()
                pending.put((None, None))

        context = copy_context()
        threading.Thread(target=context.run, args=(pump,), daemon=True).start()
        try:
            while True:
                try:
                    mode, data = pending.get(timeout=HEARTBEAT_SECONDS)
                except queue.Empty:
                    yield "keepalive", None
                    continue
                if mode is None:
                    if data is not None:
                        raise data
                    break
                if mode == "tasks":
                    event = task_activity(data)
                    if event:
                        yield "activity", append_activity(run, event)
                elif mode == "values":
                    result = data
                elif mode == "updates" and "__interrupt__" in data:
                    interrupted = data["__interrupt__"]
        finally:
            stop.set()
        run.request_data = result.get("hiring_request", run.request_data)
        run.run_notes = result.get("run_notes", [])
        if interrupted:
            run.status = ScoutRun.Status.WAITING_FOR_INPUT
            run.pending_interrupt = interrupted[0].value
        else:
            if not result.get("market_brief") or not result.get("brief_markdown"):
                raise RuntimeError("Graph ended without a validated brief")
            run.status = ScoutRun.Status.COMPLETED
            run.pending_interrupt = None
            run.result_json = result["market_brief"]
            run.result_markdown = result["brief_markdown"]
            run.finished_at = timezone.now()
            ScoutRunPosting.objects.bulk_create(
                [
                    ScoutRunPosting(
                        run=run, source_job_id=posting["id"], posting=posting
                    )
                    for posting in result.get("postings", [])
                ],
                ignore_conflicts=True,
            )
        run.save()
    except GeneratorExit:
        run.status = ScoutRun.Status.FAILED
        run.pending_interrupt = None
        run.error_code = "STREAM_DISCONNECTED"
        run.error_message = (
            "The connection closed before this run completed. Start a new search."
        )
        run.finished_at = timezone.now()
        run.save()
        raise
    except Exception as error:  # noqa: BLE001 - persist all terminal failures without logging sensitive exception bodies
        logging.getLogger(__name__).error(
            "Scout run failed",
            extra={
                "run_id": str(run.id),
                "exception_type": type(error).__name__,
                "category": classify(error),
            },
        )
        run.status = ScoutRun.Status.FAILED
        run.pending_interrupt = None
        run.error_code = type(error).__name__
        run.error_message = (
            "The run exceeded its time limit. Start a new search."
            if isinstance(error, TimeoutError)
            else "The run could not complete. Start a new search."
        )
        run.finished_at = timezone.now()
        run.save()
        event = {
            "task_id": "failure",
            "stage": "run",
            "node": "run",
            "status": "failed",
            "message": run.error_message,
            "counts": {},
        }
        yield "activity", append_activity(run, event)
    finally:
        execution_deadline.reset(deadline_token)
    yield (
        "error" if run.status == ScoutRun.Status.FAILED else "result",
        serialize_run(run),
    )


def execution_response(request, run, graph_input, response_status=200):
    events = execute(run, graph_input)
    if request.accepted_renderer.format == "sse":

        def stream():
            try:
                for kind, payload in events:
                    yield encode_event(kind, payload)
            finally:
                events.close()

        response = StreamingHttpResponse(
            stream(), content_type="text/event-stream", status=response_status
        )
        response["Cache-Control"] = "no-store, no-cache, no-transform"
        response["X-Accel-Buffering"] = "no"
        return response
    for _ in events:
        pass
    response = Response(serialize_run(run), status=response_status)
    response["Cache-Control"] = "no-store"
    return response


@api_view(["POST"])
@throttle_classes([RunCreateThrottle])
@renderer_classes([JSONRenderer, EventStreamRenderer])
def create_run(request):
    try:
        hiring_request = HiringRequest.model_validate(
            {**dict(request.data), "raw_request": dict(request.data)}
        ).model_dump()
    except ValueError as error:
        return Response({"error": str(error)}, status=status.HTTP_400_BAD_REQUEST)
    run = ScoutRun.objects.create(
        owner_id=owner_id(request), request_data=hiring_request
    )
    return execution_response(
        request,
        run,
        {
            "run_id": str(run.id),
            "owner_id": run.owner_id,
            "hiring_request": hiring_request,
            "postings": [],
            "batch_analyses": [],
            "run_notes": [],
        },
        status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def get_run(request, run_id):
    run = get_object_or_404(ScoutRun, id=run_id, owner_id=owner_id(request))
    if (
        run.status == ScoutRun.Status.RUNNING
        and run.lease_expires_at
        and run.lease_expires_at < timezone.now()
    ):
        run.status = ScoutRun.Status.FAILED
        run.pending_interrupt = None
        run.error_code = "STALE_RUN"
        run.error_message = (
            "The worker stopped before this run completed. Start a new run."
        )
        run.save(
            update_fields=[
                "status",
                "pending_interrupt",
                "error_code",
                "error_message",
                "updated_at",
            ]
        )
    response = Response(serialize_run(run))
    response["Cache-Control"] = "no-store"
    return response


@api_view(["POST"])
@throttle_classes([RunResumeThrottle])
@renderer_classes([JSONRenderer, EventStreamRenderer])
def resume_run(request, run_id):
    run = get_object_or_404(ScoutRun, id=run_id, owner_id=owner_id(request))
    if not run.pending_interrupt:
        return Response(
            {"error": "Run is not waiting for input"}, status=status.HTTP_409_CONFLICT
        )
    if run.pending_interrupt.get("kind") == "clarification":
        try:
            validate_answers(
                dict(request.data),
                run.pending_interrupt.get("question_items", []),
                run.request_data,
            )
        except ValueError as error:
            return Response({"error": str(error)}, status=status.HTTP_400_BAD_REQUEST)
    if run.pending_interrupt.get("kind") == "interpretation_retry" and dict(
        request.data
    ) != {"action": "retry"}:
        return Response({"error": "Expected an explicit retry action"}, status=400)
    if run.pending_interrupt.get("kind") == "intake_incomplete":
        return Response(
            {"error": "Intake is incomplete; start a new request"}, status=409
        )
    if run.pending_interrupt.get("kind") == "plan_approval" and request.data.get(
        "action"
    ) not in {"approve", "edit"}:
        return Response(
            {"error": "Expected approve or edit action"},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if (
        run.pending_interrupt
        and run.pending_interrupt.get("kind") == "plan_approval"
        and request.data.get("action") == "edit"
    ):
        try:
            plan = SearchPlan.model_validate(request.data.get("plan"))
            if (
                country_for_location(plan.location)
                and country_for_location(plan.location) != plan.country_code
            ):
                raise ValueError("Search plan country code conflicts with the location")
        except ValueError as error:
            return Response({"error": str(error)}, status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        updated = ScoutRun.objects.filter(
            id=run.id, status=ScoutRun.Status.WAITING_FOR_INPUT
        ).update(status=ScoutRun.Status.RUNNING)
    if not updated:
        return Response(
            {"error": "Run is not waiting for input"}, status=status.HTTP_409_CONFLICT
        )
    run.refresh_from_db()
    return execution_response(request, run, Command(resume=dict(request.data)))
