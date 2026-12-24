"""Reads the same JOB_COPILOT_* variables as the FastAPI backend, so either server can be started
against the same database with the same environment."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from jobtracker.database import from_url

BASE_DIR = Path(__file__).resolve().parent.parent

# Nothing is signed with this key: there are no sessions, cookies or forms.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)
DEBUG = False
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

SUPABASE_JWT_SECRET = os.environ.get("JOB_COPILOT_SUPABASE_JWT_SECRET", "")
DEV_TOKEN = os.environ.get("JOB_COPILOT_DEV_TOKEN", "dev-token")

INSTALLED_APPS = ["corsheaders", "rest_framework", "applications"]
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "jobtracker.urls"
ASGI_APPLICATION = "jobtracker.asgi.application"
APPEND_SLASH = False

DATABASES = {"default": from_url(os.environ.get(
    "JOB_COPILOT_DATABASE_URL", f"sqlite:///{(BASE_DIR / 'jobcopilot.db').as_posix()}"))}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "UTC"
USE_TZ = True

# Any Chrome extension (the id differs between builds) and localhost, as in the FastAPI backend.
CORS_ALLOWED_ORIGIN_REGEXES = [r"^chrome-extension://[a-z]{32}$", r"^http://localhost(:\d+)?$"]
CORS_ALLOW_CREDENTIALS = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["applications.auth.BearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["applications.auth.IsCaller"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "applications.errors.handler",
    "UNAUTHENTICATED_USER": None,
}
