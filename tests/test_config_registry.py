"""Tests for option validation and the template registry."""

from __future__ import annotations

import pytest

from lazy_lanzy import config
from lazy_lanzy.config import (
    InitOptions,
    ProjectName,
    validate_database,
    validate_project_name,
    validate_python_version,
)
from lazy_lanzy.errors import (
    PlannedTemplateError,
    UnknownTemplateError,
    UsageError,
)
from lazy_lanzy.registry import TemplateRegistry, build_default_registry, registry


def test_validate_project_name_derives_forms() -> None:
    project = validate_project_name("Procurement-System")
    assert project == ProjectName(
        slug="procurement-system",
        title="Procurement System",
        python_module="procurement_system",
        raw="Procurement-System",
    )


def test_validate_project_name_strips_surrounding_whitespace() -> None:
    project = validate_project_name("  my_app2  ")
    assert project.slug == "my_app2"
    assert project.title == "My App2"
    assert project.python_module == "my_app2"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "1app",
        "-app",
        "my app",
        "my.app",
        "my/app",
        "..\\escape",
        "../escape",
        "app-",
        "app-",
        "my--app",
        "my__app",
        "a" * 65,
        "caf\u00e9",
        "con",
        "NUL",
        "COM1",
        "lpt9",
        "class",
    ],
)
def test_validate_project_name_rejects_unsafe_names(raw: str) -> None:
    with pytest.raises(UsageError) as excinfo:
        validate_project_name(raw)
    assert excinfo.value.exit_code == 2
    assert excinfo.value.hint


def test_validate_project_name_rejects_none() -> None:
    with pytest.raises(UsageError):
        validate_project_name(None)  # type: ignore[arg-type]


@pytest.mark.parametrize("version", ["3.11", "3.12", "3.13", "3.14"])
def test_validate_python_version_accepts_supported(version: str) -> None:
    assert validate_python_version(version) == version


@pytest.mark.parametrize("version", ["", "3.10", "3.15", "4.0", "3.12.1"])
def test_validate_python_version_rejects_unsupported(version: str) -> None:
    with pytest.raises(UsageError) as excinfo:
        validate_python_version(version)
    assert excinfo.value.exit_code == 2


def test_validate_database_accepts_only_sqlite() -> None:
    assert validate_database("SQLite") == "sqlite"
    assert validate_database(" sqlite ") == "sqlite"
    for value in ("", "postgres", "postgresql", "mysql"):
        with pytest.raises(UsageError) as excinfo:
            validate_database(value)
        assert "SQLite" in excinfo.value.hint


def test_default_registry_has_one_available_template() -> None:
    available = registry.available()
    assert [spec.id for spec in available] == [
        "django-labb",
        "django-portfolio",
        "django-rest-api",
    ]
    spec = registry.get("django-labb")
    assert spec.version == config.SCAFFOLD_VERSION
    assert spec.python_versions == ("3.11", "3.12", "3.13", "3.14")
    assert spec.default_python == "3.12"
    assert spec.databases == ("sqlite",)
    assert spec.required_vars
    assert [step.id for step in spec.post_generation_steps] == ["uv-lock", "install"]
    assert spec.post_generation_steps[0].requires_network is True
    assert spec.post_generation_steps[0].optional is True


def test_registry_lookup_is_case_insensitive() -> None:
    assert registry.get("Django-Labb").id == "django-labb"
    assert registry.get("  django-labb ").id == "django-labb"


@pytest.mark.parametrize(
    "template_id",
    [
        "django-basic",
        "django-enterprise",
        "django-htmx",
        "fastapi",
        "python-cli",
        "python-library",
    ],
)
def test_roadmap_templates_are_registered_but_unavailable(template_id: str) -> None:
    spec = next(spec for spec in registry.all() if spec.id == template_id)
    assert spec.available is False
    assert spec.status == "planned"
    with pytest.raises(PlannedTemplateError) as excinfo:
        registry.get(template_id)
    assert excinfo.value.exit_code == 2
    assert "roadmap" in excinfo.value.message
    assert "django-labb" in (excinfo.value.hint or "")


def test_unknown_template_raises_usage_error() -> None:
    with pytest.raises(UnknownTemplateError) as excinfo:
        registry.get("does-not-exist")
    assert excinfo.value.exit_code == 2
    assert "django-labb" in (excinfo.value.hint or "")


def test_registry_rejects_duplicate_ids() -> None:
    custom = TemplateRegistry()
    custom.register(registry.get("django-labb"))
    with pytest.raises(ValueError):
        custom.register(registry.get("django-labb"))


def test_registries_are_independent() -> None:
    first = build_default_registry()
    first.register(
        type(registry.get("django-labb"))(
            id="custom",
            title="Custom",
            version="0.0.1",
            description="Test preset",
            status="planned",
        )
    )
    second = build_default_registry()
    assert [spec.id for spec in first.all()] != [spec.id for spec in second.all()]
    assert len(second.available()) == 3


def test_init_options_defaults() -> None:
    options = InitOptions(project=validate_project_name("demo"))
    assert options.template_id == "django-labb"
    assert options.python_version == "3.12"
    assert options.database == "sqlite"
    assert options.ai_docs is True
    assert options.tests_enabled is True
    assert options.force is False
    assert options.lock is False
    assert options.install is False
