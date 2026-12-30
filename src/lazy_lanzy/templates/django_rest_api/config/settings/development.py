"""Local development settings for [[ project_title ]]. Never use in production."""

from __future__ import annotations

import os

from .base import *  # noqa: F403

DEBUG = True

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-local-dev-only-[[ project_name ]]-replace-in-production",
)

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver").split(",")
    if host.strip()
]

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

PUBLIC_SIGNUP = os.environ.get("DJANGO_PUBLIC_SIGNUP", "").strip().lower() in {"1", "true", "yes"}
MIDDLEWARE = ["config.security.RequestGuard", *MIDDLEWARE]  # noqa: F405
