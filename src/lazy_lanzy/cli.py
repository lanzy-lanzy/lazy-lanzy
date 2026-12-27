"""Command-line interface for Lazy-Lanzy.

Commands:

* ``init`` creates a runnable project from a registered, available template.
* ``check`` validates a generated project without modifying it.
* ``docs`` refreshes generated documentation blocks while preserving
  user-maintained blocks.
* ``templates`` lists available templates and the honest roadmap.

Every expected failure is raised as a :class:`~lazy_lanzy.errors.LazyLanzyError`
and rendered here as a clear message, optional hint, and stable exit code.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, NoReturn, TypeVar

import typer
from rich.columns import Columns
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from lazy_lanzy import __version__, config
from lazy_lanzy.crud import add_crud
from lazy_lanzy.docs_generator import (
    STATUS_CONFLICT,
    STATUS_CREATE,
    STATUS_SKIP,
    STATUS_UNCHANGED,
    STATUS_UPDATE,
    DocPlanEntry,
    DocsPlan,
    apply_docs_plan,
    plan_project_docs,
)
from lazy_lanzy.errors import LazyLanzyError, UsageError
from lazy_lanzy.generator import GenerationResult, generate_project
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.registry import TemplateSpec, registry
from lazy_lanzy.upgrade import plan_upgrade
from lazy_lanzy.validator import CheckReport, check_project

console = Console()

app = typer.Typer(
    name="lazy-lanzy",
    help=(
        "AI-first project foundation generator: runnable starter projects plus "
        "documentation coding agents can trust."
    ),
    no_args_is_help=True,
    add_completion=True,
    rich_markup_mode="rich",
)

add = typer.Typer(help="Extend a generated dashboard.", no_args_is_help=True)
app.add_typer(add, name="add")


@add.command("crud")
def crud(
    module: Annotated[str, typer.Argument(help="Module name, such as products.")],
    path: Annotated[Path | None, typer.Option("--path", help="Generated project root.")] = None,
    model: Annotated[str | None, typer.Option("--model", help="Singular model class name.")] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Preview without writing files.")
    ] = False,
) -> None:
    """Generate a permission-aware Django CRUD module and register its dashboard pages."""
    try:
        files = add_crud(_require_project_root(path), module, model, dry_run)
    except LazyLanzyError as exc:
        _print_error(exc)
        raise typer.Exit(code=exc.exit_code) from exc
    except (OSError, UnicodeError) as exc:
        typer.echo(f"Cannot update project: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo("\n".join(files))
    if dry_run:
        typer.echo("Preview only. No files written.")
    else:
        typer.echo("Run uv run python manage.py migrate and restart the server.")
        typer.echo(
            "Grant model permissions in Django admin. Refresh guidance with lazy-lanzy docs."
        )


@app.command()
def upgrade(
    path: Annotated[Path | None, typer.Option("--path")] = None,
    check: bool = False,
    dry_run: bool = False,
    diff: bool = False,
    guide: bool = False,
    apply: bool = False,
    keep: Annotated[
        list[str] | None, typer.Option("--keep", help="Preserve a manually reconciled file.")
    ] = None,
) -> None:
    """Preview a 0.5.0, 0.6.0, or 0.6.1 upgrade. Use --apply for all-or-nothing updates."""
    try:
        if (apply or guide) and (dry_run or check or diff or (apply and guide)):
            raise UsageError("Run preview, guide and apply separately.")
        root = _require_project_root(path)
        plan = plan_upgrade(root, keep or ())
        typer.echo(plan.describe(diff))
        if guide:
            with (root / "UPGRADE_GUIDE.md").open("x", encoding="utf8") as stream:
                stream.write(plan.guide())
            return
        if plan.conflicts:
            raise UsageError("No changes applied. Use --guide for migration guidance.")
        if apply:
            plan.apply()
            typer.echo("Upgrade complete. Review migrations before running manage.py migrate.")
    except (LazyLanzyError, OSError, UnicodeError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc


T = TypeVar("T")


# ---------------------------------------------------------------------------
# Shared output and error helpers
# ---------------------------------------------------------------------------


def _print_error(exc: LazyLanzyError) -> None:
    console.print()
    console.print(f"[red bold]Error:[/red bold] {escape(exc.message)}")
    if exc.hint:
        console.print(f"[dim]Hint: {escape(exc.hint)}[/dim]")


def _abort() -> NoReturn:
    console.print("\n[yellow]Aborted. No incomplete project was committed.[/yellow]")
    raise typer.Exit(code=130)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"lazy-lanzy {__version__}")
        raise typer.Exit()


def _stdin_is_tty() -> bool:
    """Return True when interactive prompting is possible."""
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError):
        return False


def _display_path(path: Path) -> str:
    """Show a path relative to the current directory when possible."""
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix() or "."
    except (OSError, ValueError):
        return str(path.resolve())


def _cd_command(path_text: str) -> str:
    if any(char.isspace() for char in path_text):
        return f'cd "{path_text}"'
    return f"cd {path_text}"


def _require_project_root(chosen: Path | None) -> Path:
    raw = chosen if chosen is not None else Path(".")
    root = raw.expanduser()
    if not root.exists():
        raise UsageError(
            f"Project directory does not exist: {raw}",
            hint="Pass the directory that contains .lazy-lanzy.json, or run from the project root.",
        )
    if not root.is_dir():
        raise UsageError(
            f"Project path is not a directory: {raw}",
            hint="Pass the directory that contains .lazy-lanzy.json, or run from the project root.",
        )
    return root.resolve()


def _resolve_path_arguments(path_arg: Path | None, path_option: Path | None) -> Path | None:
    if path_arg is not None and path_option is not None:
        raise UsageError(
            "Pass the project directory either as PATH or with --path, not both.",
            hint="Example: lazy-lanzy check --path ./my-project",
        )
    return path_option if path_option is not None else path_arg


def _print_path_columns(paths: list[str]) -> None:
    if paths:
        console.print(
            Columns(
                [Text(item, style="dim") for item in paths],
                padding=(0, 2),
                expand=False,
            )
        )


# ---------------------------------------------------------------------------
# Interactive prompts
# ---------------------------------------------------------------------------


def _prompt_until_valid(
    label: str,
    default: str | None,
    validator: Callable[[str], T],
) -> T:
    while True:
        if default is not None:
            raw = str(typer.prompt(label, default=default))
        else:
            raw = str(typer.prompt(label))
        try:
            return validator(raw)
        except LazyLanzyError as exc:
            console.print(f"[red]Invalid value:[/red] {escape(exc.message)}")
            if exc.hint:
                console.print(f"[dim]{escape(exc.hint)}[/dim]")


def _prompt_text(label: str, default: str) -> str:
    value = str(typer.prompt(label, default=default)).strip()
    return value or default


def _validate_python_for_template(value: str, spec: TemplateSpec) -> str:
    version = config.validate_python_version(value)
    supported = spec.python_versions or config.SUPPORTED_PYTHON_VERSIONS
    if version not in supported:
        raise UsageError(
            f"Template {spec.id} does not support Python {version}. "
            f"Supported versions: {', '.join(supported)}.",
            hint=f"Choose one of: {', '.join(supported)}.",
        )
    return version


def _validate_database_for_template(value: str, spec: TemplateSpec) -> str:
    database = config.validate_database(value)
    supported = spec.databases or config.SUPPORTED_DATABASES
    if database not in supported:
        raise UsageError(
            f"Template {spec.id} does not support database {database!r}. "
            f"Supported databases: {', '.join(supported)}.",
            hint=f"Choose one of: {', '.join(supported)}.",
        )
    return database


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------


def _print_generation_plan(options: config.InitOptions, spec: TemplateSpec) -> None:
    destination = (Path(options.output_dir).expanduser() / options.project.slug).resolve()
    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold cyan", no_wrap=True)
    table.add_column()
    table.add_row("Project", f"{escape(options.project.title)} ({escape(options.project.slug)})")
    table.add_row("Template", f"{escape(spec.id)} (version {escape(spec.version)})")
    table.add_row("Python", escape(options.python_version))
    table.add_row(
        "Database", "SQLite" if options.database == "sqlite" else escape(options.database)
    )
    table.add_row(
        "Layout",
        f"Sidebar dashboard ({options.dashboard_theme}, live switcher, sign-in required)"
        if options.dashboard
        else "Clean starter",
    )
    table.add_row("AI documentation", "enabled" if options.ai_docs else "disabled")
    table.add_row("Tests and lint", "enabled" if options.tests_enabled else "disabled")
    table.add_row("Destination", escape(_display_path(destination)))
    table.add_row(
        "uv.lock",
        "run `uv lock` (requires network)"
        if options.lock
        else "not created (pass --lock to enable)",
    )
    table.add_row(
        "Install setup",
        "uv sync + npm install + uv run labb build (requires network)"
        if options.install
        else "skipped (pass --install to install Python & Node dependencies)",
    )
    if options.force:
        table.add_row(
            "Force overwrite",
            "enabled (only differing generated files are replaced; existing Markdown "
            "documentation and unrelated files are preserved; nothing is deleted)",
        )
    console.print(Panel(table, title="Generation plan", border_style="cyan"))


def _print_replaced_and_preserved(result: GenerationResult) -> None:
    generated = set(result.scaffold_files) | set(result.docs_files) | {config.MANIFEST_FILENAME}
    if result.lock.status == "created" or result.install.step_succeeded("uv-sync"):
        generated.add("uv.lock")
    if result.install.step_succeeded("npm-install"):
        generated.add("package-lock.json")
    ignored_roots = {".venv", "node_modules", ".labb"}
    extras: list[str] = []
    if result.destination.is_dir():
        for path in result.destination.rglob("*"):
            if path.is_file():
                rel_parts = path.relative_to(result.destination).parts
                if rel_parts and rel_parts[0] in ignored_roots:
                    continue
                rel = "/".join(rel_parts)
                if rel not in generated:
                    extras.append(rel)
    extras.sort()

    if result.overwritten_files:
        console.print()
        console.print(
            f"[yellow bold]Replaced ({len(result.overwritten_files)}):[/yellow bold] "
            "existing generated files that differed from this release"
        )
        _print_path_columns(result.overwritten_files)
    if result.preserved_doc_files:
        console.print(
            f"[green]Preserved documentation ({len(result.preserved_doc_files)}):[/green] "
            "existing Markdown files (including user notes) were not replaced; run "
            "`lazy-lanzy docs` to refresh their managed blocks"
        )
        _print_path_columns(result.preserved_doc_files)
    if result.unchanged_files:
        console.print(
            f"[dim]Already current ({len(result.unchanged_files)}):[/dim] "
            "generated files that already matched"
        )
    if extras:
        console.print(
            f"[green]Preserved ({len(extras)}):[/green] existing files not owned by the generator"
        )
        _print_path_columns(extras)


def _print_lock_outcome(result: GenerationResult) -> None:
    outcome = result.lock
    if outcome.status == "created":
        console.print(f"[green]uv.lock:[/green] {escape(outcome.message)}")
    elif outcome.status == "skipped":
        console.print(
            "[dim]uv.lock: not created. Re-run init with --lock (or run `uv lock` "
            "inside the project) to resolve dependencies with uv.[/dim]"
        )
    else:
        console.print()
        console.print(
            Panel(
                Text(outcome.message),
                title="uv.lock was not created",
                border_style="yellow",
            )
        )
        console.print(
            "[yellow]Next:[/yellow] run `uv lock` inside the project once uv and "
            "network access are available."
        )


def _print_install_outcome(result: GenerationResult) -> None:
    outcome = result.install
    if outcome.status == "skipped":
        return
    console.print()
    for step in outcome.steps:
        if step.status == "ok":
            console.print(f"[green]{escape(step.step)}:[/green] {escape(step.message)}")
        elif step.status == "skipped":
            console.print(f"[dim]{escape(step.step)}: {escape(step.message)}[/dim]")
        else:
            console.print(f"[yellow]{escape(step.step)}:[/yellow] {escape(step.message)}")


def _print_next_steps(options: config.InitOptions, result: GenerationResult) -> None:
    destination = (Path(options.output_dir).expanduser() / options.project.slug).resolve()
    displayed = _display_path(destination)
    uv_synced = result.install.step_succeeded("uv-sync")
    npm_installed = result.install.step_succeeded("npm-install")
    labb_built = result.install.step_succeeded("labb-build")

    lines = ["[bold]Next steps:[/bold]"]
    if displayed != ".":
        lines.append(f"  {escape(_cd_command(displayed))}")
    if not uv_synced:
        lines.append("  uv sync")
    lines.extend(
        [
            "  uv run python manage.py migrate",
            "  uv run python manage.py createsuperuser",
            "  uv run python manage.py runserver",
            "",
        ]
    )
    if npm_installed and labb_built:
        lines.append(
            "[dim]Python & Node dependencies and CSS are ready. Run `uv run labb dev` to "
            "watch templates and rebuild CSS, or `uv run labb build` for a minified build. "
            "Validate later with: lazy-lanzy check[/dim]"
        )
    elif npm_installed:
        lines.append(
            "[dim]node_modules is installed. Run `uv run labb build` (minified) or "
            "`uv run labb dev` (watch mode) to rebuild CSS. "
            "Validate later with: lazy-lanzy check[/dim]"
        )
    else:
        lines.append(
            "[dim]Styles are prebuilt. After changing templates or CSS sources: "
            "npm install && uv run labb build (or uv run labb dev). "
            "Validate later with: lazy-lanzy check[/dim]"
        )
    console.print()
    console.print(Panel("\n".join(lines), border_style="green", title="Project ready"))


def _run_init(
    *,
    project_name: str | None,
    output_dir: Path | None,
    template: str | None,
    python_version: str | None,
    database: str | None,
    dashboard: bool | None,
    dashboard_theme: str | None,
    ai_docs: bool | None,
    tests_enabled: bool | None,
    yes: bool,
    force: bool,
    lock: bool,
    install: bool | None,
) -> None:
    interactive = not yes
    if interactive and not _stdin_is_tty():
        raise UsageError(
            "Interactive prompts need a terminal, but stdin is not interactive.",
            hint=(
                "Re-run with --yes and pass options as flags, for example: "
                "lazy-lanzy init my-project --yes"
            ),
        )

    console.print(f"[bold cyan]Lazy-Lanzy[/bold cyan] {__version__} | AI-Ready Project Generator")

    if project_name is None:
        if not interactive:
            raise UsageError(
                "A project name is required when --yes is used.",
                hint="Example: lazy-lanzy init my-project --yes",
            )
        project = _prompt_until_valid("Project name", None, config.validate_project_name)
    else:
        project = config.validate_project_name(project_name)

    if template is None:
        if interactive:
            spec = _prompt_until_valid(
                "Template",
                config.DEFAULT_TEMPLATE,
                lambda value: registry.get(value),
            )
        else:
            spec = registry.get(config.DEFAULT_TEMPLATE)
    else:
        spec = registry.get(template)

    if output_dir is None:
        if interactive:
            raw_output = _prompt_text("Destination directory", ".")
            output_path = Path(raw_output).expanduser()
        else:
            output_path = Path(".")
    else:
        output_path = Path(output_dir).expanduser()

    if python_version is None:
        if interactive:
            resolved_python = _prompt_until_valid(
                "Python version",
                spec.default_python,
                lambda value: _validate_python_for_template(value, spec),
            )
        else:
            resolved_python = _validate_python_for_template(spec.default_python, spec)
    else:
        resolved_python = _validate_python_for_template(python_version, spec)

    if database is None:
        if interactive:
            resolved_database = _prompt_until_valid(
                "Database",
                spec.default_database,
                lambda value: _validate_database_for_template(value, spec),
            )
        else:
            resolved_database = _validate_database_for_template(spec.default_database, spec)
    else:
        resolved_database = _validate_database_for_template(database, spec)

    if dashboard_theme is not None:
        if dashboard is False:
            raise UsageError("--dashboard-theme cannot be combined with --no-dashboard.")
        dashboard = True
        dashboard_theme = config.validate_dashboard_theme(dashboard_theme)
    if dashboard is None:
        dashboard = (
            typer.confirm("Include a sidebar dashboard?", default=config.DEFAULT_DASHBOARD)
            if interactive
            else config.DEFAULT_DASHBOARD
        )
    if dashboard and interactive and dashboard_theme is None:
        dashboard_theme = _prompt_until_valid(
            "Dashboard style (minimalist, glass, neumorphic [experimental])",
            config.DEFAULT_DASHBOARD_THEME,
            config.validate_dashboard_theme,
        )

    if ai_docs is None:
        resolved_ai_docs = (
            typer.confirm("Generate AI documentation?", default=config.DEFAULT_AI_DOCS)
            if interactive
            else config.DEFAULT_AI_DOCS
        )
    else:
        resolved_ai_docs = ai_docs

    if tests_enabled is None:
        resolved_tests = (
            typer.confirm("Generate tests and lint configuration?", default=config.DEFAULT_TESTS)
            if interactive
            else config.DEFAULT_TESTS
        )
    else:
        resolved_tests = tests_enabled

    if install is None:
        resolved_install = (
            typer.confirm(
                "Install dependencies now (uv sync, npm install, labb build)?",
                default=True,
            )
            if interactive
            else False
        )
    else:
        resolved_install = install

    options = config.InitOptions(
        project=project,
        template_id=spec.id,
        python_version=resolved_python,
        database=resolved_database,
        dashboard=dashboard,
        dashboard_theme=dashboard_theme or config.DEFAULT_DASHBOARD_THEME,
        ai_docs=bool(resolved_ai_docs),
        tests_enabled=bool(resolved_tests),
        output_dir=output_path,
        force=force,
        lock=lock,
        install=bool(resolved_install),
    )

    _print_generation_plan(options, spec)
    console.print("[cyan]Generating project in a staging directory...[/cyan]")

    def confirm_overwrite(differing: list[str]) -> bool:
        if yes:
            return True
        console.print()
        console.print(
            Panel(
                "The destination already exists. Only these generated files differ from "
                "the new project and would be replaced:",
                title="Confirm --force overwrite",
                border_style="yellow",
            )
        )
        _print_path_columns(differing)
        console.print(
            "[dim]No files are deleted. Generated files that already match stay "
            "unchanged, existing Markdown documentation is preserved so user notes "
            "are never lost (refresh managed blocks with `lazy-lanzy docs`), and "
            "all other files, including .env, are preserved.[/dim]"
        )
        return bool(typer.confirm("Replace the files listed above?", default=False))

    result = generate_project(options, confirm_overwrite=confirm_overwrite)

    destination = _display_path(result.destination)
    console.print()
    console.print(
        f"[green bold]Success:[/green bold] generated [bold]{escape(project.title)}[/bold] "
        f"at {escape(destination)}"
    )
    console.print(
        f"Files created: {len(result.created_files)} | replaced: "
        f"{len(result.overwritten_files)} | already current: {len(result.unchanged_files)} "
        f"| scaffold: {len(result.scaffold_files)} | documentation: {len(result.docs_files)}"
    )
    _print_replaced_and_preserved(result)
    _print_lock_outcome(result)
    _print_install_outcome(result)
    _print_next_steps(options, result)


@app.command()
def init(
    project_name: Annotated[
        str | None,
        typer.Argument(help="Project name: letters, digits, '-' or '_', starting with a letter."),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-o",
            help="Directory that will contain the new project folder (default: current directory).",
        ),
    ] = None,
    template: Annotated[
        str | None,
        typer.Option(
            "--template",
            "-t",
            help=f"Template preset ID (default: {config.DEFAULT_TEMPLATE}).",
        ),
    ] = None,
    python_version: Annotated[
        str | None,
        typer.Option(
            "--python-version",
            help=(
                f"Python version (default: {config.DEFAULT_PYTHON_VERSION}); supported: "
                f"{', '.join(config.SUPPORTED_PYTHON_VERSIONS)}."
            ),
        ),
    ] = None,
    database: Annotated[
        str | None,
        typer.Option(
            "--database",
            help="Database backend (sqlite only).",
        ),
    ] = None,
    dashboard: Annotated[
        bool | None,
        typer.Option(
            "--dashboard/--no-dashboard",
            help="Include a sidebar dashboard with authentication and roles (off by default).",
        ),
    ] = None,
    dashboard_theme: Annotated[
        str | None,
        typer.Option(
            "--dashboard-theme",
            help="Enable dashboard with minimalist (default), glass or experimental neumorphic style.",
        ),
    ] = None,
    ai_docs: Annotated[
        bool | None,
        typer.Option(
            "--docs/--no-docs",
            help="Generate AI-facing documentation (default: enabled).",
        ),
    ] = None,
    tests_enabled: Annotated[
        bool | None,
        typer.Option(
            "--tests/--no-tests",
            help="Generate tests and lint configuration (default: enabled).",
        ),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Accept defaults and run non-interactively (never prompt).",
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option(
            "--force",
            "-f",
            help=(
                "For a non-empty destination, replace only generated files that differ; "
                "never deletes other files. Existing Markdown, user notes, and .env are preserved."
            ),
        ),
    ] = False,
    lock: Annotated[
        bool,
        typer.Option(
            "--lock",
            help="Run `uv lock` to create a real uv.lock (requires uv and network access).",
        ),
    ] = False,
    install: Annotated[
        bool | None,
        typer.Option(
            "--install/--no-install",
            help=(
                "Run `uv sync`, `npm install`, and `uv run labb build` after generation "
                "(interactive default: yes; with --yes: off unless --install is passed)."
            ),
        ),
    ] = None,
) -> None:
    """Create a runnable project from a template.

    Interactive by default; use --yes with flags for noninteractive runs.
    Existing non-empty destinations are never changed unless --force is given,
    and even then only differing generated files are replaced.
    """
    try:
        _run_init(
            project_name=project_name,
            output_dir=output_dir,
            template=template,
            python_version=python_version,
            database=database,
            dashboard=dashboard,
            dashboard_theme=dashboard_theme,
            ai_docs=ai_docs,
            tests_enabled=tests_enabled,
            yes=yes,
            force=force,
            lock=lock,
            install=install,
        )
    except (typer.Abort, KeyboardInterrupt, EOFError):
        _abort()
    except LazyLanzyError as exc:
        _print_error(exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------


def _print_check_report(report: CheckReport) -> None:
    header = Table.grid(padding=(0, 2))
    header.add_column(style="bold cyan", no_wrap=True)
    header.add_column()
    header.add_row(
        "Project",
        f"{escape(report.manifest.project_title)} ({escape(report.manifest.project_name)})",
    )
    header.add_row(
        "Template",
        f"{escape(report.manifest.template_id)} {escape(report.manifest.template_version)}",
    )
    header.add_row("Path", escape(_display_path(report.root)))
    console.print(Panel(header, title="Lazy-Lanzy check", border_style="cyan"))

    if report.errors:
        console.print(f"[red bold]Errors ({len(report.errors)})[/red bold]")
        for item in report.errors:
            console.print(f"  [red]x[/red] [bold]{escape(item.title)}[/bold]")
            if item.detail:
                console.print(f"    {escape(item.detail)}")
            if item.hint:
                console.print(f"    [dim]Hint: {escape(item.hint)}[/dim]")
        console.print()

    if report.warnings:
        label = "Warnings (strict mode treats these as failures)" if report.strict else "Warnings"
        console.print(f"[yellow bold]{label} ({len(report.warnings)})[/yellow bold]")
        for item in report.warnings:
            console.print(f"  [yellow]![/yellow] [bold]{escape(item.title)}[/bold]")
            if item.detail:
                console.print(f"    {escape(item.detail)}")
            if item.hint:
                console.print(f"    [dim]Hint: {escape(item.hint)}[/dim]")
        console.print()

    passed = len(report.passed_items)
    if passed:
        console.print(f"[green]Checks passed: {passed}[/green]")

    summary = f"passed: {passed} | warnings: {len(report.warnings)} | errors: {len(report.errors)}"
    if report.strict:
        summary += " | mode: strict"
    if report.ok:
        console.print(f"[green bold]PASS[/green bold] {summary}")
    else:
        console.print(f"[red bold]FAIL[/red bold] {summary}")


@app.command()
def check(
    path_arg: Annotated[
        Path | None,
        typer.Argument(
            metavar="[PATH]",
            help="Project directory (default: current directory).",
        ),
    ] = None,
    path: Annotated[
        Path | None,
        typer.Option("--path", "-p", help="Project directory (default: current directory)."),
    ] = None,
    strict: Annotated[
        bool,
        typer.Option("--strict", help="Treat warnings as failures."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Emit the report as JSON."),
    ] = False,
) -> None:
    """Validate a generated project without modifying anything.

    Checks the manifest, expected files, Django settings, labb/CSS artifacts,
    app configuration, and relative Markdown links. Exit code is 0 when the
    project passes (and has no warnings with --strict), 1 otherwise.
    """
    try:
        chosen = _resolve_path_arguments(path_arg, path)
        root = _require_project_root(chosen)
        manifest = load_manifest(root)
        report = check_project(root, manifest, strict=strict)
        if json_output:
            typer.echo(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        else:
            _print_check_report(report)
        raise typer.Exit(code=0 if report.ok else 1)
    except LazyLanzyError as exc:
        _print_error(exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# docs
# ---------------------------------------------------------------------------


def _print_doc_entries(plan: DocsPlan, *, preview: bool) -> None:
    create_label = "Would create" if preview else "Create"
    update_label = "Would update" if preview else "Update"
    pending = plan.pending
    if pending:
        console.print(
            f"[bold]Proposed changes[/bold] ({len(pending)} file(s))"
            if preview
            else f"[bold]Changes[/bold] ({len(pending)} file(s))"
        )
        for entry in pending:
            if entry.status == STATUS_CREATE:
                console.print(f"  [green]+ {create_label}[/green] {escape(entry.spec.path)}")
            else:
                console.print(
                    f"  [yellow]~ {update_label}[/yellow] {escape(entry.spec.path)} "
                    "[dim](managed block refresh)[/dim]"
                )
        console.print()

    if plan.skipped:
        console.print(f"[dim]Skipped ({len(plan.skipped)}) - not managed by lazy-lanzy[/dim]")
        for entry in plan.skipped:
            console.print(f"  [dim]- {escape(entry.spec.path)}: {escape(entry.message)}[/dim]")
        console.print()

    if plan.conflicts:
        console.print(f"[red bold]Conflicts ({len(plan.conflicts)}) - left untouched[/red bold]")
        for entry in plan.conflicts:
            console.print(f"  [red]x {escape(entry.spec.path)}: {escape(entry.message)}[/red]")
        console.print(
            "[dim]Fix the marker problem in each conflicting file manually, then "
            "re-run `lazy-lanzy docs`.[/dim]"
        )
        console.print()


def _print_diffs(entries: list[DocPlanEntry]) -> None:
    for entry in entries:
        diff_text = entry.unified_diff()
        if not diff_text:
            continue
        for line in diff_text.splitlines():
            if line.startswith(("--- ", "+++ ")):
                style = "bold"
            elif line.startswith("@@"):
                style = "cyan"
            elif line.startswith("+"):
                style = "green"
            elif line.startswith("-"):
                style = "red"
            else:
                style = ""
            console.print(Text(line, style=style), soft_wrap=True)
        console.print()


@app.command()
def docs(
    path_arg: Annotated[
        Path | None,
        typer.Argument(
            metavar="[PATH]",
            help="Project directory (default: current directory).",
        ),
    ] = None,
    path: Annotated[
        Path | None,
        typer.Option("--path", "-p", help="Project directory (default: current directory)."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview proposed changes without writing any files."),
    ] = False,
    diff: Annotated[
        bool,
        typer.Option("--diff", help="Preview proposed changes with unified diffs (no writes)."),
    ] = False,
) -> None:
    """Refresh generated documentation blocks safely.

    Only the block between the lazy-lanzy managed markers is regenerated. The
    user-maintained block, unmanaged files, and files with broken markers are
    never overwritten. Missing managed files are created with a placeholder
    user block. --dry-run and --diff never write files.
    """
    try:
        chosen = _resolve_path_arguments(path_arg, path)
        root = _require_project_root(chosen)
        manifest = load_manifest(root)
        preview = dry_run or diff
        plan = plan_project_docs(root, manifest)

        mode = "preview (no files written)" if preview else "apply"
        header = Table.grid(padding=(0, 2))
        header.add_column(style="bold cyan", no_wrap=True)
        header.add_column()
        header.add_row(
            "Project", f"{escape(manifest.project_title)} ({escape(manifest.project_name)})"
        )
        header.add_row("Path", escape(_display_path(root)))
        header.add_row("Mode", mode)
        console.print(Panel(header, title="Lazy-Lanzy docs", border_style="cyan"))

        _print_doc_entries(plan, preview=preview)

        if diff and plan.pending:
            console.print("[bold]Unified diff[/bold]")
            _print_diffs(plan.pending)

        written: list[DocPlanEntry] = []
        if not preview and plan.pending:
            written = apply_docs_plan(plan)

        create_count = sum(1 for entry in plan.entries if entry.status == STATUS_CREATE)
        update_count = sum(1 for entry in plan.entries if entry.status == STATUS_UPDATE)
        unchanged_count = sum(1 for entry in plan.entries if entry.status == STATUS_UNCHANGED)
        skip_count = sum(1 for entry in plan.entries if entry.status == STATUS_SKIP)
        conflict_count = sum(1 for entry in plan.entries if entry.status == STATUS_CONFLICT)
        counts = (
            f"{create_count} to create, {update_count} to update, "
            f"{unchanged_count} unchanged, {skip_count} skipped, {conflict_count} conflicts"
        )

        if preview:
            console.print(f"[cyan]Dry run:[/cyan] no files were written ({counts}).")
        elif written:
            written_creates = sum(1 for entry in written if entry.status == STATUS_CREATE)
            written_updates = sum(1 for entry in written if entry.status == STATUS_UPDATE)
            console.print(
                f"[green bold]Documentation refreshed:[/green bold] {written_creates} created, "
                f"{written_updates} updated, {unchanged_count} unchanged, {skip_count} skipped, "
                f"{conflict_count} conflicts."
            )
        else:
            console.print(f"[green bold]Documentation is up to date.[/green bold] ({counts}).")

        if conflict_count:
            console.print(
                f"[red]Action needed:[/red] {conflict_count} conflicting file(s) were left "
                "untouched; resolve them manually and re-run."
            )
            raise typer.Exit(code=1)
        raise typer.Exit(code=0)
    except LazyLanzyError as exc:
        _print_error(exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# templates
# ---------------------------------------------------------------------------


@app.command("templates")
def list_templates(
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Output available and roadmap templates as JSON."),
    ] = False,
) -> None:
    """List available templates and the clearly marked roadmap."""
    available = registry.available()
    planned = registry.planned()

    if json_output:
        payload = {
            "available": [
                {
                    "id": spec.id,
                    "title": spec.title,
                    "version": spec.version,
                    "description": spec.description,
                    "status": spec.status,
                    "python_versions": list(spec.python_versions),
                    "default_python": spec.default_python,
                    "databases": list(spec.databases),
                    "default_database": spec.default_database,
                    "post_generation_steps": [
                        {
                            "id": step.id,
                            "description": step.description,
                            "optional": step.optional,
                            "requires_network": step.requires_network,
                        }
                        for step in spec.post_generation_steps
                    ],
                    "tags": list(spec.tags),
                }
                for spec in available
            ],
            "planned": [
                {
                    "id": spec.id,
                    "title": spec.title,
                    "status": spec.status,
                    "roadmap": spec.roadmap,
                }
                for spec in planned
            ],
        }
        typer.echo(json.dumps(payload, indent=2))
        raise typer.Exit(code=0)

    if available:
        table = Table(title="Available templates", header_style="bold cyan")
        table.add_column("ID", style="bold green", no_wrap=True)
        table.add_column("Version", no_wrap=True)
        table.add_column("Python", no_wrap=True)
        table.add_column("Database", no_wrap=True)
        table.add_column("Description", overflow="fold")
        for spec in available:
            table.add_row(
                spec.id,
                spec.version,
                ", ".join(spec.python_versions) or "-",
                ", ".join(spec.databases) or "-",
                spec.description,
            )
        console.print(table)
        for spec in available:
            for step in spec.post_generation_steps:
                optional = "optional" if step.optional else "required"
                network = ", requires network" if step.requires_network else ""
                console.print(
                    f"[dim]{escape(spec.id)} post-generation step:[/dim] "
                    f"{escape(step.id)} ({optional}{network}) - {escape(step.description)}"
                )
    else:
        console.print("[yellow]No templates are available in this installation.[/yellow]")

    if planned:
        console.print()
        roadmap = Table(
            title="Roadmap - planned presets, NOT available in this release",
            header_style="bold yellow",
        )
        roadmap.add_column("ID", style="dim", no_wrap=True)
        roadmap.add_column("Title")
        roadmap.add_column("Status", no_wrap=True)
        roadmap.add_column("Plan", overflow="fold")
        for spec in planned:
            roadmap.add_row(spec.id, spec.title, "not available", spec.roadmap or "Planned.")
        console.print(roadmap)
        console.print(
            "[yellow]These roadmap presets cannot be selected yet.[/yellow] "
            f"Use --template {config.DEFAULT_TEMPLATE} for a working template."
        )


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show the Lazy-Lanzy version and exit.",
        ),
    ] = False,
) -> None:
    """AI-first project foundation generator.

    Run `lazy-lanzy init PROJECT --yes` to generate a runnable starter,
    `lazy-lanzy check` to validate a generated project, and
    `lazy-lanzy docs` to refresh managed documentation blocks safely.
    """


__all__ = ["app"]
