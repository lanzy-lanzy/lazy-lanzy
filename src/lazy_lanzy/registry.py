"""Template registry.

The registry is the single source of truth for which presets exist, which are
implemented, what inputs they require, and which optional post-generation
steps they understand. Lazy-Lanzy ships three Django presets
and registers the roadmap presets as explicitly unavailable so the CLI can
explain their status instead of pretending they work.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from lazy_lanzy.config import (
    DEFAULT_DATABASE,
    DEFAULT_PYTHON_VERSION,
    DEFAULT_TEMPLATE,
    GENERATOR_VERSION,
    SUPPORTED_DATABASES,
    SUPPORTED_PYTHON_VERSIONS,
    TEMPLATE_DJANGO_PORTFOLIO,
    TEMPLATE_DJANGO_REST_API,
    TEMPLATE_VERSIONS,
)
from lazy_lanzy.errors import PlannedTemplateError, UnknownTemplateError


@dataclass(frozen=True)
class PostGenerationStep:
    """An optional step that may run after files are rendered."""

    id: str
    description: str
    requires_network: bool = False
    optional: bool = True


@dataclass(frozen=True)
class TemplateSpec:
    """Description of one project preset."""

    id: str
    title: str
    version: str
    description: str
    status: str
    python_versions: tuple[str, ...] = ()
    default_python: str = DEFAULT_PYTHON_VERSION
    databases: tuple[str, ...] = ()
    default_database: str = DEFAULT_DATABASE
    required_vars: tuple[str, ...] = ()
    post_generation_steps: tuple[PostGenerationStep, ...] = ()
    roadmap: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)
    template_dir: str = ""
    supports_dashboard: bool = False

    @property
    def resolved_template_dir(self) -> str:
        return self.template_dir or self.id.replace("-", "_")

    @property
    def available(self) -> bool:
        return self.status == "available"


class TemplateRegistry:
    """In-memory registry with explicit lookup errors."""

    def __init__(self) -> None:
        self._specs: dict[str, TemplateSpec] = {}

    def register(self, spec: TemplateSpec) -> None:
        if spec.id in self._specs:
            raise ValueError(f"Template {spec.id!r} is already registered")
        self._specs[spec.id] = spec

    def get(self, template_id: str) -> TemplateSpec:
        """Return a spec by id, raising helpful usage errors when unavailable."""
        key = (template_id or "").strip().lower()
        spec = self._specs.get(key)
        if spec is None:
            known = ", ".join(spec.id for spec in self._specs.values())
            raise UnknownTemplateError(
                f"Unknown template: {template_id!r}.",
                hint=f"Available templates: {', '.join(s.id for s in self.available())}. "
                f"Known presets (including roadmap): {known}.",
            )
        if not spec.available:
            roadmap = spec.roadmap or "It is planned for a future release."
            raise PlannedTemplateError(
                f"Template {spec.id!r} is registered as a roadmap preset and is not available "
                f"in lazy-lanzy {GENERATOR_VERSION}.",
                hint=f"{roadmap} Use --template django-labb for now.",
            )
        return spec

    def available(self) -> list[TemplateSpec]:
        return [spec for spec in self._specs.values() if spec.available]

    def planned(self) -> list[TemplateSpec]:
        return [spec for spec in self._specs.values() if not spec.available]

    def all(self) -> list[TemplateSpec]:
        return list(self._specs.values())


def build_default_registry() -> TemplateRegistry:
    registry = TemplateRegistry()

    registry.register(
        TemplateSpec(
            id=DEFAULT_TEMPLATE,
            title="Django + labb",
            version=TEMPLATE_VERSIONS["django-labb"],
            description=(
                "Runnable server-rendered Django project with Django Templates, labb components "
                "(django-cotton), Tailwind CSS 4, daisyUI 5, SQLite, tests, and AI documentation."
            ),
            status="available",
            python_versions=SUPPORTED_PYTHON_VERSIONS,
            default_python=DEFAULT_PYTHON_VERSION,
            databases=SUPPORTED_DATABASES,
            default_database=DEFAULT_DATABASE,
            required_vars=(
                "project_name",
                "project_title",
                "python_module",
                "python_version",
                "database",
                "database_display",
                "ai_docs",
                "tests_enabled",
                "dashboard",
                "dashboard_theme",
            ),
            post_generation_steps=(
                PostGenerationStep(
                    id="uv-lock",
                    description="Resolve dependencies and write uv.lock using `uv lock`.",
                    requires_network=True,
                    optional=True,
                ),
                PostGenerationStep(
                    id="install",
                    description=(
                        "Install Python and Node dependencies (`uv sync`, `npm install`) "
                        "and build CSS (`uv run labb build`)."
                    ),
                    requires_network=True,
                    optional=True,
                ),
            ),
            tags=("django", "labb", "tailwind", "daisyui", "sqlite"),
            template_dir="django_labb",
            supports_dashboard=True,
        )
    )

    registry.register(
        TemplateSpec(
            id=TEMPLATE_DJANGO_PORTFOLIO,
            title="Django Portfolio",
            version=TEMPLATE_VERSIONS["django-portfolio"],
            description=(
                "Editorial personal or studio portfolio with hero, filterable case-study "
                "projects, Unpoly modals, skills bento grid, timeline, writing, working "
                "contact inbox, light/dark toggle, and sample data seeder."
            ),
            status="available",
            python_versions=SUPPORTED_PYTHON_VERSIONS,
            default_python=DEFAULT_PYTHON_VERSION,
            databases=SUPPORTED_DATABASES,
            default_database=DEFAULT_DATABASE,
            required_vars=(
                "project_name",
                "project_title",
                "python_module",
                "python_version",
                "database",
                "database_display",
                "ai_docs",
                "tests_enabled",
            ),
            post_generation_steps=(
                PostGenerationStep(
                    id="uv-lock",
                    description="Resolve dependencies and write uv.lock using `uv lock`.",
                    requires_network=True,
                    optional=True,
                ),
                PostGenerationStep(
                    id="install",
                    description=(
                        "Install Python and Node dependencies (`uv sync`, `npm install`) "
                        "and build CSS (`uv run labb build`)."
                    ),
                    requires_network=True,
                    optional=True,
                ),
            ),
            tags=("django", "portfolio", "tailwind", "daisyui", "alpine", "unpoly", "sqlite"),
            template_dir="django_portfolio",
            supports_dashboard=False,
        )
    )

    registry.register(
        TemplateSpec(
            id=TEMPLATE_DJANGO_REST_API,
            title="Django REST API",
            version=TEMPLATE_VERSIONS["django-rest-api"],
            description=(
                "Production-ready REST API backend with Django REST Framework, OpenAPI 3 "
                "(Swagger UI & ReDoc), JWT auth, versioned /api/v1/ routes, filtering, "
                "CORS, standardized error envelopes, and APIClient tests."
            ),
            status="available",
            python_versions=SUPPORTED_PYTHON_VERSIONS,
            default_python=DEFAULT_PYTHON_VERSION,
            databases=SUPPORTED_DATABASES,
            default_database=DEFAULT_DATABASE,
            required_vars=(
                "project_name",
                "project_title",
                "python_module",
                "python_version",
                "database",
                "database_display",
                "ai_docs",
                "tests_enabled",
            ),
            post_generation_steps=(
                PostGenerationStep(
                    id="uv-lock",
                    description="Resolve dependencies and write uv.lock using `uv lock`.",
                    requires_network=True,
                    optional=True,
                ),
                PostGenerationStep(
                    id="install",
                    description="Install Python dependencies with `uv sync`.",
                    requires_network=True,
                    optional=True,
                ),
            ),
            tags=("django", "rest-api", "drf", "openapi", "jwt", "sqlite"),
            template_dir="django_rest_api",
            supports_dashboard=False,
        )
    )

    roadmap = [
        (
            "django-basic",
            "Django without the labb component layer.",
            "It is planned as a lighter Django Templates preset.",
        ),
        (
            "django-enterprise",
            "Layered Django layout for larger teams.",
            "It is planned as an opinionated, service-oriented Django layout.",
        ),
        (
            "django-htmx",
            "Django with HTMX interactivity.",
            "It is planned to pair Django Templates with HTMX.",
        ),
        (
            "fastapi",
            "FastAPI service preset.",
            f"It is planned as a Python API service preset; no files exist for it in {GENERATOR_VERSION}.",
        ),
        (
            "python-cli",
            "Python command-line application preset.",
            f"It is planned as a Python CLI preset; no files exist for it in {GENERATOR_VERSION}.",
        ),
        (
            "python-library",
            "Python library package preset.",
            f"It is planned as a distributable library preset; no files exist for it in {GENERATOR_VERSION}.",
        ),
    ]
    for template_id, title, note in roadmap:
        registry.register(
            TemplateSpec(
                id=template_id,
                title=title,
                version="unreleased",
                description=title,
                status="planned",
                roadmap=note,
            )
        )

    return registry


registry = build_default_registry()
