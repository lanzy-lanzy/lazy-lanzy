"""Local development settings (default for manage.py and pytest).

Never use these values in production: the fallback secret key is deliberately
insecure and DEBUG is enabled.
"""

from __future__ import annotations

import importlib.util
import os

from .base import *  # noqa: F403

DEBUG = True

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY", "django-insecure-local-development-only-key-change-me"
)

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]

# Bust browser cache for static assets (including labb/Tailwind output.css)
# whenever the underlying file changes on disk during local development.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "apps.common.storage.DevCacheBustingStaticFilesStorage",
    },
}

# Automatically reload the browser in development when templates or CSS change.
if importlib.util.find_spec("django_browser_reload") is not None:
    INSTALLED_APPS = [*INSTALLED_APPS, "django_browser_reload"]  # noqa: F405
    MIDDLEWARE = [
        *MIDDLEWARE,  # noqa: F405
        "django_browser_reload.middleware.BrowserReloadMiddleware",
    ]
