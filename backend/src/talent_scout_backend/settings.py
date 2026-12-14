import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
for canonical, alternative in (
    ("DATABASE_URL", "NEON_DATABASE_URL"),
    ("DATABASE_URL_DIRECT", "NEON_DATABASE_URL"),
    ("ADZUNA_APP_ID", "ADZUNA_APPLICATION_ID"),
    ("ADZUNA_APP_KEY", "ADZUNA_API_KEY"),
    ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
):
    if not os.getenv(canonical) and os.getenv(alternative):
        os.environ[canonical] = os.environ[alternative]

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "development-only-secret-key")
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
if (
    SECRET_KEY == "development-only-secret-key"
    and os.getenv("SCOUT_TEST_SQLITE") != "1"
    and not DEBUG
):
    raise RuntimeError(
        "DJANGO_SECRET_KEY is required outside tests and local debug mode"
    )
ALLOWED_HOSTS = os.getenv(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver"
).split(",")
ROOT_URLCONF = "talent_scout_backend.urls"
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "corsheaders",
    "talent_scout_backend.runs",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
CORS_ALLOWED_ORIGINS = [os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "None" if not DEBUG else "Lax"
CSRF_COOKIE_SECURE = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {
        "run_create": "10/hour",
        "run_resume": "60/hour",
    },
}

if os.getenv("SCOUT_TEST_SQLITE") == "1":
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    }
else:
    database_url = (
        os.getenv("DATABASE_URL_DIRECT") or os.getenv("DATABASE_URL", "")
        if "migrate" in sys.argv
        else os.getenv("DATABASE_URL", "")
    )
    if not database_url:
        raise RuntimeError("DATABASE_URL is required")
    parsed = urlparse(database_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname,
            "PORT": parsed.port or 5432,
            "OPTIONS": {"sslmode": "require"},
        }
    }
