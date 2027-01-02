"""Safe, staging-based project generation."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.resources import files as resource_files
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath

from jinja2 import Environment, PackageLoader, StrictUndefined, TemplateError

from lazy_lanzy import config
from lazy_lanzy.docs_generator import (
    ALL_DOC_PATHS,
    DOC_SPECS_BY_PATH,
    documentation_files_for,
    new_document_text,
)
from lazy_lanzy.errors import CollisionError, GenerationError
from lazy_lanzy.inspection import (
    build_manifest,
    dump_manifest,
    inspect_project,
    load_manifest,
)
from lazy_lanzy.registry import TemplateSpec, registry

from .workspace import REGISTRY as WORKSPACE

TEMPLATE_PACKAGE = "lazy_lanzy"
TEMPLATE_ROOT = "django_labb"
RAW_COPY_TOP_LEVEL_DIRS = frozenset({"static"})
# Template-only dotfile names are stored with a leading underscore and mapped
# back on output. This keeps them out of the repository's ignore rules so
# hatchling always packages them in wheels and sdists.
FILENAME_OVERRIDES = {"_gitignore": ".gitignore", "_python-version": ".python-version"}
# Existing documentation files are never overwritten by ``init --force``:
# they can contain user-maintained blocks that ``lazy-lanzy docs`` preserves.
DOCUMENTATION_PATHS = frozenset(ALL_DOC_PATHS)


def _template_base(template_root: str = TEMPLATE_ROOT) -> Traversable:
    return resource_files(TEMPLATE_PACKAGE).joinpath("templates", template_root)


def _walk_resource_files(base: Traversable, prefix: PurePosixPath) -> list[PurePosixPath]:
    entries: list[PurePosixPath] = []
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        rel = prefix / child.name
        if child.is_dir():
            entries.extend(_walk_resource_files(child, rel))
        elif child.is_file():
            entries.append(rel)
    return entries


def _output_rel(template_rel: PurePosixPath) -> str:
    parts = list(template_rel.parts)
    if parts[-1] in FILENAME_OVERRIDES:
        parts[-1] = FILENAME_OVERRIDES[parts[-1]]
    return PurePosixPath(*parts).as_posix()


SIGNIN_FILES = ("templates/registration/login.html", "tests/test_signin.py")


def _included_template_files(
    tests_enabled: bool,
    dashboard: bool = False,
    template_root: str = TEMPLATE_ROOT,
) -> list[PurePosixPath]:
    base = _template_base() if template_root == TEMPLATE_ROOT else _template_base(template_root)
    try:
        exists = base.is_dir()
        files = _walk_resource_files(base, PurePosixPath()) if exists else []
    except OSError as exc:
        raise GenerationError(
            f"Could not read the packaged template '{template_root}': {exc}",
            hint="The Lazy-Lanzy installation may be incomplete; reinstall the package.",
        ) from exc
    if not exists or not files:
        raise GenerationError(
            f"The packaged template '{template_root}' is missing or empty.",
            hint="The Lazy-Lanzy installation may be incomplete; reinstall the package.",
        )
    if template_root == TEMPLATE_ROOT and not dashboard:
        dashboard_files = (
            config.DASHBOARD_FILES
            | config.METRIC_FILES
            | config.WORKSPACE_FILES
            | config.DESIGN_FILES
            | config.UI_FILES
            | config.CATALOG_FILES
            | config.WIDGET_FILES
            | config.EDITOR_FILES
            | config.LAYOUT_FILES
            | config.AUTH_FILES
            | config.ROLE_FILES
            | {"apps/core/access.py", "tests/test_accounts.py", "tests/test_roles.py"}
        )
        files = [rel for rel in files if rel.as_posix() not in dashboard_files]
    files = [rel for rel in files if rel.as_posix() not in SIGNIN_FILES]
    if not tests_enabled:
        files = [rel for rel in files if rel.parts[0] != "tests"]
    return files


def expected_scaffold_files(
    tests_enabled: bool,
    dashboard: bool = False,
    template_id: str = config.DEFAULT_TEMPLATE,
) -> list[str]:
    """Return the scaffold file paths (POSIX, relative) for the options."""
    template_root = registry.get(template_id).resolved_template_dir
    return sorted(
        _output_rel(rel)
        for rel in _included_template_files(tests_enabled, dashboard, template_root)
    )


def _is_raw_copy(template_rel: PurePosixPath) -> bool:
    return bool(template_rel.parts) and template_rel.parts[0] in RAW_COPY_TOP_LEVEL_DIRS


def scaffold_environment() -> Environment:
    return Environment(
        loader=PackageLoader(TEMPLATE_PACKAGE, "templates"),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        autoescape=False,
        variable_start_string="[[",
        variable_end_string="]]",
        block_start_string="[%",
        block_end_string="%]",
        comment_start_string="[#",
        comment_end_string="#]",
    )


def scaffold_context(options: config.InitOptions, spec: TemplateSpec) -> dict[str, object]:
    """Variables available to every scaffold and documentation template."""
    import json

    from lazy_lanzy import widget_schema

    database_display = "SQLite" if options.database == "sqlite" else options.database
    return {
        "project_name": options.project.slug,
        "project_title": options.project.title,
        "python_module": options.project.python_module,
        "template_id": spec.id,
        "template_title": spec.title,
        "template_version": spec.version,
        "python_version": options.python_version,
        "python_requires": config.python_requires_spec(options.python_version),
        "python_tag": config.python_tag(options.python_version),
        "python_short": config.python_short(options.python_version),
        "database": options.database,
        "database_display": database_display,
        "dashboard": options.dashboard,
        "standalone_auth": options.standalone_auth,
        "public_landing": options.setup.public_landing,
        "layouts": options.setup.layouts,
        "security_runtime": Path(__file__)
        .with_name("security_runtime.py")
        .read_text(encoding="utf8")
        .rstrip(),
        "widget_contract": Path(widget_schema.__file__).read_text(encoding="utf8").rstrip(),
        "page_schema": json.dumps(widget_schema.schema(), indent=2),
        "page_defaults": {
            k: json.dumps(widget_schema.preset(k, options.preset == "blank"), indent=2)
            for k in ("overview", "analytics")
        },
        "dashboard_theme": options.dashboard_theme,
        "workspace": {k: v for k, v in WORKSPACE.items() if k != "examples"},
        "workspace_default": "adaptive",
        "dashboard_styles": config.SUPPORTED_DASHBOARD_THEMES,
        "ai_docs": options.ai_docs,
        "tests_enabled": options.tests_enabled,
        "generator_name": config.GENERATOR_NAME,
        "generator_version": config.GENERATOR_VERSION,
        "django_spec": config.DJANGO_VERSION_SPEC,
        "django_series": config.DJANGO_SERIES,
        "labbui_spec": config.LABBUI_VERSION_SPEC,
        "labbui_series": config.LABBUI_SERIES,
        "cotton_spec": config.DJANGO_COTTON_VERSION_SPEC,
        "cotton_series": config.DJANGO_COTTON_SERIES,
        "django_shortcuts_spec": config.DJANGO_SHORTCUTS_VERSION_SPEC,
        "django_browser_reload_spec": config.DJANGO_BROWSER_RELOAD_VERSION_SPEC,
        "drf_spec": config.DRF_VERSION_SPEC,
        "drf_spectacular_spec": config.DRF_SPECTACULAR_VERSION_SPEC,
        "drf_simplejwt_spec": config.DRF_SIMPLEJWT_VERSION_SPEC,
        "django_filter_spec": config.DJANGO_FILTER_VERSION_SPEC,
        "django_cors_headers_spec": config.DJANGO_CORS_HEADERS_VERSION_SPEC,
        "pytest_spec": config.PYTEST_VERSION_SPEC,
        "pytest_django_spec": config.PYTEST_DJANGO_VERSION_SPEC,
        "ruff_spec": config.RUFF_VERSION_SPEC,
        "tailwind_version": config.TAILWIND_VERSION,
        "tailwind_cli_version": config.TAILWIND_CLI_VERSION,
        "tailwind_series": config.TAILWIND_SERIES,
        "daisyui_version": config.DAISYUI_VERSION,
        "daisyui_series": config.DAISYUI_SERIES,
    }


def _render_scaffold(staging: Path, options: config.InitOptions, spec: TemplateSpec) -> list[str]:
    env = scaffold_environment()
    context = scaffold_context(options, spec)
    template_root = spec.resolved_template_dir
    base = _template_base() if template_root == TEMPLATE_ROOT else _template_base(template_root)
    rendered: list[str] = []
    included = (
        _included_template_files(options.tests_enabled, options.dashboard)
        if template_root == TEMPLATE_ROOT
        else _included_template_files(options.tests_enabled, options.dashboard, template_root)
    )
    if options.standalone_auth:
        included.extend(
            PurePosixPath(f)
            for f in SIGNIN_FILES
            if options.tests_enabled or not f.startswith("tests/")
        )
    for template_rel in included:
        out_rel = _output_rel(template_rel)
        target = staging / Path(out_rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        resource = base.joinpath(*template_rel.parts)
        try:
            if _is_raw_copy(template_rel):
                try:
                    contents = resource.read_bytes()
                except OSError as exc:
                    raise GenerationError(
                        f"Failed to read scaffold template resource '{template_rel.as_posix()}': {exc}",
                        hint="The Lazy-Lanzy installation may be incomplete; reinstall the package.",
                    ) from exc
                target.write_bytes(contents)
            else:
                template = env.get_template(f"{template_root}/{template_rel.as_posix()}")
                text = template.render(**context)
                target.write_text(text, encoding="utf-8", newline="\n")
        except TemplateError as exc:
            raise GenerationError(
                f"Failed to render scaffold template '{template_rel.as_posix()}': {exc}",
                hint="The Lazy-Lanzy installation may be incomplete; reinstall the package.",
            ) from exc
        except OSError as exc:
            raise GenerationError(
                f"Could not write generated file '{out_rel}' to the staging area: {exc}",
                hint="Check available disk space and directory permissions, then retry.",
            ) from exc
        rendered.append(out_rel)
    return sorted(rendered)


def _write_documentation(
    staging: Path,
    options: config.InitOptions,
    spec: TemplateSpec,
    scaffold_files: list[str],
) -> list[str]:
    doc_files = documentation_files_for(options.ai_docs, options.dashboard)
    manifest = build_manifest(
        project_name=options.project.slug,
        project_title=options.project.title,
        python_module=options.project.python_module,
        template_id=spec.id,
        template_version=spec.version,
        python_version=options.python_version,
        database=options.database,
        dashboard=options.dashboard,
        dashboard_theme=options.dashboard_theme,
        preset=options.preset,
        ai_docs=options.ai_docs,
        tests_enabled=options.tests_enabled,
        scaffold_files=scaffold_files,
        documentation_files=doc_files,
    )
    from .components import initial_components

    manifest.raw["components"] = initial_components(options)
    try:
        (staging / config.MANIFEST_FILENAME).write_text(
            dump_manifest(manifest), encoding="utf-8", newline="\n"
        )
    except OSError as exc:
        raise GenerationError(
            f"Could not write {config.MANIFEST_FILENAME} to the staging area: {exc}",
            hint="Check available disk space and directory permissions, then retry.",
        ) from exc
    if options.setup.modules:
        from .crud import add_crud

        for key, model, schema in options.setup.modules:
            files = add_crud(staging, key, model, False, schema=schema)
            scaffold_files.extend(
                path
                for path in files
                if path not in scaffold_files and path != config.MANIFEST_FILENAME
            )
    staged_manifest = load_manifest(staging)
    facts = inspect_project(staging, staged_manifest)
    for doc_path in doc_files:
        doc_spec = DOC_SPECS_BY_PATH[doc_path]
        try:
            target = staging / doc_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(new_document_text(doc_spec, facts), encoding="utf-8", newline="\n")
        except (TemplateError, OSError) as exc:
            raise GenerationError(
                f"Failed to generate documentation file '{doc_path}': {exc}",
                hint="The Lazy-Lanzy installation may be incomplete; reinstall the package.",
            ) from exc
    return doc_files


@dataclass(frozen=True)
class LockOutcome:
    status: str  # "created" | "skipped" | "unavailable" | "failed"
    message: str = ""


@dataclass(frozen=True)
class InstallStepOutcome:
    step: str  # "uv-sync" | "npm-install" | "labb-build"
    status: str  # "ok" | "skipped" | "unavailable" | "failed"
    message: str = ""


@dataclass(frozen=True)
class InstallOutcome:
    status: str  # "completed" | "partial" | "skipped" | "failed"
    steps: tuple[InstallStepOutcome, ...] = ()

    def step_succeeded(self, step_name: str) -> bool:
        return any(s.step == step_name and s.status == "ok" for s in self.steps)


@dataclass
class GenerationResult:
    destination: Path
    created_files: list[str] = field(default_factory=list)
    overwritten_files: list[str] = field(default_factory=list)
    unchanged_files: list[str] = field(default_factory=list)
    preserved_existing_files: bool = False
    preserved_doc_files: list[str] = field(default_factory=list)
    lock: LockOutcome = field(default_factory=lambda: LockOutcome("skipped"))
    install: InstallOutcome = field(default_factory=lambda: InstallOutcome("skipped"))
    docs_files: list[str] = field(default_factory=list)
    scaffold_files: list[str] = field(default_factory=list)


def run_uv_lock(project_dir: Path, *, timeout: int = 300) -> LockOutcome:
    """Run a real ``uv lock`` and report the outcome without raising."""
    uv_path = shutil.which("uv")
    if uv_path is None:
        return LockOutcome(
            "unavailable",
            "uv was not found on PATH, so uv.lock was not created. Install uv and run "
            "`uv lock` inside the project.",
        )
    try:
        completed = subprocess.run(
            [uv_path, "lock"],
            cwd=project_dir,
            env=_clean_subprocess_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return LockOutcome(
            "failed",
            f"`uv lock` timed out after {timeout} seconds. Run `uv lock` inside the project "
            "once network access is available.",
        )
    except OSError as exc:
        return LockOutcome(
            "failed",
            f"Could not run `uv lock`: {exc}. Run `uv lock` inside the project manually.",
        )
    lockfile = project_dir / "uv.lock"
    if completed.returncode == 0 and lockfile.is_file():
        return LockOutcome("created", "Resolved dependencies and wrote uv.lock with `uv lock`.")
    detail_lines = [
        line
        for line in ((completed.stderr or "") + "\n" + (completed.stdout or "")).splitlines()
        if line.strip()
    ]
    detail = " | ".join(detail_lines[-3:]) if detail_lines else f"exit code {completed.returncode}"
    return LockOutcome(
        "failed",
        f"`uv lock` failed ({detail}). The project was still generated; run `uv lock` inside "
        "the project after fixing the cause.",
    )


def _clean_subprocess_env() -> dict[str, str]:
    """Return a copy of the environment without an active parent VIRTUAL_ENV.

    Forces UTF-8 stdio so child CLIs (such as ``labb build`` emitting emoji)
    do not fail with ``UnicodeEncodeError`` on Windows legacy code pages.
    """
    env = dict(os.environ)
    env.pop("VIRTUAL_ENV", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _run_install_command(
    *,
    step: str,
    executable_name: str,
    args: list[str],
    display_cmd: str,
    project_dir: Path,
    timeout: int,
    missing_hint: str,
    success_message: str,
) -> InstallStepOutcome:
    exe_path = shutil.which(executable_name)
    if exe_path is None:
        return InstallStepOutcome(step, "unavailable", missing_hint)
    try:
        completed = subprocess.run(
            [exe_path, *args],
            cwd=project_dir,
            env=_clean_subprocess_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return InstallStepOutcome(
            step,
            "failed",
            f"`{display_cmd}` timed out after {timeout} seconds. Run `{display_cmd}` inside "
            "the project manually.",
        )
    except OSError as exc:
        return InstallStepOutcome(
            step,
            "failed",
            f"Could not run `{display_cmd}`: {exc}. Run `{display_cmd}` inside the project "
            "manually.",
        )
    if completed.returncode == 0:
        return InstallStepOutcome(step, "ok", success_message)
    detail_lines = [
        line
        for line in ((completed.stderr or "") + "\n" + (completed.stdout or "")).splitlines()
        if line.strip()
    ]
    detail = " | ".join(detail_lines[-3:]) if detail_lines else f"exit code {completed.returncode}"
    return InstallStepOutcome(
        step,
        "failed",
        f"`{display_cmd}` failed ({detail}). Run `{display_cmd}` inside the project after "
        "fixing the cause.",
    )


def run_post_install(project_dir: Path, *, timeout: int = 300) -> InstallOutcome:
    """Run ``uv sync``, ``npm install``, and ``uv run labb build`` in ``project_dir``.

    Never raises; each step reports its own outcome so partial environments
    (e.g. Python/uv available without Node.js) still succeed gracefully.
    """
    uv_step = _run_install_command(
        step="uv-sync",
        executable_name="uv",
        args=["sync"],
        display_cmd="uv sync",
        project_dir=project_dir,
        timeout=timeout,
        missing_hint=(
            "uv was not found on PATH, so Python dependencies were not installed. "
            "Install uv and run `uv sync` inside the project."
        ),
        success_message="Installed Python environment and dependencies with `uv sync`.",
    )

    if (project_dir / "pyproject.toml").is_file() and not (project_dir / "package.json").is_file():
        overall = "completed" if uv_step.status == "ok" else "failed"
        return InstallOutcome(status=overall, steps=(uv_step,))

    npm_step = _run_install_command(
        step="npm-install",
        executable_name="npm",
        args=["install"],
        display_cmd="npm install",
        project_dir=project_dir,
        timeout=timeout,
        missing_hint=(
            "npm was not found on PATH, so node_modules was not installed. "
            "The prebuilt stylesheet still works; install Node.js 20+ and run "
            "`npm install` when you want to rebuild CSS."
        ),
        success_message="Installed Tailwind CSS and daisyUI into node_modules with `npm install`.",
    )

    if uv_step.status == "ok" and npm_step.status == "ok":
        labb_step = _run_install_command(
            step="labb-build",
            executable_name="uv",
            args=["run", "labb", "build"],
            display_cmd="uv run labb build",
            project_dir=project_dir,
            timeout=timeout,
            missing_hint="uv was not found on PATH, so `uv run labb build` was skipped.",
            success_message="Built labb/Tailwind stylesheet with `uv run labb build`.",
        )
    else:
        labb_step = InstallStepOutcome(
            "labb-build",
            "skipped",
            "Skipped `uv run labb build` because `uv sync` and `npm install` must both succeed "
            "first. Prebuilt static/css/output.css is already in place.",
        )

    steps = (uv_step, npm_step, labb_step)
    ok_count = sum(1 for s in steps if s.status == "ok")
    if ok_count == len(steps):
        status = "completed"
    elif ok_count > 0:
        status = "partial"
    else:
        status = "failed"
    return InstallOutcome(status=status, steps=steps)


def _stage_relative_files(staging: Path) -> list[str]:
    rels: list[str] = []
    for path in staging.rglob("*"):
        if path.is_file():
            rels.append(path.relative_to(staging).as_posix())
    return sorted(rels)


def _check_destination(parent: Path, dest: Path) -> tuple[bool, list[str]]:
    """Return (exists, entry names) for a validated destination."""
    if dest.is_symlink():
        raise GenerationError(
            f"Refusing to use symbolic link as destination: {dest}",
            hint="Choose a new project directory that is not a symbolic link.",
        )
    if dest.exists():
        if not dest.is_dir():
            raise GenerationError(
                f"Destination exists and is not a directory: {dest}",
                hint="Choose a different project name or --output-dir.",
            )
        try:
            entries = sorted(entry.name for entry in dest.iterdir())
        except OSError as exc:
            raise GenerationError(
                f"Could not inspect destination directory {dest}: {exc}",
                hint="Check directory permissions and retry.",
            ) from exc
        return True, entries
    return False, []


def _preflight_force_commit(staging: Path, dest: Path) -> tuple[list[str], list[str], list[str]]:
    """Check path conflicts for a force commit.

    Returns ``(differing, identical, preserved_docs)`` relative file paths.
    Existing documentation files are never replaced (they may contain
    user-maintained Markdown); if they differ from the staged content they are
    returned in ``preserved_docs``. Raises :class:`CollisionError` for
    structural conflicts (file vs directory, symlinks) before any write
    happens.
    """
    differing: list[str] = []
    identical: list[str] = []
    preserved_docs: list[str] = []
    for rel in _stage_relative_files(staging):
        if rel.startswith(".lazy-lanzy-backup-"):
            continue
        target = dest / rel
        parts = Path(rel).parts
        current = dest
        for part in parts[:-1]:
            current = current / part
            if current.is_symlink():
                raise CollisionError(
                    f"Destination contains a symbolic link in the path of '{rel}': {current}",
                    hint="Remove or rename the symbolic link, or choose a different destination.",
                )
            if current.exists() and not current.is_dir():
                raise CollisionError(
                    f"Cannot create '{rel}': '{current.relative_to(dest).as_posix()}' exists "
                    "as a file, not a directory.",
                    hint="Move the conflicting file or choose a different destination.",
                )
        if target.is_symlink():
            raise CollisionError(
                f"Refusing to overwrite symbolic link: {target}",
                hint="Remove the symbolic link or choose a different destination.",
            )
        if target.exists():
            if target.is_dir():
                raise CollisionError(
                    f"Cannot place file '{rel}': destination path exists as a directory.",
                    hint="Move the conflicting directory or choose a different destination.",
                )
            staged_bytes = (staging / rel).read_bytes()
            try:
                existing_bytes = target.read_bytes()
            except OSError as exc:
                raise GenerationError(
                    f"Could not read existing file {target}: {exc}",
                    hint="Check file permissions and retry.",
                ) from exc
            if staged_bytes == existing_bytes:
                identical.append(rel)
            elif rel in DOCUMENTATION_PATHS:
                # Never replace existing Markdown on --force: refresh managed
                # blocks with `lazy-lanzy docs`, which preserves user blocks.
                preserved_docs.append(rel)
            else:
                differing.append(rel)
    return sorted(differing), sorted(identical), sorted(preserved_docs)


def _commit_force(
    staging: Path,
    dest: Path,
    differing: list[str],
    identical: list[str],
    staging_files: list[str],
    preserved_docs: list[str] | None = None,
) -> None:
    """Write staged files into an existing destination without deleting anything."""
    preserved = set(preserved_docs or ())
    backup_root = staging / "__backup__"
    backups: dict[str, Path] = {}
    for rel in differing:
        backup = backup_root / rel
        try:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest / rel, backup)
        except OSError as exc:
            raise GenerationError(
                f"Could not back up existing file '{rel}' before overwriting: {exc}",
                hint="No files were changed. Check file permissions and retry.",
            ) from exc
        backups[rel] = backup

    created_files: list[str] = []
    replaced_files: list[str] = []
    try:
        for rel in staging_files:
            if rel in identical or rel in preserved:
                continue
            source = staging / rel
            target = dest / rel
            existed = target.exists()
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
            )
            temp_path = Path(temp_name)
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(source.read_bytes())
                os.replace(temp_path, target)
            except BaseException:
                temp_path.unlink(missing_ok=True)
                raise
            if existed:
                replaced_files.append(rel)
            else:
                created_files.append(rel)
    except BaseException as exc:
        # Roll back what this commit changed; extra files were never touched.
        for rel in replaced_files:
            backup = backups.get(rel)
            if backup is not None:
                try:
                    target = dest / rel
                    shutil.copy2(backup, target)
                except OSError:
                    pass
        for rel in created_files:
            try:
                (dest / rel).unlink(missing_ok=True)
            except OSError:
                pass
        if isinstance(exc, OSError):
            raise GenerationError(
                f"Failed while writing generated files to {dest}: {exc}",
                hint="No new files were left behind; fix the permission or disk issue and retry.",
            ) from exc
        raise


def check_destination(options):
    """Check project-level collisions without making the destination."""
    parent = Path(options.output_dir).expanduser().resolve()
    if parent.exists() and not parent.is_dir():
        raise GenerationError(f"Output directory is not a directory: {parent}")
    dest = parent / options.project.slug
    dest_exists, dest_entries = _check_destination(parent, dest)
    if dest_entries and (options.setup.modules or options.setup.pages):
        raise CollisionError(
            "Use a new project directory for initial modules and pages. For an existing app use lazy-lanzy add."
        )
    if dest_exists and dest_entries and not options.force:
        preview = ", ".join(dest_entries[:5])
        more = f" (+{len(dest_entries) - 5} more)" if len(dest_entries) > 5 else ""
        raise CollisionError(
            f"Destination already exists and is not empty: {dest}",
            hint=(
                "Nothing was changed. Choose a different project name or --output-dir. "
                "To overwrite only the generated files that differ (extra files, existing "
                "Markdown documentation, and .env are preserved, nothing is deleted), "
                f"re-run with --force. Existing entries: {preview}{more}."
            ),
        )

    return dest_exists, dest_entries


def generate_project(
    options: config.InitOptions,
    *,
    confirm_overwrite: Callable[[list[str]], bool] | None = None,
) -> GenerationResult:
    """Render the project into a staging directory, then commit it safely."""
    spec = registry.get(options.template_id)
    if options.standalone_auth and (
        options.dashboard or options.template_id != config.DEFAULT_TEMPLATE
    ):
        raise GenerationError("Standalone sign-in requires a clean django-labb starter.")
    if options.python_version not in spec.python_versions:
        raise GenerationError(
            f"Template {spec.id} does not support Python {options.python_version}.",
            hint=f"Supported versions: {', '.join(spec.python_versions)}.",
        )
    if options.database not in spec.databases:
        raise GenerationError(
            f"Template {spec.id} does not support database {options.database!r}.",
            hint=f"Supported databases: {', '.join(spec.databases)}.",
        )

    output_dir = Path(options.output_dir)
    if output_dir.exists() and not output_dir.is_dir():
        raise GenerationError(
            f"Output directory is not a directory: {output_dir}",
            hint="Pass --output-dir with a directory path.",
        )
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        parent = output_dir.resolve()
    except OSError as exc:
        raise GenerationError(
            f"Could not create output directory {output_dir}: {exc}",
            hint="Check the path and your write permissions, then retry.",
        ) from exc

    dest = parent / options.project.slug
    if dest.parent != parent:  # defensive: validated names never contain separators
        raise GenerationError(
            "Refusing to write outside the selected output directory.",
            hint="Use letters, digits, '-' or '_' in the project name.",
        )

    dest_exists, dest_entries = check_destination(options)

    staging: Path | None = None
    try:
        try:
            staging = Path(tempfile.mkdtemp(prefix=".lazy-lanzy-stage-", dir=parent))
        except OSError as exc:
            raise GenerationError(
                f"Could not create a staging directory in {parent}: {exc}",
                hint="Check write permission and free disk space for the output directory, then retry.",
            ) from exc
        scaffold_files = _render_scaffold(staging, options, spec)
        if options.setup.pages:
            import json
            import re

            from .widget_schema import SLUG, validate

            for name, page in options.setup.pages.items():
                if not re.fullmatch(SLUG, name):
                    raise GenerationError("Invalid page name.")
                validate(page, {key for key, _, _ in options.setup.modules})
                rel = f"config/pages/{name}.json"
                (staging / rel).write_text(
                    json.dumps(page, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf8",
                    newline="\n",
                )
                if rel not in scaffold_files:
                    scaffold_files.append(rel)

        # Lock before writing docs so the generated Markdown reflects the real
        # presence (or absence) of uv.lock.
        lock_outcome = LockOutcome("skipped")
        if options.lock:
            lock_outcome = run_uv_lock(staging)

        doc_files = _write_documentation(staging, options, spec, scaffold_files)

        result = GenerationResult(
            destination=dest,
            lock=lock_outcome,
            docs_files=doc_files,
            scaffold_files=scaffold_files,
        )

        if not dest_exists:
            try:
                os.replace(staging, dest)
            except OSError as exc:
                raise GenerationError(
                    f"Could not move generated project into place at {dest}: {exc}",
                    hint="Check that the destination is writable and no other process is using it.",
                ) from exc
            staging = None  # moved; nothing to clean up
            result.created_files = sorted(_stage_relative_files(dest))
            if options.install:
                result.install = run_post_install(dest)
            return result

        if not dest_entries:
            try:
                dest.rmdir()
            except OSError as exc:
                raise GenerationError(
                    f"Could not prepare empty destination {dest}: {exc}",
                    hint="The destination changed while generating; retry with a fresh directory.",
                ) from exc
            try:
                os.replace(staging, dest)
            except OSError as exc:
                try:
                    dest.mkdir(exist_ok=True)
                except OSError:
                    pass
                raise GenerationError(
                    f"Could not move generated project into empty destination {dest}: {exc}",
                    hint="Check that the destination is writable and no other process is using it.",
                ) from exc
            staging = None
            result.created_files = sorted(_stage_relative_files(dest))
            if options.install:
                result.install = run_post_install(dest)
            return result

        # Reinitialization would silently unregister existing modules.
        crud_registry = dest / "config/crud.json"
        if crud_registry.is_file() and crud_registry.read_bytes().strip() != b"{}":
            raise CollisionError(
                "Existing CRUD registry would be overwritten. Use add crud or a fresh destination."
            )
        # Destination is a non-empty directory and --force was requested.
        differing, identical, preserved_docs = _preflight_force_commit(staging, dest)
        if differing and confirm_overwrite is not None and not confirm_overwrite(differing):
            raise GenerationError(
                "Aborted: no files were changed.",
                hint="Re-run with --force and answer yes, or choose a different destination.",
            )
        staging_files = [
            rel for rel in _stage_relative_files(staging) if not rel.startswith("__backup__/")
        ]
        _commit_force(staging, dest, differing, identical, staging_files, preserved_docs)
        created = sorted(set(staging_files) - set(differing) - set(identical) - set(preserved_docs))
        result.created_files = created
        result.overwritten_files = differing
        result.unchanged_files = identical
        result.preserved_doc_files = preserved_docs
        result.preserved_existing_files = True
        if options.install:
            result.install = run_post_install(dest)
        return result
    finally:
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
