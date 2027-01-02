"""Shared constants, option validation, and naming helpers."""

from __future__ import annotations

import keyword
import re
from dataclasses import dataclass, field
from pathlib import Path

from lazy_lanzy import __version__
from lazy_lanzy.errors import UsageError

GENERATOR_NAME = "lazy-lanzy"
GENERATOR_VERSION = __version__
# CLI-only releases that share identical template structure with current templates
# do not invalidate existing projects or force unnecessary application upgrades.
COMPATIBLE_TEMPLATE_VERSIONS: frozenset[str] = frozenset(
    {
        "0.6.1",
        "0.6.2",
        "0.6.2.post1",
        "0.6.3",
        "0.6.4",
        "0.6.5",
        "0.6.6",
        "0.6.7",
        "0.6.8",
        "0.6.9",
        "0.7.0",
        "0.7.1",
        "0.7.2",
        "0.7.3",
        "0.7.4",
        "0.7.5",
        "0.7.6",
        "0.7.7",
        "0.7.8",
        "0.7.9",
        "0.7.10",
        "0.7.11",
        "0.7.12",
        "0.7.13",
        "0.7.14",
        "0.7.15",
        GENERATOR_VERSION,
    }
)

MANIFEST_FILENAME = ".lazy-lanzy.json"
MANIFEST_SCHEMA_VERSION = 1

TEMPLATE_DJANGO_LABB = "django-labb"
TEMPLATE_DJANGO_PORTFOLIO = "django-portfolio"
TEMPLATE_DJANGO_REST_API = "django-rest-api"
DEFAULT_TEMPLATE = TEMPLATE_DJANGO_LABB
SCAFFOLD_VERSION = "0.7.14"
TEMPLATE_VERSIONS = {
    TEMPLATE_DJANGO_LABB: SCAFFOLD_VERSION,
    TEMPLATE_DJANGO_PORTFOLIO: SCAFFOLD_VERSION,
    TEMPLATE_DJANGO_REST_API: SCAFFOLD_VERSION,
}
BASELINES = {
    "0.7.13": "0713",
    "0.7.9": "079",
    "0.7.7": "077",  # Also used by the CLI-only 0.7.8 release.
    "0.7.6": "076",
    "0.7.5": "071",  # No existing scaffold files change in 0.7.6.
    "0.7.4": "074",
    "0.7.3": "073",
    "0.7.2": "071",  # Same empty template delta as 0.7.1
    "0.7.1": "071",
    "0.7.0": "070",
    "0.6.9": "069",
    "0.6.8": "068",
    "0.6.7": "067",
    "0.5.0": "050",
    "0.6.5": "065",
    "0.6.6": "066",
    "0.6.0": "060",
    "0.6.1": "061",
    **dict.fromkeys(("0.6.2", "0.6.2.post1", "0.6.3", "0.6.4"), "064"),
}
LAYOUT_FILES = frozenset(
    {
        "apps/accounts/models.py",
        "apps/accounts/migrations/0002_layout.py",
        "apps/widgets/preferences.py",
    }
)
EDITOR_FILES = frozenset(
    {
        "apps/widgets/editor.py",
        "templates/core/editor.html",
        "static/css/editor.css",
        "static/js/editor.js",
    }
)
WIDGET_FILES = frozenset(
    {
        "apps/widgets/__init__.py",
        "apps/widgets/contract.py",
        "apps/widgets/renderer.py",
        "config/pages/overview.json",
        "config/pages/analytics.json",
        "config/page.schema.json",
        "templates/core/widget.html",
        "templates/core/page.html",
    }
)
DEFAULT_PYTHON_VERSION = "3.12"
SUPPORTED_PYTHON_VERSIONS: tuple[str, ...] = ("3.11", "3.12", "3.13", "3.14")
DEFAULT_DATABASE = "sqlite"
SUPPORTED_DATABASES: tuple[str, ...] = ("sqlite",)
DEFAULT_AI_DOCS = True
DEFAULT_TESTS = True
DEFAULT_DASHBOARD = False
DEFAULT_DASHBOARD_THEME = "minimalist"
DASHBOARD_STYLES = {
    "minimalist": "Clean surfaces, subtle borders and compact spacing.",
    "glass": "Translucent panels and layered backgrounds.",
    "neumorphic": "Soft raised surfaces and subtle shadows.",
    "midnight": "Navy sidebar, cobalt selection and crisp white panels.",
    "paper": "Parchment sidebar, serif headings and fine rules.",
    "grove": "Forest sidebar, rounded navigation and sage surfaces.",
    "blueprint": "Squared controls, technical grid and blue rules.",
    "atelier": "Aubergine sidebar, brass details and warm panels.",
}
SUPPORTED_DASHBOARD_THEMES = tuple(DASHBOARD_STYLES)
DASHBOARD_THEME_HINT = (
    "Choose a dashboard style from " + ", ".join(SUPPORTED_DASHBOARD_THEMES) + "."
)
ROLE_FILES = frozenset(
    {
        "apps/accounts/roles.py",
        "apps/accounts/members.py",
        "apps/accounts/migrations/0001_dashboard_roles.py",
        "templates/accounts/users.html",
    }
)
AUTH_FILES = frozenset(
    {
        "apps/accounts/forms.py",
        "apps/accounts/views.py",
        "apps/accounts/urls.py",
        "templates/layouts/auth.html",
        "templates/accounts/form.html",
        "templates/accounts/login.html",
        "templates/accounts/register.html",
        "templates/accounts/reset.html",
        "templates/accounts/reset_sent.html",
        "templates/accounts/reset_confirm.html",
        "templates/accounts/reset_complete.html",
        "templates/accounts/reset_email.txt",
        "templates/accounts/reset_subject.txt",
        "templates/cotton/components/user_menu.html",
        "templates/core/landing.html",
        "static/css/accounts.css",
    }
)
CATALOG_FILES = frozenset(
    f"design/{name}.json" for name in ("components", "motion", "themes", "patterns")
)
UI_FILES = frozenset(
    {
        "design/COMPONENTS.md",
        "templates/core/library.html",
        *(
            f"templates/cotton/ui/{name}.html"
            for name in (
                "grid",
                "navigation",
                "button",
                "menu",
                "field",
                "feedback",
                "progress",
                "overlay",
                "popover",
                "summary",
                "badge",
                "timeline",
                "bar",
            )
        ),
    }
)
DESIGN_FILES = frozenset(
    {
        "design/tokens.json",
        "design/build.py",
        "design/REFERENCE.md",
        "static/css/tokens.css",
        "templates/core/customize.html",
    }
)
METRIC_GUIDES = frozenset(
    f"design/{name}.md"
    for name in (
        "DESIGN_SYSTEM",
        "CARD_GUIDELINES",
        "LAYOUT_RULES",
        "RESPONSIVE_RULES",
        "TABLE_GUIDELINES",
        "ANTI_PATTERNS",
        "VISUAL_QA",
    )
)
WORKSPACE_FILES = frozenset({"static/js/workspace.js", "static/css/workspace.css"})
METRIC_FILES = METRIC_GUIDES | {
    "templates/cotton/dashboard/metric_card.html",
    "templates/core/metric_examples.html",
    "apps/core/templatetags/__init__.py",
    "apps/core/templatetags/dashboard_metrics.py",
    "static/css/metrics.css",
    "static/js/metrics.js",
}
DASHBOARD_FILES = frozenset(
    {
        "config/crud.json",
        "apps/core/navigation.py",
        "apps/core/reports.py",
        "apps/core/tables.py",
        "templates/core/table.html",
        "templates/core/confirm.html",
        "templates/core/report.html",
        "static/js/tables.js",
        "templates/layouts/public.html",
        "templates/layouts/dashboard.html",
        "templates/core/analytics.html",
        "templates/core/settings.html",
        "templates/core/components.html",
        "static/css/dashboard.css",
        "static/js/theme-init.js",
        "static/js/dashboard.js",
        "static/vendor/alpine.min.js",
        "static/vendor/unpoly.min.js",
        "static/vendor/unpoly.min.css",
        "static/vendor/LICENSE-alpine.txt",
        "static/vendor/LICENSE-unpoly.txt",
        *(
            f"templates/cotton/components/{name}.html"
            for name in (
                "dashboard_sidebar",
                "dashboard_topbar",
                "theme_switcher",
                "breadcrumbs",
                "icon",
            )
        ),
        *(
            f"templates/cotton/dashboard/{name}.html"
            for name in (
                "page_header",
                "stat_card",
                "panel",
                "data_table",
                "empty_state",
                "loading_state",
                "filter_bar",
            )
        ),
    }
)

MAX_PROJECT_NAME_LENGTH = 64

# Dependency constraints written into generated pyproject.toml files and used
# by documentation templates. Keep them in sync with the verified stack.
DJANGO_VERSION_SPEC = ">=5.2,<5.3"
LABBUI_VERSION_SPEC = ">=0.5.0,<0.6.0"
DJANGO_COTTON_VERSION_SPEC = ">=2.10.0,<3.0.0"
DJANGO_SHORTCUTS_VERSION_SPEC = ">=1.6"
DJANGO_BROWSER_RELOAD_VERSION_SPEC = ">=1.18"
DRF_VERSION_SPEC = ">=3.15,<4.0"
DRF_SPECTACULAR_VERSION_SPEC = ">=0.28,<1.0"
DRF_SIMPLEJWT_VERSION_SPEC = ">=5.4,<6.0"
DJANGO_FILTER_VERSION_SPEC = ">=25.1,<26.0"
DJANGO_CORS_HEADERS_VERSION_SPEC = ">=4.6,<5.0"
PYTEST_VERSION_SPEC = ">=8.3"
PYTEST_DJANGO_VERSION_SPEC = ">=4.9"
RUFF_VERSION_SPEC = ">=0.11"

DJANGO_SERIES = "5.2 LTS"
LABBUI_SERIES = "0.5"
DJANGO_COTTON_SERIES = "2.x"
TAILWIND_VERSION = "4.3.5"
TAILWIND_SERIES = "4.3"
TAILWIND_CLI_VERSION = "4.3.5"
DAISYUI_VERSION = "5.7.50"
DAISYUI_SERIES = "5.7"

_PROJECT_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*$")
_WINDOWS_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


@dataclass(frozen=True)
class ProjectName:
    """Validated project name with derived display and Python forms."""

    slug: str
    title: str
    python_module: str
    raw: str


@dataclass(frozen=True)
class DashboardSetup:
    modules: tuple[tuple[str, str, dict | None], ...] = ()
    pages: dict[str, dict] = field(default_factory=dict)
    public_landing: bool = False
    layouts: str = "personal"


@dataclass(frozen=True)
class InitOptions:
    """Fully resolved options for one ``init`` run."""

    project: ProjectName
    template_id: str = DEFAULT_TEMPLATE
    python_version: str = DEFAULT_PYTHON_VERSION
    database: str = DEFAULT_DATABASE
    ai_docs: bool = DEFAULT_AI_DOCS
    tests_enabled: bool = DEFAULT_TESTS
    output_dir: Path = field(default_factory=Path)
    force: bool = False
    lock: bool = False
    install: bool = False
    dashboard: bool = DEFAULT_DASHBOARD
    dashboard_theme: str = DEFAULT_DASHBOARD_THEME
    preset: str = "standard"
    standalone_auth: bool = False
    setup: DashboardSetup = field(default_factory=DashboardSetup)


def validate_dashboard_theme(value: str) -> str:
    theme = value.strip().lower()
    if theme not in SUPPORTED_DASHBOARD_THEMES:
        raise UsageError(
            f"Unsupported dashboard theme: {value!r}.",
            hint=DASHBOARD_THEME_HINT,
        )
    return theme


def derive_title(slug: str) -> str:
    """Turn ``procurement-system`` into ``Procurement System``."""
    return " ".join(part.capitalize() for part in re.split(r"[-_]", slug) if part)


def derive_python_module(slug: str) -> str:
    """Turn ``procurement-system`` into ``procurement_system``."""
    return slug.replace("-", "_")


def validate_project_name(raw: str) -> ProjectName:
    """Validate a user-supplied project name and derive its normalized forms.

    Rules keep names safe on Windows, Linux, and macOS and valid as directory
    names, PyPI-style distribution names, and Python identifiers.
    """
    if raw is None:
        raise UsageError("A project name is required.", hint="Example: lazy-lanzy init my-project")

    candidate = raw.strip()
    if not candidate:
        raise UsageError(
            "The project name cannot be empty.",
            hint="Use letters, digits, '-' or '_', starting with a letter (for example my-project).",
        )
    if len(candidate) > MAX_PROJECT_NAME_LENGTH:
        raise UsageError(
            f"The project name is too long ({len(candidate)} characters; "
            f"maximum is {MAX_PROJECT_NAME_LENGTH}).",
            hint="Choose a shorter name (for example my-project).",
        )
    if not candidate.isascii():
        raise UsageError(
            "The project name must contain only ASCII letters, digits, '-' and '_'.",
            hint="Use an ASCII name such as my-project; the display title is derived automatically.",
        )
    if not _PROJECT_NAME_RE.match(candidate):
        raise UsageError(
            f"Invalid project name: {candidate!r}.",
            hint=(
                "Start with a letter and use only letters, digits, single '-' or '_' "
                "separators (for example procurement-system). Path separators, spaces, "
                "dots, and leading digits are not allowed."
            ),
        )

    slug = candidate.lower()
    if slug in _WINDOWS_RESERVED:
        raise UsageError(
            f"The project name {slug!r} is reserved on Windows and cannot be used as a directory name.",
            hint="Choose a different name, for example my-project.",
        )

    module = derive_python_module(slug)
    if not module.isidentifier() or keyword.iskeyword(module):
        raise UsageError(
            f"The project name {candidate!r} does not produce a valid Python identifier.",
            hint="Choose a name whose lower-case form with '-' replaced by '_' is a valid identifier.",
        )

    return ProjectName(slug=slug, title=derive_title(slug), python_module=module, raw=candidate)


def validate_python_version(value: str) -> str:
    """Validate the requested Python version for the generated project."""
    candidate = (value or "").strip()
    if candidate not in SUPPORTED_PYTHON_VERSIONS:
        supported = ", ".join(SUPPORTED_PYTHON_VERSIONS)
        raise UsageError(
            f"Unsupported Python version: {value!r}. Supported versions: {supported}.",
            hint=f"Pass --python-version with one of: {supported}.",
        )
    return candidate


def validate_database(value: str) -> str:
    """Validate the database option (SQLite only in this release)."""
    candidate = (value or "").strip().lower()
    if candidate not in SUPPORTED_DATABASES:
        supported = ", ".join(SUPPORTED_DATABASES)
        raise UsageError(
            f"Unsupported database: {value!r}. Supported databases in v{GENERATOR_VERSION}: {supported}.",
            hint=f"SQLite is the only supported database in v{GENERATOR_VERSION}; omit --database or pass sqlite.",
        )
    return candidate


def python_requires_spec(python_version: str) -> str:
    """Return the ``requires-python`` specifier for a validated version."""
    return f">={python_version}"


def python_tag(python_version: str) -> str:
    """Return ``py312``-style tag used by Ruff's target-version."""
    major, minor = python_version.split(".")[:2]
    return f"py{major}{minor}"


def python_short(python_version: str) -> str:
    """Return ``312``-style short version used in uv docs and classifiers."""
    return python_version.replace(".", "")
