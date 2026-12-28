"""Base Django settings shared by every environment.

Environment-specific modules (``development.py`` and ``production.py``) import
everything from here and set ``SECRET_KEY``, ``DEBUG``, and ``ALLOWED_HOSTS``.
"""

from __future__ import annotations

[% if dashboard %]import json
[% endif %]import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # UI layer: django-cotton powers labb component tags in templates.
    "django_cotton",
    "labb",
    # Project apps.
    "apps.core",
    "apps.accounts",
    "apps.common",
]
[% if dashboard %]
CRUD_MODULES = json.loads((BASE_DIR / "config/crud.json").read_text(encoding="utf8"))
INSTALLED_APPS.extend(f"apps.{key}" for key in CRUD_MODULES)
[% endif %]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Exposes request.signals and request.is_datastar for labb reactivity actions.
    "labb.middleware.ReactivityMiddleware",
]

ROOT_URLCONF = "config.urls"

# Explicit template configuration: Cotton's loader resolves <c-...> components
# from templates/cotton/ and from installed apps; labb supplies <c-lb.*>.
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
            "loaders": [
                (
                    "django.template.loaders.cached.Loader",
                    [
                        "django_cotton.cotton_loader.Loader",
                        "django.template.loaders.filesystem.Loader",
                        "django.template.loaders.app_directories.Loader",
                    ],
                )
            ],
            "builtins": [
                "django_cotton.templatetags.cotton",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# SQLite is the only database configured in this starter.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# labb settings: https://labb.io/docs/guide/references/django-settings/
# "__system__" follows the operating system light/dark preference using the
# labb-light and labb-dark themes compiled from the `themes` labb package group.
LABB_SETTINGS = {
    "DEFAULT_THEME": "__system__",
    "REACTIVITY": {
        "QUERY_KEY": "lbr",
        "QUERY_ENCODING": "flat",
    },
}
[% if standalone_auth %]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "core:home"
[% elif dashboard %]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"
DASHBOARD_LAYOUTS = "[[ layouts ]]"
PUBLIC_LANDING = os.environ.get("DJANGO_PUBLIC_LANDING", "[% if public_landing %]1[% endif %]").lower() in {"1", "true", "yes"}
[% endif %]