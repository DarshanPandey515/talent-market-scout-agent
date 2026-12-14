from django.urls import path

from .health import health
from .runs.views import create_run, get_run, resume_run

urlpatterns = [
    path("healthz/", health),
    path("api/runs/", create_run),
    path("api/runs/<uuid:run_id>/", get_run),
    path("api/runs/<uuid:run_id>/resume/", resume_run),
]
