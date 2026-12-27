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


def test_labb_stack_is_installed() -> None:
    assert apps.is_installed("django_cotton")
    assert "labb" in settings.INSTALLED_APPS
    assert "labb.middleware.ReactivityMiddleware" in settings.MIDDLEWARE


def test_project_apps_are_registered() -> None:
    labels = {config.label for config in apps.get_app_configs()}

    assert {"core", "accounts", "common"} <= labels


def test_timestamped_model_is_abstract() -> None:
    assert TimeStampedModel._meta.abstract is True
    field_names = {field.name for field in TimeStampedModel._meta.fields}

    assert {"created_at", "updated_at"} <= field_names


def test_development_static_css_url_includes_cache_buster() -> None:
    from django.contrib.staticfiles.storage import staticfiles_storage

    css_url = staticfiles_storage.url("css/output.css")

    assert css_url.startswith("/static/css/output.css?v=")
    version = css_url.split("?v=", maxsplit=1)[1]
    assert version.isdigit()


@pytest.mark.django_db
def test_home_page_stylesheet_link_is_cache_busted(client: Client) -> None:
[% if dashboard %]    response = client.get("/login/")
[% else %]    response = client.get("/")
[% endif %]    html = response.content.decode()

    assert 'href="/static/css/output.css?v=' in html


def test_development_enables_browser_reload() -> None:
    assert "django_browser_reload" in settings.INSTALLED_APPS
    assert "django_browser_reload.middleware.BrowserReloadMiddleware" in settings.MIDDLEWARE


def test_development_uses_uncached_template_loaders() -> None:
    loaders = settings.TEMPLATES[0]["OPTIONS"]["loaders"]
    assert loaders == [
        "django_cotton.cotton_loader.Loader",
        "django.template.loaders.filesystem.Loader",
        "django.template.loaders.app_directories.Loader",
    ]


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
