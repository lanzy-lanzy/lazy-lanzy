"""Tests for project configuration and shared model bases."""

from __future__ import annotations

import importlib
import sys

import pytest
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import Client

from apps.common.models import TimeStampedModel

PRODUCTION_TEST_SECRET = "test-only-production-secret-value-at-least-fifty-characters"


def test_drf_stack_is_installed() -> None:
    assert "rest_framework" in settings.INSTALLED_APPS
    assert "drf_spectacular" in settings.INSTALLED_APPS
    assert "corsheaders" in settings.INSTALLED_APPS
    assert "corsheaders.middleware.CorsMiddleware" in settings.MIDDLEWARE


def test_project_apps_are_registered() -> None:
    labels = {config.label for config in apps.get_app_configs()}

    assert {"core", "accounts", "common", "items"} <= labels


def test_timestamped_model_is_abstract() -> None:
    assert TimeStampedModel._meta.abstract is True
    field_names = {field.name for field in TimeStampedModel._meta.fields}

    assert {"created_at", "updated_at"} <= field_names


def test_production_settings_require_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SECRET_KEY", "")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.com")
    sys.modules.pop("config.settings.production", None)

    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        importlib.import_module("config.settings.production")


def test_production_settings_require_allowed_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SECRET_KEY", PRODUCTION_TEST_SECRET)
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "")
    sys.modules.pop("config.settings.production", None)

    with pytest.raises(ImproperlyConfigured, match="DJANGO_ALLOWED_HOSTS"):
        importlib.import_module("config.settings.production")


def test_production_settings_reject_short_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SECRET_KEY", "too-short")
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.com")
    sys.modules.pop("config.settings.production", None)

    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        importlib.import_module("config.settings.production")


def test_production_settings_load_with_required_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DJANGO_SECRET_KEY", PRODUCTION_TEST_SECRET)
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.com")
    sys.modules.pop("config.settings.production", None)

    production = importlib.import_module("config.settings.production")
    try:
        assert production.DEBUG is False
        assert production.ALLOWED_HOSTS == ["example.com"]
        assert production.SECURE_SSL_REDIRECT is True
    finally:
        sys.modules.pop("config.settings.production", None)
