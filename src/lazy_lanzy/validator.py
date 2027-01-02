"""Read-only validation of a generated project.

The validator never imports or executes project code. It parses Python and
configuration files, measures assets, checks documentation markers and links,
and returns structured diagnostics that the CLI renders.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import yaml

from lazy_lanzy import config
from lazy_lanzy.crud import REGISTRY, read_registry
from lazy_lanzy.docs_generator import (
    DOC_SPECS_BY_PATH,
    MarkerIssue,
    documentation_files_for,
    locate_markers,
    render_managed_block,
)
from lazy_lanzy.errors import GenerationError, LazyLanzyError
from lazy_lanzy.inspection import (
    EXPECTED_STARTER_APPS,
    Manifest,
    ProjectFacts,
    inspect_project,
)
from lazy_lanzy.registry import registry

STATUS_OK = "ok"
STATUS_WARNING = "warning"
STATUS_ERROR = "error"

REQUIRED_APPS = (
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_cotton",
    "labb",
    "apps.core",
    "apps.accounts",
    "apps.common",
)

REQUIRED_MIDDLEWARE = (
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "labb.middleware.ReactivityMiddleware",
)

REQUIRED_RUNTIME_DEPENDENCIES = ("django", "labbui", "django-cotton", "django-shortcuts")
REQUIRED_DEV_DEPENDENCIES = ("pytest", "pytest-django", "ruff")
REQUIRED_NODE_DEPENDENCIES = ("tailwindcss", "@tailwindcss/cli", "daisyui")

PRODUCTION_FLAGS: tuple[tuple[str, object], ...] = (
    ("DEBUG", False),
    ("SECURE_SSL_REDIRECT", True),
    ("SESSION_COOKIE_SECURE", True),
    ("CSRF_COOKIE_SECURE", True),
    ("SECURE_HSTS_INCLUDE_SUBDOMAINS", True),
    ("SECURE_HSTS_PRELOAD", True),
    ("SECURE_CONTENT_TYPE_NOSNIFF", True),
    ("X_FRAME_OPTIONS", "DENY"),
)

_ENV_EXAMPLE_KEYS = (
    "DJANGO_SECRET_KEY",
    "DJANGO_ALLOWED_HOSTS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_TIME_ZONE",
    "DJANGO_BEHIND_TLS_PROXY",
)
_ENV_PLACEHOLDER_SECRET = "replace-with-a-long-random-secret"

_CODE_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*(<[^>\n]+>|[^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\s*\)")
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass(frozen=True)
class CheckItem:
    """One diagnostic produced by validation."""

    status: str
    title: str
    detail: str = ""
    hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "title": self.title,
            "detail": self.detail,
            "hint": self.hint,
        }


@dataclass
class CheckReport:
    """Structured result of a validation run."""

    root: Path
    manifest: Manifest
    items: list[CheckItem] = field(default_factory=list)
    strict: bool = False

    def add(self, status: str, title: str, detail: str = "", hint: str | None = None) -> None:
        self.items.append(CheckItem(status=status, title=title, detail=detail, hint=hint))

    @property
    def errors(self) -> list[CheckItem]:
        return [item for item in self.items if item.status == STATUS_ERROR]

    @property
    def warnings(self) -> list[CheckItem]:
        return [item for item in self.items if item.status == STATUS_WARNING]

    @property
    def passed_items(self) -> list[CheckItem]:
        return [item for item in self.items if item.status == STATUS_OK]

    @property
    def ok(self) -> bool:
        return not self.errors and not (self.strict and self.warnings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "strict": self.strict,
            "passed": self.ok,
            "project": self.manifest.project_name,
            "template": self.manifest.template_id,
            "summary": {
                "ok": len(self.passed_items),
                "warnings": len(self.warnings),
                "errors": len(self.errors),
            },
            "items": [item.to_dict() for item in self.items],
        }


class _Unknown:
    """Placeholder for a non-literal expression in statically parsed settings."""

    __slots__ = ("text",)

    def __init__(self, text: str) -> None:
        self.text = text

    def __repr__(self) -> str:
        return self.text


_UNKNOWN = object()


def _eval_node(node: ast.AST) -> Any:
    """Evaluate literal values while preserving non-literal expressions as text."""
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        pass
    if isinstance(node, ast.Name):
        return _Unknown(node.id)
    if isinstance(node, ast.List):
        return [_eval_node(item) for item in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(item) for item in node.elts)
    if isinstance(node, ast.Set):
        return {_eval_node(item) for item in node.elts}
    if isinstance(node, ast.Dict):
        result: dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values, strict=False):
            if key_node is None:
                continue
            result[_eval_node(key_node)] = _eval_node(value_node)
        return result
    return _Unknown(ast.unparse(node))


def _module_assignments(tree: ast.Module) -> dict[str, ast.expr]:
    """Collect top-level ``NAME = value`` assignments from a module."""
    result: dict[str, ast.expr] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    result[target.id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.value is not None:
                result[node.target.id] = node.value
    return result


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _parse_python(report: CheckReport, path: Path, title: str) -> ast.Module | None:
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        report.add(
            STATUS_ERROR,
            title,
            f"Could not read {path.name}: {exc}",
            hint="Check file permissions and encoding (UTF-8), then run check again.",
        )
        return None
    try:
        return ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        report.add(
            STATUS_ERROR,
            title,
            f"Syntax error in {path.name} at line {exc.lineno}: {exc.msg}",
            hint="Fix the Python syntax error, then run check again.",
        )
        return None


def _missing_files(root: Path, relatives: list[str] | tuple[str, ...]) -> list[str]:
    return [rel for rel in relatives if not (root / rel).is_file()]


def _add_result(
    report: CheckReport,
    title: str,
    problems: list[str],
    success_detail: str,
    hint: str | None = None,
) -> None:
    if problems:
        report.add(STATUS_ERROR, title, "; ".join(problems), hint=hint)
    else:
        report.add(STATUS_OK, title, success_detail)


def _format_size(size: int) -> str:
    if size < 1024:
        return f"{size} bytes"
    return f"{size / 1024:.1f} KB"


def _normalize_package_name(spec: str) -> str:
    match = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)", spec)
    if not match:
        return ""
    return re.sub(r"[-_.]+", "-", match.group(1)).lower()


def _list_names(entries: Any) -> set[str]:
    if not isinstance(entries, list):
        return set()
    return {
        _normalize_package_name(item) for item in entries if isinstance(item, str) and item.strip()
    }


def _extract_strings(tree: ast.AST) -> set[str]:
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


# ---------------------------------------------------------------------------
# Manifest and structure
# ---------------------------------------------------------------------------


def _check_manifest(report: CheckReport) -> None:
    manifest = report.manifest
    available_ids = {s.id for s in registry.available()}
    spec = registry.get(manifest.template_id) if manifest.template_id in available_ids else None
    if spec is None:
        report.add(
            STATUS_ERROR,
            "Template",
            f"Manifest references unsupported template {manifest.template_id!r}.",
            hint=f"Supported templates: {', '.join(sorted(available_ids))}.",
        )
    else:
        detail = f"{spec.title} (template v{manifest.template_version})."
        if (
            manifest.template_version != spec.version
            and manifest.template_version not in config.COMPATIBLE_TEMPLATE_VERSIONS
        ):
            report.add(
                STATUS_WARNING,
                "Template version",
                f"Project was generated from template version {manifest.template_version}; "
                f"this Lazy-Lanzy release ships version {spec.version}.",
                hint="Review changes and regenerate with the current release when convenient.",
            )
        else:
            report.add(STATUS_OK, "Template", detail)

    if (
        manifest.generator_version != config.GENERATOR_VERSION
        and manifest.generator_version not in config.COMPATIBLE_TEMPLATE_VERSIONS
    ):
        report.add(
            STATUS_WARNING,
            "Generator version",
            f"Project was generated by Lazy-Lanzy {manifest.generator_version}; "
            f"you are running {config.GENERATOR_VERSION}.",
            hint="Run `lazy-lanzy docs` to refresh managed documentation if the templates changed.",
        )

    expected_module = config.derive_python_module(manifest.project_name)
    problems: list[str] = []
    if manifest.python_module != expected_module:
        problems.append(
            f"manifest python_module is {manifest.python_module!r}, expected {expected_module!r}"
        )
    if manifest.template_id not in available_ids:
        problems.append(
            f"template id is {manifest.template_id!r}, expected one of {sorted(available_ids)}"
        )
    if problems:
        report.add(
            STATUS_ERROR,
            "Manifest consistency",
            "; ".join(problems),
            hint="Restore `.lazy-lanzy.json` from version control or regenerate the project.",
        )
    else:
        report.add(
            STATUS_OK,
            "Manifest consistency",
            f"schema v{manifest.schema_version}, project '{manifest.project_name}' "
            f"({manifest.python_module}), Python {manifest.python_version}, "
            f"database {manifest.database}, ai_docs={manifest.ai_docs}, "
            f"tests={manifest.tests_enabled}, dashboard={manifest.dashboard}, style={manifest.dashboard_theme}.",
        )


def _check_crud(report: CheckReport, root: Path) -> None:
    if not report.manifest.dashboard or not (root / REGISTRY).is_file():
        return
    try:
        modules = read_registry(root)
    except GenerationError as exc:
        report.add(STATUS_ERROR, "CRUD registry", exc.message)
        return
    problems = []
    for rel in ("config/settings/base.py", "config/urls.py", "apps/core/navigation.py"):
        if "CRUD_MODULES" not in (_read_text(root / rel) or ""):
            problems.append(f"Missing CRUD registration in {rel}")
    for key, model in modules.items():
        path = root / "apps" / key / "views.py"
        tree = _parse_python(report, path, f"{key} views")
        if tree is None:
            continue
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        expected = {
            "index": "view",
            "detail": "view",
            "create": "add",
            "edit": "change",
            "delete": "delete",
        }
        for name, action in expected.items():
            view = functions.get(name)
            if view is None or not any(
                isinstance(dec, ast.Call)
                and isinstance(dec.func, ast.Name)
                and dec.func.id == "protected"
                and not dec.keywords
                and (
                    not dec.args
                    and action == "view"
                    or len(dec.args) == 1
                    and isinstance(dec.args[0], ast.Constant)
                    and dec.args[0].value == action
                )
                for dec in view.decorator_list
            ):
                problems.append(f"Missing {action} guard on {key}.{name}")
        source = ast.unparse(tree)
        if f"{key}.{{}}_{model.lower()}" not in source or "permission_required(" not in source:
            problems.append(f"Check model and permission wiring for {key}")
        if "apps/core/tables.py" in report.manifest.scaffold_files:
            model_source = _read_text(path.with_name("models.py")) or ""
            if "table.submit()" not in source or "fields=EXPORT_FIELDS" not in source:
                problems.append(f"Check table submission and export fields for {key}")
            if f"export_{model.lower()}" not in model_source:
                problems.append(f"Missing export permission on {key}.{model}")
    for rel in report.manifest.scaffold_files:
        match = re.fullmatch(r"apps/(\w+)/templates/\1/list\.html", rel)
        if match and match[1] not in modules:
            problems.append(f"Unregistered module for {rel}")
    _add_result(
        report,
        "CRUD registry",
        problems,
        f"{len(modules)} registered CRUD modules.",
        hint="Review config/crud.json and the generated module permission guards.",
    )


def _check_files(report: CheckReport, root: Path) -> None:
    manifest = report.manifest
    core = [
        "manage.py",
        "pyproject.toml",
        ".python-version",
        ".env.example",
        ".gitignore",
        config.MANIFEST_FILENAME,
        "config/__init__.py",
        "config/urls.py",
        "config/asgi.py",
        "config/wsgi.py",
        "config/settings/__init__.py",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "labb.yaml",
        "package.json",
    ]
    if not manifest.dashboard and "templates/registration/login.html" in manifest.scaffold_files:
        core.append("templates/registration/login.html")
    group = "Core project files"
    missing = _missing_files(root, core)
    _add_result(
        report,
        group,
        [f"missing: {', '.join(missing)}"] if missing else [],
        f"all {len(core)} core configuration files are present.",
        hint="Restore the missing files or regenerate the project with `lazy-lanzy init`.",
    )

    app_files = [
        "apps/__init__.py",
        "apps/core/__init__.py",
        "apps/core/apps.py",
        "apps/core/urls.py",
        "apps/core/views.py",
        "apps/core/migrations/__init__.py",
        "apps/accounts/__init__.py",
        "apps/accounts/apps.py",
        "apps/accounts/migrations/__init__.py",
        "apps/common/__init__.py",
        "apps/common/apps.py",
        "apps/common/models.py",
        "apps/common/storage.py",
        "apps/common/migrations/__init__.py",
    ]
    missing = _missing_files(root, app_files)
    _add_result(
        report,
        "Project apps (core, accounts, common)",
        [f"missing: {', '.join(missing)}"] if missing else [],
        "core, accounts, and common app modules, configs, and migrations packages are present.",
        hint="Restore the missing app files or regenerate the project with `lazy-lanzy init`.",
    )

    template_assets = [
        "templates/base.html",
        "templates/core/home.html",
        "templates/cotton/components/site_header.html",
        "templates/cotton/components/site_footer.html",
        "static_src/input.css",
        "static/css/output.css",
        "static/js/.gitkeep",
        "static/images/.gitkeep",
    ]
    if manifest.dashboard:
        template_assets.extend(sorted(config.DASHBOARD_FILES))
        if manifest.template_version == config.SCAFFOLD_VERSION:
            template_assets.extend(sorted(config.WORKSPACE_FILES))
        if manifest.template_version in {"0.7.13", config.SCAFFOLD_VERSION}:
            template_assets.extend(sorted(config.METRIC_FILES))
        if manifest.template_version in {"0.7.7", "0.7.9", "0.7.13", config.SCAFFOLD_VERSION}:
            template_assets.append("apps/core/access.py")
        if manifest.template_version in {
            "0.7.6",
            "0.7.7",
            "0.7.9",
            "0.7.13",
            config.SCAFFOLD_VERSION,
        }:
            template_assets.extend(sorted(config.CATALOG_FILES))
        if manifest.template_version in {
            "0.7.5",
            "0.7.6",
            "0.7.7",
            "0.7.9",
            "0.7.13",
            config.SCAFFOLD_VERSION,
        }:
            template_assets.extend(sorted(config.UI_FILES))
        if manifest.template_version in {
            "0.7.4",
            "0.7.5",
            "0.7.6",
            "0.7.7",
            "0.7.9",
            "0.7.13",
            config.SCAFFOLD_VERSION,
        }:
            template_assets.extend(sorted(config.DESIGN_FILES))
        if manifest.template_version in {"0.2.0", "0.2.1", "0.3.0", "0.4.0"}:
            template_assets.remove("config/crud.json")
        if manifest.template_version in {"0.2.0", "0.2.1", "0.3.0", "0.4.0", "0.5.0"}:
            for item in (
                "apps/core/reports.py",
                "apps/core/tables.py",
                "templates/core/table.html",
                "templates/core/confirm.html",
                "templates/core/report.html",
                "static/js/tables.js",
            ):
                template_assets.remove(item)
            if "apps/core/sample_sales.py" in manifest.scaffold_files:
                template_assets.append("apps/core/sample_sales.py")
        if manifest.template_version not in {"0.2.0", "0.2.1"}:
            template_assets.extend(sorted(config.AUTH_FILES))
            if manifest.tests_enabled:
                template_assets.append("tests/test_accounts.py")
        if manifest.template_version not in {"0.2.0", "0.2.1", "0.3.0"}:
            template_assets.extend(sorted(config.ROLE_FILES))
            if manifest.tests_enabled:
                template_assets.append("tests/test_roles.py")
        if manifest.template_version == "0.2.0":
            template_assets.remove("templates/core/components.html")
    missing = _missing_files(root, template_assets)
    _add_result(
        report,
        "Templates and static assets",
        [f"missing: {', '.join(missing)}"] if missing else [],
        "base template, components, home page, CSS source, compiled CSS, and asset folders are present.",
        hint="Restore the missing files or regenerate the project with `lazy-lanzy init`.",
    )

    if manifest.tests_enabled:
        test_files = [
            "tests/__init__.py",
            "tests/conftest.py",
            "tests/test_home.py",
            "tests/test_health.py",
            "tests/test_settings.py",
        ]
        missing = _missing_files(root, test_files)
        if missing:
            report.add(
                STATUS_ERROR,
                "Test suite files",
                f"missing: {', '.join(missing)}",
                hint="Restore the test files, or regenerate with tests enabled.",
            )
        else:
            report.add(STATUS_OK, "Test suite files", "all 5 expected test files are present.")
    else:
        report.add(
            STATUS_OK,
            "Test suite files",
            "tests were disabled for this project in the manifest; no test files are required.",
        )

    recorded = list(manifest.scaffold_files) + (
        list(manifest.documentation_files) if manifest.ai_docs else []
    )
    missing_recorded = sorted({rel for rel in recorded if rel and not (root / rel).is_file()})
    if missing_recorded:
        report.add(
            STATUS_ERROR,
            "Files recorded in manifest",
            f"missing: {', '.join(missing_recorded[:15])}"
            + (" ..." if len(missing_recorded) > 15 else ""),
            hint="Restore these files from version control or regenerate the project.",
        )
    else:
        report.add(
            STATUS_OK,
            "Files recorded in manifest",
            f"all {len(recorded)} scaffold and documentation paths listed in "
            f"{config.MANIFEST_FILENAME} exist.",
        )


# ---------------------------------------------------------------------------
# Python project configuration
# ---------------------------------------------------------------------------


def _check_pyproject(report: CheckReport, root: Path) -> None:
    path = root / "pyproject.toml"
    if not path.is_file():
        return
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        report.add(
            STATUS_ERROR,
            "pyproject.toml",
            f"Could not parse pyproject.toml: {exc}",
            hint="Fix the TOML syntax, then run check again.",
        )
        return

    manifest = report.manifest
    project = data.get("project")
    if not isinstance(project, dict):
        report.add(
            STATUS_ERROR,
            "pyproject.toml [project]",
            "The [project] table is missing or invalid.",
            hint="Restore [project] metadata and dependencies.",
        )
    else:
        dependencies = project.get("dependencies", [])
        problems: list[str] = []
        if not isinstance(dependencies, list):
            problems.append("project.dependencies is not a list")
        else:
            names = _list_names(dependencies)
            for dep in REQUIRED_RUNTIME_DEPENDENCIES:
                if dep not in names:
                    problems.append(f"missing runtime dependency '{dep}'")
        _add_result(
            report,
            "Python runtime dependencies (pyproject.toml)",
            problems,
            "Django, labbui, django-cotton, and django-shortcuts are declared in [project].dependencies.",
            hint="Restore the dependencies in pyproject.toml, then run `uv sync`.",
        )

        name = project.get("name")
        if name != manifest.project_name:
            report.add(
                STATUS_WARNING,
                "Project name in pyproject.toml",
                f"pyproject name is {name!r} but the manifest records {manifest.project_name!r}.",
                hint="Keep them aligned or update the manifest by regenerating the project.",
            )
        requires_python = project.get("requires-python")
        expected_requires = config.python_requires_spec(manifest.python_version)
        if requires_python != expected_requires:
            report.add(
                STATUS_WARNING,
                "Python requirement in pyproject.toml",
                f"requires-python is {requires_python!r} but the manifest Python is "
                f"{manifest.python_version!r} (expected {expected_requires!r}).",
                hint="Align requires-python and the manifest Python option, or regenerate.",
            )

    tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}

    if not manifest.tests_enabled:
        report.add(
            STATUS_OK,
            "Test and lint tooling configuration",
            "Tests and lint tooling are disabled in the manifest; no pytest/Ruff configuration is required.",
        )
        return

    groups = data.get("dependency-groups")
    dev_entries = groups.get("dev") if isinstance(groups, dict) else None
    problems = []
    if not isinstance(dev_entries, list):
        problems.append("missing [dependency-groups] dev list")
    else:
        names = _list_names(dev_entries)
        for dep in REQUIRED_DEV_DEPENDENCIES:
            if dep not in names:
                problems.append(f"missing dev dependency '{dep}'")
    _add_result(
        report,
        "Development dependencies (pyproject.toml)",
        problems,
        "pytest, pytest-django, and ruff are declared in [dependency-groups].dev.",
        hint="Restore the dev dependency group and run `uv sync`.",
    )

    pytest_options = (
        tool.get("pytest", {}).get("ini_options", {})
        if isinstance(tool.get("pytest"), dict)
        else {}
    )
    problems = []
    if not isinstance(pytest_options, dict) or not pytest_options:
        problems.append("[tool.pytest.ini_options] is missing")
    else:
        if pytest_options.get("DJANGO_SETTINGS_MODULE") != "config.settings.development":
            problems.append("DJANGO_SETTINGS_MODULE must be 'config.settings.development'")
        testpaths = pytest_options.get("testpaths")
        if not isinstance(testpaths, list) or "tests" not in testpaths:
            problems.append("testpaths must include 'tests'")
        pythonpath = pytest_options.get("pythonpath")
        if not isinstance(pythonpath, list) or "." not in pythonpath:
            problems.append("pythonpath must include '.'")
    _add_result(
        report,
        "pytest configuration (pyproject.toml)",
        problems,
        "pytest uses the development settings, tests/ directory, and project root on pythonpath.",
        hint="Restore [tool.pytest.ini_options] from the template configuration.",
    )

    ruff_config = tool.get("ruff")
    problems = []
    if not isinstance(ruff_config, dict):
        problems.append("[tool.ruff] is missing")
    else:
        target = ruff_config.get("target-version")
        if target != config.python_tag(manifest.python_version):
            problems.append(
                f"target-version is {target!r}, expected {config.python_tag(manifest.python_version)!r}"
            )
    _add_result(
        report,
        "Ruff configuration (pyproject.toml)",
        problems,
        f"Ruff targets {config.python_tag(manifest.python_version)} with line length 100.",
        hint="Restore [tool.ruff] settings or update target-version to match the project Python.",
    )


def _check_node_packages(report: CheckReport, root: Path) -> None:
    path = root / "package.json"
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        report.add(
            STATUS_ERROR,
            "package.json",
            f"Could not parse package.json: {exc}",
            hint="Fix the JSON syntax, then run check again.",
        )
        return
    if not isinstance(data, dict):
        report.add(
            STATUS_ERROR,
            "package.json",
            "package.json must contain a JSON object.",
            hint="Restore package.json from the generated scaffold.",
        )
        return

    dev_deps = data.get("devDependencies")
    problems: list[str] = []
    if not isinstance(dev_deps, dict):
        problems.append("devDependencies is missing")
    else:
        for dep in REQUIRED_NODE_DEPENDENCIES:
            if dep not in dev_deps:
                problems.append(f"missing devDependency '{dep}'")
    _add_result(
        report,
        "Node build dependencies (package.json)",
        problems,
        "tailwindcss, @tailwindcss/cli, and daisyui are declared as devDependencies.",
        hint="Restore package.json and run `npm install` before the next CSS build.",
    )

    engines = data.get("engines")
    node_engine = engines.get("node") if isinstance(engines, dict) else None
    if not isinstance(node_engine, str) or "20" not in node_engine:
        report.add(
            STATUS_WARNING,
            "Node engine declaration",
            f"package.json engines.node is {node_engine!r}; the scaffold targets Node.js 20+.",
            hint='Add "engines": {"node": ">=20"} to package.json or align with your runtime.',
        )


def _check_python_version_file(report: CheckReport, root: Path) -> None:
    path = root / ".python-version"
    if not path.is_file():
        return
    text = _read_text(path)
    if text is None:
        report.add(
            STATUS_ERROR,
            ".python-version",
            "Could not read .python-version as UTF-8 text.",
            hint="Write the Python version on a single line (for example 3.12).",
        )
        return
    pinned = text.strip()
    manifest = report.manifest
    if pinned != manifest.python_version:
        report.add(
            STATUS_WARNING,
            ".python-version",
            f".python-version pins {pinned!r} but the manifest Python is "
            f"{manifest.python_version!r}.",
            hint="Align the version pin with the manifest Python option, or regenerate.",
        )
    else:
        report.add(STATUS_OK, ".python-version", f"Python {pinned} is pinned for uv.")


# ---------------------------------------------------------------------------
# Settings and app configuration
# ---------------------------------------------------------------------------


def _string_list_problems(
    assigns: dict[str, ast.expr], name: str, required: tuple[str, ...], source: str
) -> list[str]:
    node = assigns.get(name)
    if node is None:
        return [f"{name} is not defined in config/settings/base.py"]
    value = _eval_node(node)
    if isinstance(value, (list, tuple)):
        present = {item for item in value if isinstance(item, str)}
        missing = [item for item in required if item not in present]
        if missing:
            return [f"{name} is missing: {', '.join(missing)}"]
        return []
    missing = [item for item in required if f'"{item}"' not in source and f"'{item}'" not in source]
    if missing:
        return [f"{name} could not be verified statically; expected: {', '.join(missing)}"]
    return []


def _check_base_settings(report: CheckReport, tree: ast.Module, source: str) -> None:
    assigns = _module_assignments(tree)

    problems = _string_list_problems(assigns, "INSTALLED_APPS", REQUIRED_APPS, source)
    _add_result(
        report,
        "INSTALLED_APPS",
        problems,
        "Django contrib apps, django_cotton, labb, and apps.core/accounts/common are installed.",
        hint="Restore the missing entries in config/settings/base.py.",
    )

    problems = _string_list_problems(assigns, "MIDDLEWARE", REQUIRED_MIDDLEWARE, source)
    _add_result(
        report,
        "MIDDLEWARE",
        problems,
        "Security, session, CSRF, auth, messages, clickjacking, and labb ReactivityMiddleware are enabled.",
        hint="Restore the missing middleware entries in config/settings/base.py.",
    )

    problems = []
    templates_node = assigns.get("TEMPLATES")
    if templates_node is None:
        templates_value: Any = _UNKNOWN
    else:
        templates_value = _eval_node(templates_node)
    if isinstance(templates_value, list):
        backend = next(
            (
                item
                for item in templates_value
                if isinstance(item, dict)
                and isinstance(item.get("BACKEND"), str)
                and item["BACKEND"].endswith("DjangoTemplates")
            ),
            None,
        )
        if backend is None:
            problems.append("no DjangoTemplates backend is configured")
        else:
            if backend.get("APP_DIRS") is not False:
                problems.append("APP_DIRS must be False with the explicit loader chain")
            options = backend.get("OPTIONS") if isinstance(backend.get("OPTIONS"), dict) else {}
            loaders = options.get("loaders") if isinstance(options, dict) else None
            cotton_first = False
            if isinstance(loaders, (list, tuple)) and loaders:
                loader_items = [
                    list(item) if isinstance(item, (list, tuple)) else None for item in loaders
                ]
                first = loader_items[0]
                if (
                    first
                    and len(first) == 2
                    and first[0] == "django.template.loaders.cached.Loader"
                    and isinstance(first[1], list)
                    and first[1]
                    and first[1][0] == "django_cotton.cotton_loader.Loader"
                ):
                    cotton_first = True
            if not cotton_first:
                problems.append(
                    "first loader must be CachedLoader wrapping django_cotton.cotton_loader.Loader"
                )
            builtins_list = options.get("builtins") if isinstance(options, dict) else None
            if (
                not isinstance(builtins_list, (list, tuple))
                or "django_cotton.templatetags.cotton" not in builtins_list
            ):
                problems.append("builtins must include django_cotton.templatetags.cotton")
            processors = options.get("context_processors") if isinstance(options, dict) else None
            if not isinstance(processors, (list, tuple)):
                processors = []
            expected_processors = (
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            )
            missing_processors = [p for p in expected_processors if p not in processors]
            if missing_processors:
                problems.append(f"missing context processors: {', '.join(missing_processors)}")
    else:
        tokens = (
            "django_cotton.cotton_loader.Loader",
            "django_cotton.templatetags.cotton",
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        )
        tokens_present = all(token in source for token in tokens)
        if not tokens_present:
            problems.append(
                "TEMPLATES is not a literal list and required Cotton wiring tokens are missing"
            )
    _add_result(
        report,
        "TEMPLATES",
        problems,
        "APP_DIRS=False, CachedLoader wrapping the Cotton loader first, cotton builtin, and request/auth/messages context processors.",
        hint="Restore the explicit TEMPLATES configuration in config/settings/base.py.",
    )

    problems = []
    expected_constants = {
        "ROOT_URLCONF": "config.urls",
        "WSGI_APPLICATION": "config.wsgi.application",
        "ASGI_APPLICATION": "config.asgi.application",
    }
    for name, expected in expected_constants.items():
        node = assigns.get(name)
        value = _eval_node(node) if node is not None else None
        if value != expected:
            problems.append(f"{name} must be {expected!r}")
    _add_result(
        report,
        "Entry points and URL configuration",
        problems,
        "ROOT_URLCONF, WSGI_APPLICATION, and ASGI_APPLICATION point at config.urls, config.wsgi, and config.asgi.",
        hint="Restore the missing constants in config/settings/base.py.",
    )

    problems = []
    db_node = assigns.get("DATABASES")
    if db_node is None:
        problems.append("DATABASES is not defined")
    else:
        db_value = _eval_node(db_node)
        if isinstance(db_value, dict):
            default = db_value.get("default")
            if not isinstance(default, dict):
                problems.append("DATABASES['default'] is missing")
            else:
                engine = default.get("ENGINE")
                if engine != "django.db.backends.sqlite3":
                    problems.append(
                        f"DATABASES['default']['ENGINE'] is {engine!r}; SQLite is the only supported database"
                    )
                name_value = default.get("NAME")
                name_text = name_value if isinstance(name_value, str) else repr(name_value)
                if "db.sqlite3" not in name_text:
                    problems.append("DATABASES['default']['NAME'] must point at db.sqlite3")
        else:
            db_source = ast.unparse(db_node)
            if "django.db.backends.sqlite3" not in db_source or "db.sqlite3" not in db_source:
                problems.append("DATABASES must configure the SQLite backend with db.sqlite3")
    _add_result(
        report,
        "Database configuration",
        problems,
        "SQLite is configured at BASE_DIR / 'db.sqlite3'.",
        hint="Restore the SQLite DATABASES configuration in config/settings/base.py.",
    )

    problems = []
    labb_node = assigns.get("LABB_SETTINGS")
    if labb_node is None:
        problems.append("LABB_SETTINGS is not defined")
    else:
        labb_value = _eval_node(labb_node)
        if isinstance(labb_value, dict):
            if "DEFAULT_THEME" not in labb_value:
                problems.append("LABB_SETTINGS must define DEFAULT_THEME")
        elif "DEFAULT_THEME" not in source:
            problems.append("LABB_SETTINGS must define DEFAULT_THEME")
    _add_result(
        report,
        "labb settings",
        problems,
        "LABB_SETTINGS configures DEFAULT_THEME and reactivity defaults.",
        hint="Restore LABB_SETTINGS in config/settings/base.py.",
    )

    problems = []
    static_url_node = assigns.get("STATIC_URL")
    if static_url_node is None or _eval_node(static_url_node) != "static/":
        problems.append("STATIC_URL must be 'static/'")
    dirs_node = assigns.get("STATICFILES_DIRS")
    if dirs_node is None or "static" not in ast.unparse(dirs_node):
        problems.append("STATICFILES_DIRS must include BASE_DIR / 'static'")
    root_node = assigns.get("STATIC_ROOT")
    if root_node is None or "staticfiles" not in ast.unparse(root_node):
        problems.append("STATIC_ROOT must point at BASE_DIR / 'staticfiles'")
    _add_result(
        report,
        "Static files settings",
        problems,
        "STATIC_URL='static/', STATICFILES_DIRS includes static/, and STATIC_ROOT is staticfiles/.",
        hint="Restore the static file settings in config/settings/base.py.",
    )


def _check_development_settings(report: CheckReport, tree: ast.Module, source: str) -> None:
    assigns = _module_assignments(tree)
    problems: list[str] = []
    debug = _eval_node(assigns["DEBUG"]) if "DEBUG" in assigns else _UNKNOWN
    if debug is not True:
        problems.append("DEBUG must be True in development")
    if "SECRET_KEY" not in assigns or "DJANGO_SECRET_KEY" not in source:
        problems.append("SECRET_KEY must read DJANGO_SECRET_KEY with a development fallback")
    if "ALLOWED_HOSTS" not in assigns or "DJANGO_ALLOWED_HOSTS" not in source:
        problems.append("ALLOWED_HOSTS must read DJANGO_ALLOWED_HOSTS with localhost fallback")
    _add_result(
        report,
        "Development settings",
        problems,
        "DEBUG=True with environment-driven SECRET_KEY and localhost ALLOWED_HOSTS defaults.",
        hint="Restore config/settings/development.py; never copy these defaults into production.",
    )


def _check_production_settings(report: CheckReport, tree: ast.Module, source: str) -> None:
    assigns = _module_assignments(tree)
    problems: list[str] = []
    for flag, expected in PRODUCTION_FLAGS:
        node = assigns.get(flag)
        value = _eval_node(node) if node is not None else _UNKNOWN
        if isinstance(expected, bool):
            matches = isinstance(value, bool) and value is expected
        else:
            matches = isinstance(value, str) and value == expected
        if not matches:
            problems.append(f"{flag} must be {expected!r}")
    hsts_node = assigns.get("SECURE_HSTS_SECONDS")
    hsts = _eval_node(hsts_node) if hsts_node is not None else _UNKNOWN
    if not isinstance(hsts, int) or isinstance(hsts, bool) or hsts <= 0:
        problems.append("SECURE_HSTS_SECONDS must be a positive number of seconds")
    for env_name in ("DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS"):
        if env_name not in source:
            problems.append(f"{env_name} is not read by production settings")
    _add_result(
        report,
        "Production settings hardening",
        problems,
        "DEBUG=False, HTTPS/cookie hardening, HSTS, secure headers, and required environment variables are enabled.",
        hint="Restore the hardening in config/settings/production.py; do not weaken production settings silently.",
    )


def _check_urls(report: CheckReport, root: Path) -> None:
    path = root / "config/urls.py"
    if not path.is_file():
        return
    tree = _parse_python(report, path, "Root URL configuration")
    if tree is None:
        return
    strings = _extract_strings(tree)
    problems: list[str] = []
    if "templates/registration/login.html" in report.manifest.scaffold_files:
        for route in ("login/", "logout/"):
            if route not in strings:
                problems.append(f"Missing sign-in flow route {route}")
    if "admin/" not in strings:
        problems.append("admin/ is not routed")
    if "apps.core.urls" not in strings:
        problems.append("apps.core.urls is not included at the root")
    _add_result(
        report,
        "Root URL configuration",
        problems,
        "admin/ and apps.core.urls are registered in config/urls.py.",
        hint="Restore the admin and core includes in config/urls.py.",
    )


def _check_app_configs(report: CheckReport, root: Path) -> None:
    problems: list[str] = []
    for directory in EXPECTED_STARTER_APPS:
        path = root / "apps" / directory / "apps.py"
        if not path.is_file():
            continue
        tree = _parse_python(report, path, f"App config for apps.{directory}")
        if tree is None:
            continue
        assigns = _module_assignments(tree)
        expected = f"apps.{directory}"
        name_node = assigns.get("name")
        name_value = _eval_node(name_node) if name_node is not None else None
        module_name = None
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Name) and target.id == "name":
                                module_name = _eval_node(stmt.value)
        # Class-level assignments are not module-level; prefer the class value.
        if module_name is not None:
            name_value = module_name
        if name_value != expected:
            problems.append(f"apps/{directory}/apps.py must set name = {expected!r}")
    _add_result(
        report,
        "AppConfig module names",
        problems,
        "core, accounts, and common AppConfig classes use apps.<name> module paths.",
        hint="Set AppConfig.name to 'apps.<directory>' in each app config.",
    )


# ---------------------------------------------------------------------------
# Build configuration and assets
# ---------------------------------------------------------------------------


def _check_labb_yaml(report: CheckReport, root: Path) -> None:
    path = root / "labb.yaml"
    if not path.is_file():
        return
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        report.add(
            STATUS_ERROR,
            "labb configuration (labb.yaml)",
            f"Could not parse labb.yaml: {exc}",
            hint="Fix the YAML syntax or restore the generated labb.yaml.",
        )
        return
    if not isinstance(data, dict):
        report.add(
            STATUS_ERROR,
            "labb configuration (labb.yaml)",
            "labb.yaml must contain a YAML mapping.",
            hint="Restore the generated labb.yaml.",
        )
        return

    problems: list[str] = []
    css = data.get("css")
    build = css.get("build") if isinstance(css, dict) else None
    if not isinstance(build, dict):
        problems.append("css.build is missing")
        build = {}
    if build.get("input") != "static_src/input.css":
        problems.append("css.build.input must be 'static_src/input.css'")
    if build.get("output") != "static/css/output.css":
        problems.append("css.build.output must be 'static/css/output.css'")

    packages = css.get("packages") if isinstance(css, dict) else None
    labb_packages: list[str] = []
    if isinstance(packages, dict) and isinstance(packages.get("labb"), list):
        labb_packages = [item for item in packages["labb"] if isinstance(item, str)]
    for required in ("themes", "components"):
        if required not in labb_packages:
            problems.append(f"css.packages.labb must include '{required}'")

    _add_result(
        report,
        "labb configuration (labb.yaml)",
        problems,
        f"CSS input/output paths and required labb packages are configured ({', '.join(labb_packages) or 'none'}).",
        hint="Restore css.build and css.packages.labb in labb.yaml, then rebuild CSS.",
    )
    if "reactivity" not in labb_packages:
        report.add(
            STATUS_WARNING,
            "labb reactivity package",
            "css.packages.labb does not list 'reactivity' although ReactivityMiddleware is installed.",
            hint="Add 'reactivity' to css.packages.labb if reactive labb components will be used.",
        )

    scan = css.get("scan") if isinstance(css, dict) else None
    templates = scan.get("templates") if isinstance(scan, dict) else None
    scan_ok = isinstance(templates, list) and any(
        isinstance(item, str) and "templates" in item for item in templates
    )
    if not scan_ok:
        report.add(
            STATUS_WARNING,
            "labb template scanning",
            "css.scan.templates does not list the templates directory.",
            hint="Add 'templates/**/*.html' under css.scan.templates so Tailwind detects utility classes.",
        )
    else:
        report.add(
            STATUS_OK, "labb template scanning", "css.scan.templates covers templates/**/*.html."
        )


def _check_input_css(report: CheckReport, root: Path) -> None:
    path = root / "static_src/input.css"
    if not path.is_file():
        return
    text = _read_text(path)
    if text is None:
        report.add(
            STATUS_ERROR,
            "Tailwind source (static_src/input.css)",
            "Could not read static_src/input.css as UTF-8 text.",
            hint="Restore the CSS source file and rebuild CSS.",
        )
        return
    problems: list[str] = []
    if not re.search(r'@import\s+["\']tailwindcss["\']\s*;', text):
        problems.append('missing @import "tailwindcss";')
    if not re.search(r'@plugin\s+["\']daisyui["\']', text):
        problems.append('missing @plugin "daisyui" block')
    if not re.search(r'@import\s+["\']\.\./\.labb/labb\.css["\']\s*;', text):
        problems.append('missing @import "../.labb/labb.css";')
    _add_result(
        report,
        "Tailwind source (static_src/input.css)",
        problems,
        "Tailwind CSS, daisyUI, and the generated labb CSS import are present.",
        hint="Restore the imports in static_src/input.css, then run `npm install` and `uv run labb build`.",
    )
    if "@property --tw-shadow-color" not in text:
        report.add(
            STATUS_WARNING,
            "Shadow-color @property rule",
            "static_src/input.css does not declare @property --tw-shadow-color.",
            hint="Restore labb's official @property --tw-shadow-color block unless you have a verified reason.",
        )


def _check_output_css(report: CheckReport, root: Path) -> None:
    path = root / "static/css/output.css"
    if not path.is_file():
        return
    try:
        raw = path.read_bytes()
    except OSError as exc:
        report.add(
            STATUS_ERROR,
            "Compiled stylesheet (static/css/output.css)",
            f"Could not read static/css/output.css: {exc}",
            hint="Check file permissions, or rebuild with `uv run labb build`.",
        )
        return
    prefix = raw[:600].decode("utf-8", errors="ignore").lower()
    problems: list[str] = []
    if len(raw) < 1024:
        problems.append(f"file is only {len(raw)} bytes")
    if "tailwindcss v" not in prefix:
        problems.append("file does not look like a compiled Tailwind CSS build")
    if "placeholder stylesheet" in prefix:
        problems.append("file still contains the placeholder stylesheet")
    _add_result(
        report,
        "Compiled stylesheet (static/css/output.css)",
        problems,
        f"compiled Tailwind/labb stylesheet is present ({_format_size(len(raw))}).",
        hint="Run `npm install` (first time) and then `uv run labb build`; never edit output.css by hand.",
    )


def _check_templates(report: CheckReport, root: Path) -> None:
    dashboard = report.manifest.dashboard
    if dashboard:
        wiring = {
            "templates/base.html": [
                f'data-dashboard-style="{report.manifest.dashboard_theme}"',
                "css/dashboard.css",
                "js/theme-init.js",
                "js/dashboard.js",
                "vendor/alpine.min.js",
                "vendor/unpoly.min.js",
                "vendor/unpoly.min.css",
            ],
            "templates/layouts/dashboard.html": [
                "dashboard_sidebar",
                "dashboard_topbar",
                'id="dashboard-main"',
            ],
            "templates/layouts/public.html": ["site_header", "site_footer"],
            "templates/core/analytics.html": ["layouts/dashboard.html"],
            "templates/core/settings.html": ["layouts/dashboard.html"],
        }
        if report.manifest.template_version == config.SCAFFOLD_VERSION:
            wiring["templates/base.html"].extend(["css/workspace.css", "js/workspace.js"])
            wiring["templates/layouts/dashboard.html"].extend(
                ["data-workspace-default=", "data-layouts=", "data-page-type="]
            )
        if report.manifest.template_version in {"0.7.13", config.SCAFFOLD_VERSION}:
            wiring["templates/base.html"].extend(["css/metrics.css", "js/metrics.js"])
        if report.manifest.template_version != "0.2.0":
            wiring.update(
                {
                    "templates/core/components.html": ["layouts/dashboard.html"],
                    "templates/cotton/components/theme_switcher.html": [
                        "resetAppearance",
                        "dashboardLayout",
                        "density",
                        "brand",
                        "accent",
                        "neumorphic",
                    ],
                    "apps/core/urls.py": ["DASHBOARD_SHOWCASE", "views.components"],
                    "config/settings/development.py": ["DASHBOARD_SHOWCASE"],
                }
            )
        if report.manifest.template_version not in {"0.2.0", "0.2.1"}:
            wiring.update(
                {
                    "config/urls.py": ["apps.accounts.urls"],
                    "config/settings/base.py": [
                        "LOGIN_URL",
                        "LOGIN_REDIRECT_URL",
                        "LOGOUT_REDIRECT_URL",
                        "PUBLIC_LANDING",
                    ],
                    "apps/accounts/urls.py": [
                        "LoginView",
                        "LogoutView",
                        "PasswordResetView",
                        "PasswordResetConfirmView",
                        "views.register",
                    ],
                    "templates/cotton/components/user_menu.html": ["accounts:logout", "csrf_token"],
                    "templates/accounts/form.html": ["csrf_token"],
                    "templates/cotton/components/dashboard_topbar.html": ["user_menu"],
                }
            )
            if report.manifest.template_version != "0.3.0":
                for rel, guards in (
                    ("apps/core/views.py", {"analytics": "ANALYTICS"}),
                    ("apps/accounts/members.py", {"users": "MANAGE", "update_user": "MANAGE"}),
                ):
                    module = _parse_python(report, root / rel, "Dashboard roles")
                    if module is None:
                        continue
                    guarded = {
                        func.name
                        for func in module.body
                        if isinstance(func, ast.FunctionDef)
                        and func.name in guards
                        and any(
                            isinstance(dec, ast.Call)
                            and isinstance(dec.func, ast.Name)
                            and dec.func.id == "permission_required"
                            and dec.args
                            and isinstance(dec.args[0], ast.Name)
                            and dec.args[0].id == guards[func.name]
                            for dec in func.decorator_list
                        )
                    }
                    _add_result(
                        report,
                        f"Dashboard permissions in {rel}",
                        [f"Missing permission guard on {name}" for name in guards.keys() - guarded],
                        "Dashboard permission decorators are present.",
                        hint="Restore @permission_required and test access by direct URL.",
                    )
                wiring.update(
                    {
                        "apps/core/navigation.py": ["has_perm", "is_staff", "core:users"],
                        "apps/accounts/members.py": ["@require_POST", "member_access"],
                        (
                            "templates/core/table.html"
                            if (root / "templates/core/table.html").exists()
                            else "templates/accounts/users.html"
                        ): ["csrf_token", "core:update_user"],
                        "apps/accounts/views.py": ['role_group("Viewer")'],
                    }
                )
            wiring["templates/base.html"].append("css/accounts.css")
            tree = _parse_python(report, root / "apps/core/views.py", "Dashboard views")
            if tree is not None:
                protected = {
                    view.name
                    for view in tree.body
                    if isinstance(view, ast.FunctionDef)
                    and any(
                        isinstance(dec, ast.Name) and dec.id == "login_required"
                        for dec in view.decorator_list
                    )
                }
                missing_guards = {"home", "analytics", "settings_view", "components"} - protected
                _add_result(
                    report,
                    "Dashboard authentication",
                    [f"Missing @login_required on {name}" for name in sorted(missing_guards)],
                    "The generated dashboard views declare @login_required.",
                    hint="Restore the sign-in guards in apps/core/views.py and test anonymous requests.",
                )
        missing = []
        for rel, tokens in wiring.items():
            source = _read_text(root / rel) or ""
            missing.extend(f"{rel} missing {token}" for token in tokens if token not in source)
        _add_result(
            report,
            "Dashboard wiring",
            missing,
            "Dashboard layouts and local assets are connected.",
            hint="Restore the dashboard templates and local asset references.",
        )
    base_path = root / "templates/base.html"
    if base_path.is_file():
        text = _read_text(base_path) or ""
        problems: list[str] = []
        if "{% load lb_tags %}" not in text:
            problems.append("missing {% load lb_tags %}")
        if "labb_theme" not in text:
            problems.append("missing {% labb_theme %} on <html>")
        if "<c-lb.m.dependencies" not in text:
            problems.append("missing <c-lb.m.dependencies /> in <head>")
        _add_result(
            report,
            "Base template labb wiring",
            problems,
            "base.html loads lb_tags, applies labb_theme, and renders <c-lb.m.dependencies />.",
            hint="Restore the labb wiring in templates/base.html so the compiled stylesheet is linked.",
        )

    home_path = root / "templates/core/home.html"
    if home_path.is_file():
        text = _read_text(home_path) or ""
        problems = []
        parent = "layouts/dashboard.html" if dashboard else "base.html"
        if not re.search(r"""{%\s*extends\s+["']""" + re.escape(parent) + r"""["']\s*%}""", text):
            problems.append(f"does not extend {parent}")
        if "{% block content %}" not in text:
            problems.append("missing {% block content %}")
        _add_result(
            report,
            "Home page template",
            problems,
            f"templates/core/home.html extends {parent} and fills the content block.",
            hint="Restore the template inheritance in templates/core/home.html.",
        )


def _check_env_example(report: CheckReport, root: Path) -> None:
    path = root / ".env.example"
    if not path.is_file():
        return
    text = _read_text(path)
    if text is None:
        report.add(
            STATUS_ERROR,
            ".env.example",
            "Could not read .env.example as UTF-8 text.",
            hint="Restore .env.example with placeholder values only.",
        )
        return
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw_value = stripped.split("=", 1)
        values[key.strip()] = raw_value.strip().strip('"').strip("'")

    if values.get("DJANGO_SECRET_KEY") and values["DJANGO_SECRET_KEY"] != _ENV_PLACEHOLDER_SECRET:
        report.add(
            STATUS_WARNING,
            ".env.example secret placeholder",
            "DJANGO_SECRET_KEY in .env.example is set to a non-placeholder value.",
            hint="Keep only placeholders in .env.example, rotate any exposed key, and store real secrets outside Git.",
        )

    missing = [key for key in _ENV_EXAMPLE_KEYS if key not in values]
    if missing:
        report.add(
            STATUS_WARNING,
            ".env.example coverage",
            f".env.example does not mention: {', '.join(missing)}.",
            hint="Document all supported environment variables with safe placeholders.",
        )
    else:
        report.add(
            STATUS_OK,
            ".env.example",
            "all supported environment variables are documented with placeholders.",
        )


def _check_gitignore(report: CheckReport, root: Path) -> None:
    path = root / ".gitignore"
    if not path.is_file():
        return
    text = _read_text(path)
    if text is None:
        report.add(
            STATUS_ERROR,
            ".gitignore",
            "Could not read .gitignore as UTF-8 text.",
            hint="Restore .gitignore so secrets, databases, and build artifacts stay untracked.",
        )
        return
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    normalized = {line.lstrip("/").rstrip("/") for line in lines if not line.startswith("!")}
    errors: list[str] = []
    if ".env" not in normalized and ".env*" not in normalized:
        errors.append(".env is not ignored")
    if "db.sqlite3" not in normalized:
        errors.append("db.sqlite3 is not ignored")
    _add_result(
        report,
        ".gitignore secrets and database",
        errors,
        ".env files and db.sqlite3 are ignored by Git.",
        hint="Add .env and db.sqlite3 patterns to .gitignore immediately; rotate anything already committed.",
    )

    expected = [".venv", ".labb", "node_modules", "staticfiles", "__pycache__"]
    if report.manifest.tests_enabled:
        expected.append(".pytest_cache")
    missing = [pattern for pattern in expected if pattern not in normalized]
    if missing:
        report.add(
            STATUS_WARNING,
            ".gitignore generated artifacts",
            f"these generated or local paths may not be ignored: {', '.join(missing)}.",
            hint="Add the missing ignore patterns so environments, caches, and build output stay untracked.",
        )


# ---------------------------------------------------------------------------
# Documentation
# ---------------------------------------------------------------------------


def _iter_markdown_links(text: str) -> list[tuple[int, str]]:
    links: list[tuple[int, str]] = []
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        if _CODE_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        cleaned = _INLINE_CODE_RE.sub("", line)
        for match in _LINK_RE.finditer(cleaned):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1].strip()
            links.append((lineno, target))
    return links


def _link_problems(root: Path, path: Path, text: str) -> list[str]:
    problems: list[str] = []
    resolved_root = root.resolve()
    for lineno, raw_target in _iter_markdown_links(text):
        target = raw_target.strip()
        if not target or target.startswith("#"):
            continue
        if _SCHEME_RE.match(target) or target.startswith("//"):
            continue
        unquoted = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if not unquoted:
            continue
        if unquoted.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", unquoted):
            problems.append(f"{path.name}:{lineno} links to an absolute path ({target})")
            continue
        candidate = (path.parent / unquoted).resolve()
        if not candidate.is_relative_to(resolved_root):
            problems.append(f"{path.name}:{lineno} link escapes the project root ({target})")
            continue
        if not candidate.exists():
            problems.append(f"{path.name}:{lineno} broken relative link ({target})")
    return problems


def _check_docs(report: CheckReport, root: Path, facts: ProjectFacts) -> None:
    manifest = report.manifest
    expected = documentation_files_for(
        manifest.ai_docs, manifest.dashboard, manifest.template_version
    )
    if not manifest.raw["options"].get("page_version") and "docs/WIDGET_GUIDE.md" in expected:
        expected.remove("docs/WIDGET_GUIDE.md")
    missing = _missing_files(root, expected)
    if missing:
        report.add(
            STATUS_ERROR,
            "Documentation files",
            f"missing: {', '.join(missing)}",
            hint="Run `lazy-lanzy docs` to generate missing AI-facing documents, or re-run init with docs enabled.",
        )
    else:
        report.add(
            STATUS_OK,
            "Documentation files",
            f"all {len(expected)} documentation files are present"
            + ("" if manifest.ai_docs else " (AI docs disabled; README.md only)")
            + ".",
        )

    if manifest.ai_docs and set(manifest.documentation_files) != set(expected):
        report.add(
            STATUS_WARNING,
            "Manifest documentation list",
            "The manifest's documentation file list does not match the expected files.",
            hint="Run `lazy-lanzy docs` to refresh documentation and synchronize the manifest.",
        )

    outdated: list[str] = []
    unmanaged: list[str] = []
    malformed: list[str] = []
    broken_links: list[str] = []
    checked_links = 0
    checked_docs = 0
    markers_ok = 0

    for rel in expected:
        doc_spec = DOC_SPECS_BY_PATH.get(rel)
        path = root / rel
        if doc_spec is None or not path.is_file():
            continue
        checked_docs += 1
        text = _read_text(path)
        if text is None:
            report.add(
                STATUS_ERROR,
                f"Documentation: {rel}",
                "Could not read the file as UTF-8 text.",
                hint="Restore the file from version control or regenerate it with `lazy-lanzy docs`.",
            )
            continue
        try:
            layout = locate_markers(text)
        except MarkerIssue as issue:
            if issue.unmanaged:
                unmanaged.append(rel)
            else:
                malformed.append(f"{rel}: {issue.message}")
            links = _link_problems(root, path, text)
            checked_links += len(_iter_markdown_links(text))
            broken_links.extend(links)
            continue
        except Exception as exc:  # pragma: no cover - defensive
            malformed.append(f"{rel}: {exc}")
            continue

        markers_ok += 1
        existing_managed = text[layout.managed_start : layout.managed_end]
        if existing_managed.endswith("\r\n"):
            existing_managed = existing_managed[:-2]
        elif existing_managed.endswith("\n"):
            existing_managed = existing_managed[:-1]
        try:
            expected_managed = render_managed_block(doc_spec, facts)
        except Exception as exc:  # pragma: no cover - template errors surface during docs
            report.add(
                STATUS_ERROR,
                f"Documentation template for {rel}",
                f"Could not render the managed block: {exc}",
                hint="Reinstall Lazy-Lanzy; the packaged documentation templates may be incomplete.",
            )
            continue
        if existing_managed != expected_managed:
            outdated.append(rel)
        links = _link_problems(root, path, text)
        checked_links += len(_iter_markdown_links(text))
        broken_links.extend(links)

    if markers_ok:
        report.add(
            STATUS_OK,
            "Documentation markers",
            f"{markers_ok} of {checked_docs} checked documents have well-formed managed and user blocks.",
        )
    if unmanaged:
        report.add(
            STATUS_WARNING,
            "Unmanaged documentation files",
            f"no lazy-lanzy markers found in: {', '.join(unmanaged)}.",
            hint="`lazy-lanzy docs` leaves unmanaged files untouched; restore the markers or keep these files manual.",
        )
    if malformed:
        report.add(
            STATUS_ERROR,
            "Malformed documentation markers",
            "; ".join(malformed),
            hint="Each file needs exactly one managed begin/end pair before one user begin/end pair; restore the markers.",
        )
    if outdated:
        report.add(
            STATUS_WARNING,
            "Outdated managed documentation blocks",
            f"managed blocks differ from current scaffold facts in: {', '.join(outdated)}.",
            hint="Run `lazy-lanzy docs --diff` to review and `lazy-lanzy docs` to refresh; user notes are preserved.",
        )
    if broken_links:
        report.add(
            STATUS_ERROR,
            "Documentation links",
            "; ".join(broken_links),
            hint="Fix the listed relative paths or restore the missing targets; links must stay inside the project.",
        )
    elif checked_links:
        report.add(
            STATUS_OK,
            "Documentation links",
            f"all relative links resolve ({checked_links} links checked across {checked_docs} documents).",
        )
    else:
        report.add(STATUS_OK, "Documentation links", "no relative links needed checking.")

    if manifest.ai_docs:
        for rel in ("GEMINI.md", "CLAUDE.md"):
            path = root / rel
            if path.is_file():
                text = _read_text(path) or ""
                if "AGENTS.md" not in text:
                    report.add(
                        STATUS_ERROR,
                        f"Pointer document: {rel}",
                        f"{rel} does not reference AGENTS.md.",
                        hint="Point GEMINI.md and CLAUDE.md at AGENTS.md instead of duplicating rules.",
                    )


def _check_inspection(report: CheckReport, facts: ProjectFacts) -> None:
    summary = (
        f"apps detected: {len(facts.apps)}; concrete models: {len(facts.concrete_models)}; "
        f"abstract models: {len(facts.abstract_models)}; migration files: "
        f"{len(facts.migration_files)}; compiled CSS: {facts.output_css_display}."
    )
    if facts.missing_starter_apps:
        report.add(
            STATUS_ERROR,
            "Starter app detection",
            f"missing starter apps: {', '.join(facts.missing_starter_apps)}; {summary}",
            hint="Restore apps/core, apps/accounts, and apps/common with their apps.py files.",
        )
    else:
        report.add(STATUS_OK, "Project inspection", summary)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _check_portfolio_template(report: CheckReport, root: Path) -> None:
    required = (
        "manage.py",
        "pyproject.toml",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "config/urls.py",
        "apps/portfolio/models.py",
        "apps/portfolio/views.py",
        "apps/portfolio/urls.py",
        "apps/portfolio/management/commands/seed_portfolio.py",
        "static/css/portfolio.css",
        "static/vendor/alpine.min.js",
        "static/vendor/unpoly.min.js",
        "templates/base.html",
        "templates/portfolio/home.html",
        "templates/portfolio/projects.html",
        "templates/portfolio/project_detail.html",
        "templates/portfolio/writing.html",
        "templates/portfolio/contact.html",
    )
    missing = [rel for rel in required if not (root / rel).is_file()]
    if missing:
        report.add(
            STATUS_ERROR,
            "Core project files",
            f"Missing portfolio scaffold files: {', '.join(missing)}.",
            hint="Restore the missing files or regenerate with `lazy-lanzy init --template django-portfolio --force`.",
        )
    else:
        report.add(STATUS_OK, "Core project files", "All portfolio scaffold files are present.")

    base_path = root / "config/settings/base.py"
    if base_path.is_file():
        source = base_path.read_text(encoding="utf-8")
        if "apps.portfolio" in source and "django_cotton" in source and "labb" in source:
            report.add(
                STATUS_OK, "Django settings", "Portfolio, Cotton, and labb apps are configured."
            )
        else:
            report.add(
                STATUS_ERROR,
                "Django settings",
                "config/settings/base.py must register apps.portfolio, django_cotton, and labb.",
            )


def _check_rest_api_template(report: CheckReport, root: Path) -> None:
    required = (
        "manage.py",
        "pyproject.toml",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "config/urls.py",
        "apps/api/urls.py",
        "apps/common/exceptions.py",
        "apps/core/views.py",
        "apps/accounts/views.py",
        "apps/accounts/urls.py",
        "apps/items/models.py",
        "apps/items/views.py",
        "apps/items/serializers.py",
    )
    missing = [rel for rel in required if not (root / rel).is_file()]
    if missing:
        report.add(
            STATUS_ERROR,
            "Core project files",
            f"Missing REST API scaffold files: {', '.join(missing)}.",
            hint="Restore the missing files or regenerate with `lazy-lanzy init --template django-rest-api --force`.",
        )
    else:
        report.add(STATUS_OK, "Core project files", "All REST API scaffold files are present.")

    pyproject_path = root / "pyproject.toml"
    if pyproject_path.is_file():
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        deps = " ".join(data.get("project", {}).get("dependencies", [])).lower()
        required_pkgs = (
            "django",
            "djangorestframework",
            "drf-spectacular",
            "djangorestframework-simplejwt",
            "django-filter",
            "django-cors-headers",
        )
        missing_pkgs = [pkg for pkg in required_pkgs if pkg not in deps]
        if missing_pkgs:
            report.add(
                STATUS_ERROR,
                "pyproject.toml dependencies",
                f"Missing REST API dependencies: {', '.join(missing_pkgs)}.",
            )
        else:
            report.add(
                STATUS_OK,
                "pyproject.toml dependencies",
                "Django, DRF, drf-spectacular, SimpleJWT, django-filter, and CORS are declared.",
            )

    base_path = root / "config/settings/base.py"
    if base_path.is_file():
        source = base_path.read_text(encoding="utf-8")
        needed = ("REST_FRAMEWORK", "SPECTACULAR_SETTINGS", "CORS_ALLOWED_ORIGINS", "apps.items")
        missing_keys = [k for k in needed if k not in source]
        if missing_keys:
            report.add(
                STATUS_ERROR,
                "Django settings",
                f"config/settings/base.py is missing: {', '.join(missing_keys)}.",
            )
        else:
            report.add(
                STATUS_OK,
                "Django settings",
                "DRF, OpenAPI (drf-spectacular), CORS, and API apps are configured.",
            )


def check_project(root: Path, manifest: Manifest, *, strict: bool = False) -> CheckReport:
    """Validate a generated project without modifying the filesystem."""
    root = Path(root)
    report = CheckReport(root=root, manifest=manifest, strict=strict)
    facts = inspect_project(root, manifest)

    _check_manifest(report)
    if manifest.dashboard:
        from .theme_editor import inspect_editor

        for issue in inspect_editor(root).issues:
            report.add(
                STATUS_ERROR,
                "Custom theme editor",
                issue,
                hint="Run lazy-lanzy ui customize --dry-run.",
            )

    if manifest.template_id == config.TEMPLATE_DJANGO_PORTFOLIO:
        _check_portfolio_template(report, root)
        _check_python_version_file(report, root)
        _check_node_packages(report, root)
        production_path = root / "config/settings/production.py"
        if production_path.is_file():
            tree = _parse_python(report, production_path, "Production settings")
            if tree is not None:
                _check_production_settings(
                    report, tree, production_path.read_text(encoding="utf-8")
                )
        _check_labb_yaml(report, root)
        _check_input_css(report, root)
        _check_output_css(report, root)
        _check_env_example(report, root)
        _check_gitignore(report, root)
        _check_inspection(report, facts)
        _check_docs(report, root, facts)
        return report

    if manifest.template_id == config.TEMPLATE_DJANGO_REST_API:
        _check_rest_api_template(report, root)
        _check_python_version_file(report, root)
        production_path = root / "config/settings/production.py"
        if production_path.is_file():
            tree = _parse_python(report, production_path, "Production settings")
            if tree is not None:
                _check_production_settings(
                    report, tree, production_path.read_text(encoding="utf-8")
                )
        _check_env_example(report, root)
        _check_gitignore(report, root)
        _check_inspection(report, facts)
        _check_docs(report, root, facts)
        return report

    _check_files(report, root)
    _check_crud(report, root)
    if manifest.dashboard and (
        manifest.raw["options"].get("page_version")
        or manifest.template_version == config.TEMPLATE_VERSIONS[config.DEFAULT_TEMPLATE]
    ):
        from .pages import inspect_pages

        try:
            inspect_pages(root)
            report.add(
                STATUS_OK, "Widget pages", "Page definitions and module references validated."
            )
        except (OSError, ValueError, LazyLanzyError) as exc:
            report.add(STATUS_ERROR, "Widget pages", str(exc))
    _check_pyproject(report, root)
    _check_python_version_file(report, root)
    _check_node_packages(report, root)

    base_path = root / "config/settings/base.py"
    if base_path.is_file():
        tree = _parse_python(report, base_path, "Django settings (base.py)")
        if tree is not None:
            source = base_path.read_text(encoding="utf-8")
            _check_base_settings(report, tree, source)

    development_path = root / "config/settings/development.py"
    if development_path.is_file():
        tree = _parse_python(report, development_path, "Development settings")
        if tree is not None:
            _check_development_settings(report, tree, development_path.read_text(encoding="utf-8"))

    production_path = root / "config/settings/production.py"
    if production_path.is_file():
        tree = _parse_python(report, production_path, "Production settings")
        if tree is not None:
            _check_production_settings(report, tree, production_path.read_text(encoding="utf-8"))

    _check_urls(report, root)
    _check_app_configs(report, root)
    _check_labb_yaml(report, root)
    _check_input_css(report, root)
    _check_output_css(report, root)
    _check_templates(report, root)
    _check_env_example(report, root)
    _check_gitignore(report, root)
    _check_inspection(report, facts)
    _check_docs(report, root, facts)
    return report


def format_report(report: CheckReport) -> str:
    """Render a deterministic plain-text report (useful without Rich)."""
    lines = [
        f"Lazy-Lanzy check: {report.manifest.project_title} ({report.manifest.project_name})",
        f"Path: {report.root}",
        "",
    ]
    labels = {STATUS_OK: "OK", STATUS_WARNING: "WARN", STATUS_ERROR: "ERROR"}
    for item in report.items:
        lines.append(f"[{labels[item.status]}] {item.title}: {item.detail}")
        if item.hint:
            lines.append(f"       hint: {item.hint}")
    lines.extend(
        [
            "",
            f"Summary: {len(report.passed_items)} ok, {len(report.warnings)} warnings, "
            f"{len(report.errors)} errors" + (" (strict mode)" if report.strict else ""),
            "Result: PASS" if report.ok else "Result: FAIL",
        ]
    )
    return "\n".join(lines) + "\n"


__all__ = [
    "STATUS_ERROR",
    "STATUS_OK",
    "STATUS_WARNING",
    "CheckItem",
    "CheckReport",
    "check_project",
    "format_report",
]
