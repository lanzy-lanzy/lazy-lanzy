"""Production settings.

Configure everything through environment variables (see ``.env.example``).
Choosing this module requires a real ``DJANGO_SECRET_KEY`` and at least one
``DJANGO_ALLOWED_HOSTS`` entry; startup fails loudly otherwise.
"""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured

from config.security import entries, production_errors

from .base import *  # noqa: F403

DEBUG = False

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "").strip()
for error in production_errors(os.environ):
    raise ImproperlyConfigured(f"Missing or unsafe production setting: {error}")

ALLOWED_HOSTS = entries(os.environ, "DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = entries(os.environ, "DJANGO_CSRF_TRUSTED_ORIGINS")
TRUSTED_PROXY_IPS = entries(os.environ, "DJANGO_TRUSTED_PROXY_IPS")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe": {"()": "config.security.SafeFormatter"}},
    "handlers": {"safe": {"class": "logging.StreamHandler", "formatter": "safe"}},
    "loggers": {
        name: {"handlers": ["safe"], "level": level, "propagate": False}
        for name, level in (("django", "WARNING"), ("django.server", "WARNING"),
                            ("apps", "WARNING"), ("application.security", "INFO"))
    },
}

# HTTPS and cookie hardening. Terminate TLS at the proxy or load balancer.
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Only enable this behind a proxy you control that sets X-Forwarded-Proto.
if os.environ.get("DJANGO_BEHIND_TLS_PROXY", "").strip().lower() in {"1", "true", "yes"}:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
[% if dashboard %]
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_FROM_EMAIL", "noreply@example.com")
EMAIL_TIMEOUT = 10
[% endif %]

PUBLIC_SIGNUP = os.environ.get("DJANGO_PUBLIC_SIGNUP", "").strip().lower() in {"1", "true", "yes"}
MIDDLEWARE = ["config.security.RequestGuard", *MIDDLEWARE]  # noqa: F405
