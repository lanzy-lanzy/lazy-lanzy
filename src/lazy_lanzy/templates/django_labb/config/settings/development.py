"""Local development settings (default for manage.py and pytest).

Never use these values in production: the fallback secret key is deliberately
insecure and DEBUG is enabled.
"""

from __future__ import annotations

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
