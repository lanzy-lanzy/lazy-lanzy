"""Project manifest loading and read-only project inspection.

The inspection helpers intentionally use only metadata from ``.lazy-lanzy.json``
plus conservative filesystem and AST inspection. They never import or execute
code from the inspected project.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from lazy_lanzy import config
from lazy_lanzy.errors import ManifestError, UsageError

EXPECTED_STARTER_APPS = ("core", "accounts", "common")
TEMPLATE_STARTER_APPS: dict[str, tuple[str, ...]] = {
    config.TEMPLATE_DJANGO_LABB: ("core", "accounts", "common"),
    config.TEMPLATE_DJANGO_PORTFOLIO: ("portfolio", "common"),
    config.TEMPLATE_DJANGO_REST_API: ("core", "accounts", "common", "items"),
}

_KNOWN_APP_PURPOSES = {
    "core": "Home/index endpoint (`/`) and health endpoint (`/health/`).",
    "accounts": ("Authentication and user profile views (or placeholder in clean starters)."),
    "common": "Shared building blocks; contains the abstract `TimeStampedModel` base.",
    "portfolio": (
        "Editorial portfolio showcase, filterable projects, writing, testimonials, "
        "contact inbox, and `seed_portfolio` command."
    ),
    "items": "Reference owner-scoped REST API ViewSet (`/api/v1/items/`).",
    "api": "Versioned API router (`/api/v1/`) and OpenAPI 3 / Swagger / ReDoc routes.",
}


@dataclass(frozen=True)
class Manifest:
    """Validated contents of ``.lazy-lanzy.json``."""

    schema_version: int
    generator_name: str
    generator_version: str
    template_id: str
    template_version: str
    project_name: str
    project_title: str
    python_module: str
    python_version: str
    database: str
    ai_docs: bool
    tests_enabled: bool
    dashboard: bool
    dashboard_theme: str
    scaffold_files: tuple[str, ...]
    documentation_files: tuple[str, ...]
    raw: dict[str, Any] = field(repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serializable manifest representation."""
        return {
            **{k: self.raw[k] for k in ("modules", "components") if k in self.raw},
            "schema_version": self.schema_version,
            "generator": {"name": self.generator_name, "version": self.generator_version},
            "template": {"id": self.template_id, "version": self.template_version},
            "project": {
                "name": self.project_name,
                "title": self.project_title,
                "python_module": self.python_module,
            },
            "options": {
                "python": self.python_version,
                "database": self.database,
                "ai_docs": self.ai_docs,
                "tests": self.tests_enabled,
                "dashboard": self.dashboard,
                "dashboard_theme": self.dashboard_theme,
                **{
                    k: self.raw["options"][k]
                    for k in ("preset", "page_version")
                    if k in self.raw["options"]
                },
            },
            "files": {
                "scaffold": sorted(self.scaffold_files),
                "documentation": sorted(self.documentation_files),
            },
        }

    def with_documentation(self, files: list[str], *, ai_docs: bool = True) -> Manifest:
        """Return a copy with an updated documentation file list and flag."""
        data = self.to_dict()
        data["options"]["ai_docs"] = ai_docs
        data["files"]["documentation"] = sorted(files)
        return Manifest(
            schema_version=self.schema_version,
            generator_name=self.generator_name,
            generator_version=self.generator_version,
            template_id=self.template_id,
            template_version=self.template_version,
            project_name=self.project_name,
            project_title=self.project_title,
            python_module=self.python_module,
            python_version=self.python_version,
            database=self.database,
            ai_docs=ai_docs,
            tests_enabled=self.tests_enabled,
            dashboard=self.dashboard,
            dashboard_theme=self.dashboard_theme,
            scaffold_files=self.scaffold_files,
            documentation_files=tuple(sorted(files)),
            raw=data,
        )


def build_manifest(
    *,
    project_name: str,
    project_title: str,
    python_module: str,
    template_id: str,
    template_version: str,
    python_version: str,
    database: str,
    ai_docs: bool,
    tests_enabled: bool,
    scaffold_files: list[str],
    documentation_files: list[str],
    dashboard: bool = False,
    dashboard_theme: str = config.DEFAULT_DASHBOARD_THEME,
    preset: str = "standard",
) -> Manifest:
    """Create a manifest for a newly generated project."""
    data = {
        "schema_version": config.MANIFEST_SCHEMA_VERSION,
        "generator": {"name": config.GENERATOR_NAME, "version": config.GENERATOR_VERSION},
        "template": {"id": template_id, "version": template_version},
        "project": {
            "name": project_name,
            "title": project_title,
            "python_module": python_module,
        },
        "options": {
            "python": python_version,
            "database": database,
            "ai_docs": ai_docs,
            "tests": tests_enabled,
            "dashboard": dashboard,
            "dashboard_theme": dashboard_theme,
            **({"preset": preset, "page_version": 1} if dashboard else {}),
        },
        "files": {
            "scaffold": sorted(scaffold_files),
            "documentation": sorted(documentation_files),
        },
    }
    return _manifest_from_dict(data)


def _require_mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: expected '{path}' to be a JSON object.",
            hint="Restore the manifest or regenerate the project with a fresh init.",
        )
    return value


def _require_str(mapping: dict[str, Any], key: str, path: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: '{path}.{key}' must be a non-empty string.",
            hint="Restore the manifest or regenerate the project with a fresh init.",
        )
    return value


def _require_bool(mapping: dict[str, Any], key: str, path: str) -> bool:
    value = mapping.get(key)
    if not isinstance(value, bool):
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: '{path}.{key}' must be true or false.",
            hint="Restore the manifest or regenerate the project with a fresh init.",
        )
    return value


def _require_str_list(mapping: dict[str, Any], key: str, path: str) -> tuple[str, ...]:
    value = mapping.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: '{path}.{key}' must be a list of relative paths.",
            hint="Restore the manifest or regenerate the project with a fresh init.",
        )
    return tuple(value)


def _manifest_from_dict(data: dict[str, Any]) -> Manifest:
    schema_version = data.get("schema_version")
    if schema_version != config.MANIFEST_SCHEMA_VERSION:
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: unsupported schema_version {schema_version!r} "
            f"(expected {config.MANIFEST_SCHEMA_VERSION}).",
            hint="This project was created by an incompatible Lazy-Lanzy version.",
        )

    generator = _require_mapping(data.get("generator"), "generator")
    template = _require_mapping(data.get("template"), "template")
    project = _require_mapping(data.get("project"), "project")
    options = _require_mapping(data.get("options"), "options")
    files = _require_mapping(data.get("files"), "files")

    project_name = _require_str(project, "name", "project")
    try:
        name = config.validate_project_name(project_name)
    except UsageError as exc:
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: invalid project name {project_name!r}: {exc.message}",
            hint="Edit 'project.name' in the manifest or regenerate the project.",
        ) from exc

    python_version = _require_str(options, "python", "options")
    try:
        config.validate_python_version(python_version)
    except UsageError as exc:
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: invalid 'options.python': {exc.message}",
            hint="Use one of the supported Python versions in the manifest.",
        ) from exc

    database = _require_str(options, "database", "options")
    try:
        config.validate_database(database)
    except UsageError as exc:
        raise ManifestError(
            f"{config.MANIFEST_FILENAME}: invalid 'options.database': {exc.message}",
            hint="Generated projects use the sqlite database option.",
        ) from exc

    dashboard = _require_bool(options, "dashboard", "options") if "dashboard" in options else False
    theme = options.get("dashboard_theme", config.DEFAULT_DASHBOARD_THEME)
    if theme not in config.SUPPORTED_DASHBOARD_THEMES:
        raise ManifestError(
            "Invalid options.dashboard_theme", hint="Choose minimalist, glass or neumorphic."
        )
    return Manifest(
        dashboard=dashboard,
        dashboard_theme=theme,
        schema_version=schema_version,
        generator_name=_require_str(generator, "name", "generator"),
        generator_version=_require_str(generator, "version", "generator"),
        template_id=_require_str(template, "id", "template"),
        template_version=_require_str(template, "version", "template"),
        project_name=name.slug,
        project_title=_require_str(project, "title", "project"),
        python_module=_require_str(project, "python_module", "project"),
        python_version=python_version,
        database=database,
        ai_docs=_require_bool(options, "ai_docs", "options"),
        tests_enabled=_require_bool(options, "tests", "options"),
        scaffold_files=_require_str_list(files, "scaffold", "files"),
        documentation_files=_require_str_list(files, "documentation", "files"),
        raw=data,
    )


def load_manifest(root: Path) -> Manifest:
    """Load and validate ``.lazy-lanzy.json`` from a project root."""
    root = Path(root)
    path = root / config.MANIFEST_FILENAME
    if not root.is_dir():
        raise ManifestError(
            f"Project directory does not exist: {root}",
            hint="Pass --path with an existing project directory generated by lazy-lanzy.",
        )
    if not path.is_file():
        raise ManifestError(
            f"No {config.MANIFEST_FILENAME} found in {root}.",
            hint=(
                "Run this command from the root of a project generated by lazy-lanzy, "
                "or pass --path <project-directory>."
            ),
        )
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestError(
            f"Could not read {path}: {exc}",
            hint="Check file permissions and try again.",
        ) from exc
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ManifestError(
            f"{path} is not valid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno}).",
            hint="Restore the manifest from version control or regenerate the project.",
        ) from exc
    if not isinstance(data, dict):
        raise ManifestError(
            f"{path} must contain a JSON object.",
            hint="Restore the manifest from version control or regenerate the project.",
        )
    return _manifest_from_dict(data)


def dump_manifest(manifest: Manifest) -> str:
    """Serialize a manifest deterministically with a trailing newline."""
    return json.dumps(manifest.to_dict(), indent=2, ensure_ascii=False) + "\n"


@dataclass(frozen=True)
class DetectedApp:
    dir_name: str
    module: str
    label: str
    purpose: str
    has_migrations: bool
    has_models: bool


@dataclass(frozen=True)
class DetectedModel:
    name: str
    app: str
    abstract: bool
    file: str
    line: int


@dataclass(frozen=True)
class ProjectFacts:
    """Facts available to documentation templates and validators."""

    root: Path
    project_name: str
    project_title: str
    python_module: str
    template_id: str
    template_title: str
    template_version: str
    generator_version: str
    python_version: str
    python_requires: str
    python_tag: str
    python_short: str
    database: str
    database_display: str
    ai_docs: bool
    tests_enabled: bool
    dashboard: bool
    dashboard_theme: str
    django_spec: str
    django_series: str
    labbui_spec: str
    labbui_series: str
    cotton_spec: str
    cotton_series: str
    django_shortcuts_spec: str
    django_browser_reload_spec: str
    pytest_spec: str
    pytest_django_spec: str
    ruff_spec: str
    tailwind_version: str
    tailwind_series: str
    daisyui_version: str
    daisyui_series: str
    apps: tuple[DetectedApp, ...]
    missing_starter_apps: tuple[str, ...]
    models: tuple[DetectedModel, ...]
    migration_files: tuple[str, ...]
    files_present: dict[str, bool]
    output_css_bytes: int
    css_input: str
    css_output: str
    labb_packages: tuple[str, ...]
    node_modules_present: bool
    uv_lock_present: bool
    initial_components: tuple[str, ...] = ()
    planned_sources: dict[str, bytes] = field(default_factory=dict, repr=False)

    def file_present(self, relative_path: str) -> bool:
        return self.files_present.get(relative_path, False)

    @property
    def output_css_display(self) -> str:
        if self.output_css_bytes <= 0:
            return "missing"
        if self.output_css_bytes < 1024:
            return f"{self.output_css_bytes} bytes"
        return f"{self.output_css_bytes / 1024:.1f} KB"

    @property
    def concrete_models(self) -> tuple[DetectedModel, ...]:
        return tuple(model for model in self.models if not model.abstract)

    @property
    def abstract_models(self) -> tuple[DetectedModel, ...]:
        return tuple(model for model in self.models if model.abstract)


def _class_name(node: ast.expr) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _class_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return None


def _model_classes_from_source(source: str, file: str, app: str) -> list[DetectedModel]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    model_bases = {"Model"}
    for statement in tree.body:
        if isinstance(statement, ast.ImportFrom) and statement.module == "apps.common.models":
            for alias in statement.names:
                if alias.name == "TimeStampedModel":
                    model_bases.add(alias.asname or alias.name)
    found: list[DetectedModel] = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        bases = [name for name in (_class_name(base) for base in node.bases) if name]
        if not any(base in model_bases or base.endswith(".Model") for base in bases):
            continue
        abstract = False
        for stmt in node.body:
            if isinstance(stmt, ast.ClassDef) and stmt.name == "Meta":
                for item in stmt.body:
                    if isinstance(item, ast.Assign):
                        targets = [
                            target.id for target in item.targets if isinstance(target, ast.Name)
                        ]
                        if (
                            "abstract" in targets
                            and isinstance(item.value, ast.Constant)
                            and item.value.value is True
                        ):
                            abstract = True
        found.append(
            DetectedModel(
                name=node.name,
                app=app,
                abstract=abstract,
                file=file,
                line=node.lineno,
            )
        )
    return found


def detect_apps_and_models(root: Path) -> tuple[list[DetectedApp], list[DetectedModel]]:
    """Inspect ``apps/*/apps.py`` and ``apps/*/models.py`` without importing them."""
    apps: list[DetectedApp] = []
    models: list[DetectedModel] = []
    apps_dir = root / "apps"
    if not apps_dir.is_dir():
        return apps, models
    for child in sorted(apps_dir.iterdir(), key=lambda path: path.name):
        if not child.is_dir() or child.name.startswith((".", "_")):
            continue
        apps_py = child / "apps.py"
        if not apps_py.is_file():
            continue
        try:
            text = apps_py.read_text(encoding="utf-8")
        except OSError:
            text = ""
        name_match = re.search(r"^\s*name\s*=\s*[\"']([^\"']+)[\"']", text, re.MULTILINE)
        label_match = re.search(r"^\s*label\s*=\s*[\"']([^\"']+)[\"']", text, re.MULTILINE)
        module = name_match.group(1) if name_match else f"apps.{child.name}"
        label = label_match.group(1) if label_match else child.name
        models_py = child / "models.py"
        has_models = models_py.is_file()
        if has_models:
            try:
                model_source = models_py.read_text(encoding="utf-8")
            except OSError:
                model_source = ""
            models.extend(
                _model_classes_from_source(model_source, f"apps/{child.name}/models.py", label)
            )
        purpose = _KNOWN_APP_PURPOSES.get(
            label, "Detected project app. Describe its responsibilities in the user notes."
        )
        if label == "accounts" and (child / "urls.py").is_file():
            purpose = "Account forms, authentication views and named routes."
        apps.append(
            DetectedApp(
                dir_name=child.name,
                module=module,
                label=label,
                purpose=purpose,
                has_migrations=(child / "migrations").is_dir(),
                has_models=has_models,
            )
        )
    return apps, models


def _load_labb_info(root: Path) -> tuple[str, str, tuple[str, ...]]:
    css_input = "static_src/input.css"
    css_output = "static/css/output.css"
    packages: tuple[str, ...] = ("themes", "components", "reactivity")
    labb_yaml = root / "labb.yaml"
    if not labb_yaml.is_file():
        return css_input, css_output, packages
    try:
        data = yaml.safe_load(labb_yaml.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return css_input, css_output, packages
    if not isinstance(data, dict):
        return css_input, css_output, packages
    css = data.get("css")
    if isinstance(css, dict):
        build = css.get("build")
        if isinstance(build, dict):
            if isinstance(build.get("input"), str) and build["input"]:
                css_input = build["input"]
            if isinstance(build.get("output"), str) and build["output"]:
                css_output = build["output"]
        pkg_spec = css.get("packages")
        if isinstance(pkg_spec, dict) and isinstance(pkg_spec.get("labb"), list):
            packages = tuple(str(item) for item in pkg_spec["labb"])
    return css_input, css_output, packages


def inspect_project(root: Path, manifest: Manifest) -> ProjectFacts:
    """Collect verifiable facts about a generated project."""
    from lazy_lanzy.registry import registry

    root = Path(root)
    apps, models = detect_apps_and_models(root)
    detected_labels = {app.label for app in apps}
    expected_apps = TEMPLATE_STARTER_APPS.get(manifest.template_id, EXPECTED_STARTER_APPS)
    missing_apps = tuple(name for name in expected_apps if name not in detected_labels)

    migration_files: list[str] = []
    for app in apps:
        migrations_dir = root / "apps" / app.dir_name / "migrations"
        if migrations_dir.is_dir():
            for path in sorted(migrations_dir.glob("*.py")):
                if path.name == "__init__.py":
                    continue
                migration_files.append(path.relative_to(root).as_posix())

    tracked_paths = (
        *(
            sorted(config.DASHBOARD_FILES | config.AUTH_FILES | config.ROLE_FILES)
            if manifest.dashboard
            else []
        ),
        "templates/base.html",
        "templates/core/home.html",
        "templates/cotton/components/site_header.html",
        "templates/cotton/components/site_footer.html",
        "static_src/input.css",
        "static/css/output.css",
        "labb.yaml",
        "package.json",
        "pyproject.toml",
        "manage.py",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "config/urls.py",
        "apps/core/views.py",
        "apps/core/urls.py",
        "apps/core/apps.py",
        "apps/accounts/apps.py",
        "apps/common/models.py",
        "tests/conftest.py",
        ".env.example",
        ".gitignore",
        "uv.lock",
    )
    files_present = {rel: (root / rel).is_file() for rel in tracked_paths}
    files_present["apps/accounts/models.py"] = "apps/accounts/models.py" in manifest.scaffold_files
    files_present["apps/widgets/editor.py"] = "apps/widgets/editor.py" in manifest.scaffold_files
    files_present["config/page.schema.json"] = "config/page.schema.json" in manifest.scaffold_files
    output_css = root / "static/css/output.css"
    output_css_bytes = output_css.stat().st_size if output_css.is_file() else 0
    css_input, css_output, labb_packages = _load_labb_info(root)

    template_title = manifest.template_id
    try:
        template_title = registry.get(manifest.template_id).title
    except Exception:  # pragma: no cover - defensive; registry lookup is expected to succeed
        template_title = manifest.template_id

    from .components import CATALOG

    record = manifest.raw.get("components")
    recorded = record.get("resolved") if isinstance(record, dict) else None
    components = tuple(k for k in CATALOG if k in recorded) if isinstance(recorded, list) else ()
    return ProjectFacts(
        initial_components=components,
        root=root,
        project_name=manifest.project_name,
        project_title=manifest.project_title,
        python_module=manifest.python_module,
        template_id=manifest.template_id,
        template_title=template_title,
        template_version=manifest.template_version,
        generator_version=manifest.generator_version,
        python_version=manifest.python_version,
        python_requires=config.python_requires_spec(manifest.python_version),
        python_tag=config.python_tag(manifest.python_version),
        python_short=config.python_short(manifest.python_version),
        database=manifest.database,
        database_display="SQLite" if manifest.database == "sqlite" else manifest.database,
        ai_docs=manifest.ai_docs,
        tests_enabled=manifest.tests_enabled,
        dashboard=manifest.dashboard,
        dashboard_theme=manifest.dashboard_theme,
        django_spec=config.DJANGO_VERSION_SPEC,
        django_series=config.DJANGO_SERIES,
        labbui_spec=config.LABBUI_VERSION_SPEC,
        labbui_series=config.LABBUI_SERIES,
        cotton_spec=config.DJANGO_COTTON_VERSION_SPEC,
        cotton_series=config.DJANGO_COTTON_SERIES,
        django_shortcuts_spec=config.DJANGO_SHORTCUTS_VERSION_SPEC,
        django_browser_reload_spec=config.DJANGO_BROWSER_RELOAD_VERSION_SPEC,
        pytest_spec=config.PYTEST_VERSION_SPEC,
        pytest_django_spec=config.PYTEST_DJANGO_VERSION_SPEC,
        ruff_spec=config.RUFF_VERSION_SPEC,
        tailwind_version=config.TAILWIND_VERSION,
        tailwind_series=config.TAILWIND_SERIES,
        daisyui_version=config.DAISYUI_VERSION,
        daisyui_series=config.DAISYUI_SERIES,
        apps=tuple(apps),
        missing_starter_apps=missing_apps,
        models=tuple(models),
        migration_files=tuple(migration_files),
        files_present=files_present,
        output_css_bytes=output_css_bytes,
        css_input=css_input,
        css_output=css_output,
        labb_packages=labb_packages,
        node_modules_present=(root / "node_modules").is_dir(),
        uv_lock_present=(root / "uv.lock").is_file(),
    )


def facts_from_manifest(root: Path, manifest: Manifest) -> ProjectFacts:
    return inspect_project(root, manifest)
