import uuid

from django.db import models


class ScoutRun(models.Model):
    class Status(models.TextChoices):
        CREATED = "CREATED"
        RUNNING = "RUNNING"
        WAITING_FOR_INPUT = "WAITING_FOR_INPUT"
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_id = models.CharField(max_length=64)
    thread_id = models.UUIDField(default=uuid.uuid4, unique=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.CREATED
    )
    request_data = models.JSONField(default=dict)
    pending_interrupt = models.JSONField(null=True, blank=True)
    result_json = models.JSONField(null=True, blank=True)
    result_markdown = models.TextField(blank=True)
    run_notes = models.JSONField(default=list)
    activity = models.JSONField(default=list)
    error_code = models.CharField(max_length=64, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    lease_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["owner_id", "created_at"])]


class ScoutRunPosting(models.Model):
    run = models.ForeignKey(ScoutRun, on_delete=models.CASCADE, related_name="postings")
    source_job_id = models.CharField(max_length=128)
    posting = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["run", "source_job_id"], name="unique_run_posting"
            )
        ]


class AdzunaSearchCache(models.Model):
    cache_key = models.CharField(max_length=64, primary_key=True)
    response_data = models.JSONField()
    fetched_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()
