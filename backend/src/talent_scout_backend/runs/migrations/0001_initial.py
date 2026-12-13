import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="AdzunaSearchCache",
            fields=[
                (
                    "cache_key",
                    models.CharField(max_length=64, primary_key=True, serialize=False),
                ),
                ("response_data", models.JSONField()),
                ("fetched_at", models.DateTimeField(auto_now=True)),
                ("expires_at", models.DateTimeField()),
            ],
        ),
        migrations.CreateModel(
            name="ScoutRun",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("owner_id", models.CharField(max_length=64)),
                ("thread_id", models.UUIDField(default=uuid.uuid4, unique=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("CREATED", "Created"),
                            ("RUNNING", "Running"),
                            ("WAITING_FOR_INPUT", "Waiting For Input"),
                            ("COMPLETED", "Completed"),
                            ("FAILED", "Failed"),
                        ],
                        default="CREATED",
                        max_length=24,
                    ),
                ),
                ("request_data", models.JSONField(default=dict)),
                ("pending_interrupt", models.JSONField(blank=True, null=True)),
                ("result_json", models.JSONField(blank=True, null=True)),
                ("result_markdown", models.TextField(blank=True)),
                ("run_notes", models.JSONField(default=list)),
                ("error_code", models.CharField(blank=True, max_length=64)),
                ("error_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("lease_expires_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={
                "indexes": [
                    models.Index(
                        fields=["owner_id", "created_at"],
                        name="runs_scoutr_owner_i_7ab0ba_idx",
                    )
                ],
            },
        ),
        migrations.CreateModel(
            name="ScoutRunPosting",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("source_job_id", models.CharField(max_length=128)),
                ("posting", models.JSONField()),
                (
                    "run",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="postings",
                        to="runs.scoutrun",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("run", "source_job_id"), name="unique_run_posting"
                    )
                ],
            },
        ),
    ]
