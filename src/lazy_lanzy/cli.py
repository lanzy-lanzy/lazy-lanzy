"""Command-line interface for Lazy-Lanzy.

Commands:

* ``init`` creates a runnable project from a registered, available template.
* ``add crud`` generates a permission-aware Django CRUD module.
* ``check`` validates a generated project without modifying it.
* ``docs`` refreshes generated documentation blocks while preserving
  user-maintained blocks.
* ``upgrade`` previews and applies verified offline template upgrades.
* ``templates`` lists available templates and the honest roadmap.

Every expected failure is raised as a :class:`~lazy_lanzy.errors.LazyLanzyError`
and rendered to stderr as a concise, actionable message with a stable exit code.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from rich.markup import escape

from lazy_lanzy import __version__, ai, config, diagnostics, security, ui_commands
from lazy_lanzy.errors import LazyLanzyError, UsageError
from lazy_lanzy.shortcuts import shortcuts
from lazy_lanzy.ui import (
    GO_BACK,
    SelectChoice,
    TaskTracker,
    UIContext,
    confirm_action,
    make_ui,
    print_abort,
    print_check_report,
    print_configuration,
    print_crud_summary,
    print_docs_report,
    print_error,
    print_header,
    print_next_steps,
    print_path_list,
    print_section,
    print_step_answer,
    print_success,
    print_templates,
    print_upgrade_summary,
    print_warning,
    print_welcome,
    prompt_text,
    select_option,
)
from lazy_lanzy.ui.prompts import _can_read_raw_key

if TYPE_CHECKING:
    from lazy_lanzy.generator import GenerationResult
    from lazy_lanzy.registry import TemplateSpec


app = typer.Typer(
    name="lazy-lanzy",
    help=(
        "AI-first project foundation generator: runnable starter projects plus "
        "documentation coding agents can trust."
    ),
    add_completion=True,
    rich_markup_mode="rich",
)

add = typer.Typer(help="Extend a generated dashboard.", invoke_without_command=True)
app.add_typer(add, name="add")
app.add_typer(ui_commands.app, name="ui")
app.add_typer(ai.app, name="ai")
app.add_typer(security.app, name="security")
app.command()(shortcuts)
app.command()(diagnostics.doctor)
app.command()(diagnostics.inspect)
app.command()(diagnostics.features)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_ui(
    ctx: typer.Context,
    *,
    quiet: bool = False,
    verbose: bool = False,
    debug: bool = False,
    no_color: bool = False,
    plain: bool = False,
) -> UIContext:
    base = ctx.obj if isinstance(ctx.obj, UIContext) else make_ui()
    return base.with_overrides(
        quiet=quiet,
        verbose=verbose,
        debug=debug,
        no_color=no_color,
        plain=plain,
    )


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
# add crud
# ---------------------------------------------------------------------------


@app.command()
def components(ctx: typer.Context, json_output: Annotated[bool, typer.Option("--json")] = False):
    """List supported component IDs, their dependencies and owning starter."""
    from dataclasses import asdict

    from .components import CATALOG, layout_for, resolve

    rows = []
    for key, item in CATALOG.items():
        plan = resolve([key], layout=layout_for([key], None))
        rows.append(
            dict(
                id=key,
                **asdict(item),
                template=plan.template,
                automatic=plan.automatic,
            )
        )
    if json_output:
        typer.echo(json.dumps(rows, indent=2))
        return
    ui = _get_ui(ctx)
    print_header(ui, "Application components", compact=True)
    for row in rows:
        deps = ", ".join(dict.fromkeys([*([row["host"]] if row["host"] else []), *row["requires"]]))
        ui.stdout.print(
            f"  {row['id']:18} {row['label']}" + (f"  (+ {deps})" if deps else ""),
            markup=False,
            soft_wrap=False,
        )
    ui.stdout.print(
        "  Preview with lazy-lanzy init demo --component public-landing,crud --module projects --dry-run --yes",
        markup=False,
        soft_wrap=False,
    )


@app.command()
def widgets(ctx: typer.Context, json_output: Annotated[bool, typer.Option("--json")] = False):
    """List available widget types and default operations."""
    from .widget_schema import CATALOG, VERSION

    if json_output:
        typer.echo(
            json.dumps(
                {
                    "version": VERSION,
                    "widgets": [
                        dict(type=k, description=v[0], operation=v[1]) for k, v in CATALOG.items()
                    ],
                }
            )
        )
        return
    ui = _get_ui(ctx)
    print_header(ui, "Dashboard widgets", compact=True)
    for key, (label, _) in CATALOG.items():
        ui.stdout.print(f"  {key:18} {label}", markup=False)


@add.callback()
def guided_add(ctx: typer.Context, path: Path | None = None, dry_run: bool = False):
    """Choose a module, page or widget interactively, or use a subcommand."""
    if ctx.invoked_subcommand:
        if path is not None or dry_run:
            raise typer.BadParameter("Place --path and --dry-run after the add subcommand.")
        return
    if not _stdin_is_tty():
        typer.echo(ctx.get_help())
        return
    from .wizard import extend_dashboard

    ui = _get_ui(ctx)
    try:
        extend_dashboard(ui, _require_project_root(path), dry_run=dry_run)
    except (typer.Abort, KeyboardInterrupt, EOFError):
        print_abort(ui)
    except (LazyLanzyError, OSError, ValueError, RecursionError) as exc:
        print_error(ui, exc)
        raise typer.Exit(code=getattr(exc, "exit_code", 1)) from None


@add.command("page")
def add_page(
    ctx: typer.Context,
    name: str,
    path: Path | None = None,
    blank: bool = False,
    dry_run: bool = False,
):
    """Create a protected page under pages/<name>/ with --blank."""
    from .pages import change

    ui = _get_ui(ctx)
    try:
        if not blank:
            raise UsageError("Specify --blank to create an empty page.")
        rel = change(_require_project_root(path), name, dry_run=dry_run)
        print_success(
            ui, ("Would create " if dry_run else "Created ") + rel + " (sign-in required)"
        )
    except (LazyLanzyError, OSError, ValueError, RecursionError) as exc:
        print_error(ui, exc)
        raise typer.Exit(code=getattr(exc, "exit_code", 1)) from None


@add.command("widget")
def add_widget(
    ctx: typer.Context,
    kind: Annotated[str | None, typer.Argument()] = None,
    page: str | None = None,
    module: str | None = None,
    title: str | None = None,
    span: Annotated[int, typer.Option(min=1, max=12)] = 12,
    identifier: Annotated[str | None, typer.Option("--id")] = None,
    text: str | None = None,
    path: Path | None = None,
    dry_run: bool = False,
):
    """Append a validated widget to a page without overwriting existing widgets."""
    from .crud import read_registry
    from .pages import build_widget, change, locations
    from .widget_schema import CATALOG

    ui = _get_ui(ctx)
    try:
        root = _require_project_root(path)
        names = locations(root)
        if kind is None and _stdin_is_tty():
            if not page:
                page = str(
                    select_option(
                        ui, "Page", [SelectChoice(k, k.title()) for k in names], default="overview"
                    )
                )
            kind = str(
                select_option(
                    ui,
                    "Widget",
                    [SelectChoice(k, k, v[0]) for k, v in CATALOG.items()],
                    default="stat-card",
                )
            )
            choices = read_registry(root)
            if not module and choices and kind in CATALOG and CATALOG[kind][1] != "none":
                selected = select_option(
                    ui,
                    "Source",
                    [SelectChoice("*", "All permitted modules")]
                    + [SelectChoice(k, v) for k, v in choices.items()],
                    default="*",
                )
                module = None if selected == "*" else str(selected)
            title = title or str(prompt_text(ui, "Title"))
            if kind == "text" and text is None:
                text = str(prompt_text(ui, "Text"))
        if not kind:
            raise UsageError("Specify a widget type. See lazy-lanzy widgets.")
        item = build_widget(
            kind, title or kind.replace("-", " ").title(), identifier, module, span, text
        )
        rel = change(root, page or "overview", item, dry_run)
        label = "Would add" if dry_run else "Added"
        access = "sign-in"
        if kind == "quick-actions":
            access = "View and Add for creation"
        elif CATALOG[kind][1] != "none":
            access = "module View"
        if page == "analytics":
            access += " + Analytics"
        print_success(ui, f"{label} {item['id']} to {rel} ({module or 'page defaults'}, {access})")
    except (LazyLanzyError, OSError, ValueError, RecursionError) as exc:
        print_error(ui, exc)
        raise typer.Exit(code=getattr(exc, "exit_code", 1)) from None


@add.command("crud")
def crud(
    ctx: typer.Context,
    module: Annotated[
        str | None, typer.Argument(help="Module name, such as products. Omit for guided setup.")
    ] = None,
    path: Annotated[Path | None, typer.Option("--path", help="Generated project root.")] = None,
    schema: Annotated[
        Path | None, typer.Option("--schema", help="Version 1 JSON module definition.")
    ] = None,
    model: Annotated[str | None, typer.Option("--model", help="Singular model class name.")] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Preview without writing files.")
    ] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """Generate a permission-aware Django CRUD module and register its dashboard pages."""
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        from lazy_lanzy.crud import add_crud, model_name

        root = _require_project_root(path)
        from lazy_lanzy.schema import STANDARD, context_for, load_schema

        if module is None:
            if not _stdin_is_tty() or schema or model:
                raise UsageError("Specify a module name, for example lazy-lanzy add crud projects.")
            from .wizard import extend_dashboard

            extend_dashboard(ui, root, dry_run=dry_run, action="module")
            return
        definition = load_schema(schema, model) if schema else None
        resolved_model = model_name(module, (definition or {}).get("model", model))
        print_header(ui, "CRUD generator", compact=True)
        files = add_crud(root, module, model, dry_run, schema=definition)
        print_crud_summary(
            ui,
            module=module,
            model=resolved_model,
            table=context_for(definition or STANDARD)["table"],
            files=files,
            dry_run=dry_run,
            root=root,
        )
    except LazyLanzyError as exc:
        print_error(ui, exc)
        raise typer.Exit(code=exc.exit_code) from None
    except (OSError, UnicodeError) as exc:
        print_error(ui, exc)
        raise typer.Exit(code=1) from None


# ---------------------------------------------------------------------------
# upgrade
# ---------------------------------------------------------------------------


@app.command()
def upgrade(
    ctx: typer.Context,
    path: Annotated[Path | None, typer.Option("--path", help="Generated project root.")] = None,
    check: Annotated[bool, typer.Option("--check", help="Check upgrade status.")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview proposed changes.")] = False,
    diff: Annotated[bool, typer.Option("--diff", help="Show unified diffs for changes.")] = False,
    guide: Annotated[bool, typer.Option("--guide", help="Write UPGRADE_GUIDE.md.")] = False,
    apply: Annotated[bool, typer.Option("--apply", help="Apply all-or-nothing updates.")] = False,
    keep: Annotated[
        list[str] | None, typer.Option("--keep", help="Preserve a manually reconciled file.")
    ] = None,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """Preview a supported project upgrade through 0.6.4. Use --apply for all-or-nothing updates."""
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        if (apply or guide) and (dry_run or check or diff or (apply and guide)):
            raise UsageError("Run preview, guide and apply separately.")
        from lazy_lanzy.inspection import load_manifest
        from lazy_lanzy.upgrade import plan_upgrade

        root = _require_project_root(path)
        manifest = load_manifest(root)
        plan = plan_upgrade(root, keep or ())
        print_header(ui, "Project upgrade", compact=True)
        print_upgrade_summary(
            ui,
            plan,
            current_version=manifest.template_version,
            target_version=config.TEMPLATE_VERSIONS[manifest.template_id],
            diff=diff,
        )
        if guide:
            with (root / "UPGRADE_GUIDE.md").open("x", encoding="utf8") as stream:
                stream.write(plan.guide())
            print_success(ui, "Wrote UPGRADE_GUIDE.md.")
            return
        if plan.conflicts:
            raise UsageError("No changes applied. Use --guide for migration guidance.")
        if apply:
            plan.apply()
            ui.stdout.print()
            print_success(
                ui,
                "Upgrade complete.",
                "Review migrations before running uv run python manage.py migrate.",
            )
    except (LazyLanzyError, OSError, UnicodeError) as exc:
        print_error(ui, exc)
        raise typer.Exit(code=1) from None


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------


def _print_generation_plan(ui: UIContext, options: config.InitOptions, spec: TemplateSpec) -> None:
    destination = (Path(options.output_dir).expanduser() / options.project.slug).resolve()
    rows: list[tuple[str, str]] = [
        ("Project", f"{options.project.title} ({options.project.slug})"),
        ("Template", f"{spec.id} (v{spec.version})"),
        ("Python", options.python_version),
        ("Database", "SQLite" if options.database == "sqlite" else options.database),
    ]
    if options.template_id == config.TEMPLATE_DJANGO_PORTFOLIO:
        rows.append(("Style", "Editorial portfolio (Light/Dark/System + Alpine & Unpoly)"))
    elif options.template_id == config.TEMPLATE_DJANGO_REST_API:
        rows.append(("API", "DRF + OpenAPI 3 (Swagger/ReDoc) + JWT Auth"))
    elif options.dashboard:
        rows.append(("Dashboard", options.dashboard_theme.title()))
        rows.append(("Content", options.preset.title()))
        rows.append(("Authentication", "Included"))
        rows.append(("Roles", "Viewer, Analyst, Manager"))
        rows.append(("Homepage", "Public landing" if options.setup.public_landing else "Dashboard"))
        rows.append(("Layouts", options.setup.layouts.title()))
        for name, model, schema in options.setup.modules:
            rows.append(
                (name, f"{model} · " + (", ".join(schema["fields"]) if schema else "Standard CRUD"))
            )
        for name, page in options.setup.pages.items():
            rows.append((name, ", ".join(w["title"] for w in page["widgets"]) or "Blank page"))
    else:
        rows.append(("Layout", "Clean starter"))
        if options.standalone_auth:
            rows.append(("Authentication", "Sign in at /login/"))
    rows.append(("AI documentation", "Enabled" if options.ai_docs else "Disabled"))
    rows.append(("Tests", "Enabled" if options.tests_enabled else "Disabled"))
    if options.lock:
        rows.append(("uv.lock", "Run `uv lock` (requires network)"))
    if options.install:
        rows.append(
            (
                "Install setup",
                "uv sync"
                if options.template_id == config.TEMPLATE_DJANGO_REST_API
                else "uv sync + npm install + uv run labb build",
            )
        )
    if options.force:
        rows.append(("Force overwrite", "Enabled (differing generated files only; docs preserved)"))

    print_configuration(ui, "Project configuration", rows, location=str(destination))


def _print_replaced_and_preserved(ui: UIContext, result: GenerationResult) -> None:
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
        ui.stdout.print()
        print_warning(
            ui,
            f"Replaced ({len(result.overwritten_files)}): "
            "existing generated files that differed from this release",
        )
        print_path_list(ui, result.overwritten_files)
    if result.preserved_doc_files:
        print_success(
            ui,
            f"Preserved documentation ({len(result.preserved_doc_files)}): "
            "existing Markdown files were not replaced; run `lazy-lanzy docs` "
            "to refresh their managed blocks",
        )
        print_path_list(ui, result.preserved_doc_files)
    if result.unchanged_files and not ui.quiet:
        ui.stdout.print(
            f"     [muted]Already current ({len(result.unchanged_files)}): "
            "generated files that already matched[/muted]"
            if not ui.plain
            else f"  Already current ({len(result.unchanged_files)}): generated files that already matched"
        )
    if extras:
        print_success(
            ui,
            f"Preserved ({len(extras)}): existing files not owned by the generator",
        )
        print_path_list(ui, extras)


def _print_lock_outcome(ui: UIContext, result: GenerationResult) -> None:
    outcome = result.lock
    if outcome.status == "created":
        print_success(ui, f"uv.lock: {outcome.message}")
    elif outcome.status == "skipped":
        if not ui.quiet:
            msg = (
                "uv.lock: not created. Re-run init with --lock (or run `uv lock` "
                "inside the project) to resolve dependencies with uv."
            )
            ui.stdout.print(f"     [muted]{msg}[/muted]" if not ui.plain else f"  {msg}")
    else:
        ui.stdout.print()
        print_warning(ui, "uv.lock was not created", outcome.message)
        ui.stdout.print(
            "     [warning]Next:[/warning] run `uv lock` inside the project once uv and "
            "network access are available."
            if not ui.plain
            else "  Next: run `uv lock` inside the project once uv and network access are available."
        )


def _print_install_outcome(ui: UIContext, result: GenerationResult) -> None:
    outcome = result.install
    if outcome.status == "skipped":
        return
    ui.stdout.print()
    for step in outcome.steps:
        if step.status == "ok":
            print_success(ui, f"{step.step}: {step.message}")
        elif step.status == "skipped":
            if not ui.quiet:
                ui.stdout.print(
                    f"     [muted]{escape(step.step)}: {escape(step.message)}[/muted]"
                    if not ui.plain
                    else f"  {step.step}: {step.message}"
                )
        else:
            print_warning(ui, f"{step.step}: {step.message}")


def _print_completion_screen(
    ui: UIContext, options: config.InitOptions, result: GenerationResult
) -> None:
    destination = (Path(options.output_dir).expanduser() / options.project.slug).resolve()
    displayed = _display_path(destination)
    uv_synced = result.install.step_succeeded("uv-sync")
    npm_installed = result.install.step_succeeded("npm-install")
    labb_built = result.install.step_succeeded("labb-build")

    ui.stdout.print()
    if options.template_id == config.TEMPLATE_DJANGO_PORTFOLIO:
        subtitle = "Django Portfolio · Editorial showcase, case studies & contact inbox"
    elif options.template_id == config.TEMPLATE_DJANGO_REST_API:
        subtitle = "Django REST API · DRF, OpenAPI 3, JWT Auth & versioned endpoints"
    elif options.dashboard:
        subtitle = f"Django + Labb · {options.dashboard_theme.title()} dashboard"
    else:
        subtitle = (
            "Django + Labb · Sign-in"
            if options.standalone_auth
            else "Django + Labb · Clean starter"
        )
    print_success(
        ui,
        f"Success: generated {options.project.title} at {displayed}",
        subtitle,
    )
    if not ui.quiet:
        counts = (
            f"Files created: {len(result.created_files)} | replaced: "
            f"{len(result.overwritten_files)} | already current: {len(result.unchanged_files)} "
            f"| scaffold: {len(result.scaffold_files)} | documentation: {len(result.docs_files)}"
        )
        ui.stdout.print(f"     [muted]{counts}[/muted]" if not ui.plain else f"  {counts}")

    _print_replaced_and_preserved(ui, result)
    _print_lock_outcome(ui, result)
    _print_install_outcome(ui, result)

    steps: list[str] = []
    if displayed != ".":
        steps.append(_cd_command(displayed))
    if not uv_synced:
        steps.append("uv sync")
    steps.append("uv run python manage.py migrate")
    if options.template_id == config.TEMPLATE_DJANGO_PORTFOLIO:
        steps.append("uv run python manage.py seed_portfolio")
    steps.extend(
        [
            "uv run python manage.py createsuperuser",
            "uv run python manage.py runserver",
        ]
    )
    print_next_steps(ui, steps, title="Next steps", numbered=True)
    if not ui.quiet:
        ui.stdout.print("  Shortcuts: uvmi (migrate), uvsu (createsuperuser), uvr (runserver)")
        ui.stdout.print("  Run lazy-lanzy shortcuts for the full list.")

    if not ui.quiet:
        print_section(ui, "Open your application (after starting the development server)")
        if options.template_id == config.TEMPLATE_DJANGO_REST_API:
            endpoints = [
                ("Swagger UI", "http://127.0.0.1:8000/api/docs/"),
                ("ReDoc", "http://127.0.0.1:8000/api/redoc/"),
                ("API v1", "http://127.0.0.1:8000/api/v1/"),
                ("Health", "http://127.0.0.1:8000/health/"),
            ]
        elif options.template_id == config.TEMPLATE_DJANGO_PORTFOLIO:
            endpoints = [
                ("Portfolio", "http://127.0.0.1:8000/"),
                ("Projects", "http://127.0.0.1:8000/projects/"),
                ("Writing", "http://127.0.0.1:8000/writing/"),
                ("Contact", "http://127.0.0.1:8000/contact/"),
                ("Admin", "http://127.0.0.1:8000/admin/"),
            ]
        else:
            app_label = (
                "Landing"
                if options.setup.public_landing
                else ("Dashboard" if options.dashboard else "App")
            )
            endpoints = [
                (app_label, "http://127.0.0.1:8000/"),
                ("Admin", "http://127.0.0.1:8000/admin/"),
            ]
        if options.standalone_auth:
            endpoints.insert(1, ("Sign in", "http://127.0.0.1:8000/login/"))
        if options.setup.public_landing:
            endpoints.insert(1, ("Dashboard", "http://127.0.0.1:8000/dashboard/"))
        for ep_label, ep_url in endpoints:
            if ui.plain:
                ui.stdout.print(f"  {ep_label:<12} {ep_url}")
            else:
                ui.stdout.print(f"     [muted]{ep_label:<12}[/muted]  [accent]{ep_url}[/accent]")

        continue_cmds: list[str] = []
        if options.dashboard:
            continue_cmds.append(
                "lazy-lanzy widgets" if options.setup.modules else "lazy-lanzy add crud projects"
            )
        if options.ai_docs:
            continue_cmds.append("lazy-lanzy docs")
        continue_cmds.append("lazy-lanzy check --strict")
        print_next_steps(ui, continue_cmds, title="Continue building")

        if options.template_id != config.TEMPLATE_DJANGO_REST_API:
            if npm_installed and labb_built:
                css_note = (
                    "Python & Node dependencies and CSS are ready. Run `uv run labb dev` to "
                    "watch templates and rebuild CSS, or `uv run labb build` for a minified build."
                )
            elif npm_installed:
                css_note = (
                    "node_modules is installed. Run `uv run labb build` (minified) or "
                    "`uv run labb dev` (watch mode) to rebuild CSS."
                )
            else:
                css_note = (
                    "Styles are prebuilt. After changing templates or CSS sources: "
                    "npm install && uv run labb build (or uv run labb dev)."
                )
            ui.stdout.print()
            ui.stdout.print(f"     [muted]{css_note}[/muted]" if not ui.plain else f"  {css_note}")

        if options.ai_docs:
            print_section(ui, "AI development")
            msg = "Start with AGENTS.md for project-specific instructions."
            ui.stdout.print(f"     [muted]{msg}[/muted]" if not ui.plain else f"  {msg}")


def _run_init(
    ui: UIContext,
    *,
    project_name: str | None,
    output_dir: Path | None,
    template: list[str] | None,
    components: list[str] | None,
    feature_preset: str | None,
    dry_run: bool,
    json_output: bool,
    python_version: str | None,
    database: str | None,
    dashboard: bool | None,
    preset: str | None,
    modules: list[str] | None,
    public_landing: bool,
    layouts: str | None,
    dashboard_theme: str | None,
    ai_docs: bool | None,
    tests_enabled: bool | None,
    yes: bool,
    force: bool,
    lock: bool,
    install: bool | None,
) -> None:
    from lazy_lanzy import generator
    from lazy_lanzy.registry import registry

    dry_run = dry_run or json_output
    interactive = not yes and not dry_run
    if interactive and not _stdin_is_tty():
        raise UsageError(
            "Interactive prompts need a terminal, but stdin is not interactive.",
            hint=(
                "Re-run with --yes and pass options as flags, for example: "
                "lazy-lanzy init my-project --yes"
            ),
        )

    if not json_output:
        print_header(
            ui, "Let's create your application." if interactive else None, compact=not interactive
        )

    if project_name is None:
        if not interactive:
            raise UsageError(
                "A project name is required when --yes is used.",
                hint="Example: lazy-lanzy init my-project --yes",
            )
        if not ui.quiet:
            print_section(ui, "Project")
        project = prompt_text(ui, "Project name", validator=config.validate_project_name)
    else:
        project = config.validate_project_name(project_name)
    assert isinstance(project, config.ProjectName)

    from .components import layout_for, resolve
    from .planning import feature_choices
    from .ui.builder import pick

    flags = {"dashboard": dashboard, "docs": ai_docs, "tests": tests_enabled, "install": install}
    disabled = [k for k, v in flags.items() if v is False]
    select = feature_choices(
        template,
        components,
        feature_preset,
        modules,
        public_landing,
        preset,
        dashboard_theme,
        layouts,
        flags,
        lock,
    )
    guided = interactive and not template and not components and not feature_preset
    if guided:
        plan = pick(ui, select, disabled, flags)
        ai_docs = "docs" in plan.resolved
        tests_enabled = "tests" in plan.resolved
        install = "install" in plan.resolved
    else:
        plan = select([])
    spec = registry.get(plan.template)
    requested = list(plan.requested)
    layouts = layout_for(requested, layouts)
    if "dashboard" in plan.resolved:
        dashboard = True
    elif guided or feature_preset or "authentication" in requested:
        dashboard = False
    public_landing = "public-landing" in requested
    if "docs" in requested:
        ai_docs = True
    if "tests" in requested:
        tests_enabled = True
    if "install" in requested:
        install = True
    lock = "lock" in requested

    if output_dir is None:
        if interactive:
            raw_output = str(prompt_text(ui, "Destination directory", default="."))
            output_path = Path(raw_output).expanduser()
        else:
            output_path = Path(".")
    else:
        output_path = Path(output_dir).expanduser()

    if python_version is None:
        if interactive:
            py_choices = [
                SelectChoice(v, v)
                for v in (spec.python_versions or config.SUPPORTED_PYTHON_VERSIONS)
            ]
            resolved_python = str(
                select_option(
                    ui,
                    "Python version",
                    py_choices,
                    default=spec.default_python,
                    fallback_validator=lambda value: _validate_python_for_template(value, spec),
                )
            )
        else:
            resolved_python = _validate_python_for_template(spec.default_python, spec)
    else:
        resolved_python = _validate_python_for_template(python_version, spec)

    if database is None:
        if interactive and _can_read_raw_key(ui) and len(spec.databases) == 1:
            resolved_database = spec.databases[0]
            print_step_answer(ui, "Database", resolved_database)
        elif interactive:
            db_choices = [
                SelectChoice(d, "SQLite" if d == "sqlite" else d)
                for d in (spec.databases or config.SUPPORTED_DATABASES)
            ]
            resolved_database = str(
                select_option(
                    ui,
                    "Database",
                    db_choices,
                    default=spec.default_database,
                    fallback_validator=lambda value: _validate_database_for_template(value, spec),
                )
            )
        else:
            resolved_database = _validate_database_for_template(spec.default_database, spec)
    else:
        resolved_database = _validate_database_for_template(database, spec)

    if modules or public_landing or layouts is not None:
        if not spec.supports_dashboard or dashboard is False:
            raise UsageError(
                "--module, --public-landing and --layouts require a django-labb dashboard."
            )
        dashboard = True
    if preset is not None:
        if preset not in ("blank", "standard") or dashboard is False or not spec.supports_dashboard:
            raise UsageError("--preset requires a django-labb dashboard and standard or blank.")
        dashboard = True
    if not spec.supports_dashboard:
        if dashboard or dashboard_theme is not None:
            raise UsageError(
                f"Template {spec.id!r} does not support --dashboard or --dashboard-theme.",
                hint="Use --template django-labb for the sidebar dashboard preset.",
            )
        dashboard = False
        dashboard_theme = config.DEFAULT_DASHBOARD_THEME
    else:
        if dashboard_theme is not None:
            if dashboard is False:
                raise UsageError("--dashboard-theme cannot be combined with --no-dashboard.")
            dashboard = True
            dashboard_theme = config.validate_dashboard_theme(dashboard_theme)

    raw_tty = interactive and _can_read_raw_key(ui)
    if interactive and not ui.quiet and raw_tty:
        print_section(ui, "Features")

    choose_dashboard = spec.supports_dashboard and dashboard is None
    if choose_dashboard:
        if interactive:
            answer = confirm_action(
                ui,
                "Include a sidebar dashboard?",
                default=config.DEFAULT_DASHBOARD,
                help_text=(
                    "Includes authentication, user management, permissions and a responsive layout."
                ),
            )
            dashboard = bool(answer)
        else:
            dashboard = config.DEFAULT_DASHBOARD

    while spec.supports_dashboard and dashboard and interactive and dashboard_theme is None:
        style_choices = [
            SelectChoice(
                "minimalist",
                "Minimalist",
                "Clean surfaces, subtle borders and compact spacing.",
            ),
            SelectChoice(
                "glass",
                "Glass",
                "Translucent panels and layered backgrounds.",
            ),
            SelectChoice(
                "neumorphic",
                "Neumorphic",
                "Soft raised surfaces and subtle shadows.",
                badge="experimental",
            ),
        ]
        chosen_style = select_option(
            ui,
            "Choose a dashboard style",
            style_choices,
            default=config.DEFAULT_DASHBOARD_THEME,
            allow_back=raw_tty and choose_dashboard,
            fallback_validator=config.validate_dashboard_theme,
        )
        if chosen_style is GO_BACK:
            dashboard = bool(confirm_action(ui, "Include a sidebar dashboard?", default=True))
        else:
            dashboard_theme = str(chosen_style)

    if dashboard and interactive and preset is None:
        preset = str(
            select_option(
                ui,
                "Dashboard content",
                [
                    SelectChoice("standard", "Standard", "Start with permission-aware reports."),
                    SelectChoice("blank", "Blank", "Compose pages from an empty workspace."),
                ],
                default="standard",
            )
        )
    setup = config.DashboardSetup()
    if dashboard:
        from .wizard import dashboard_setup

        setup = dashboard_setup(
            ui,
            preset or "standard",
            modules or [],
            public_landing,
            layouts or "personal",
            interactive,
            require_module="crud" in requested,
        )
    if ai_docs is None:
        resolved_ai_docs = (
            bool(confirm_action(ui, "Generate AI documentation?", default=config.DEFAULT_AI_DOCS))
            if interactive
            else config.DEFAULT_AI_DOCS
        )
    else:
        resolved_ai_docs = ai_docs

    if tests_enabled is None:
        resolved_tests = (
            bool(
                confirm_action(
                    ui,
                    "Generate tests and lint configuration?",
                    default=config.DEFAULT_TESTS,
                )
            )
            if interactive
            else config.DEFAULT_TESTS
        )
    else:
        resolved_tests = tests_enabled

    if install is None:
        resolved_install = (
            bool(
                confirm_action(
                    ui,
                    "Install dependencies now (uv sync)?"
                    if spec.id == config.TEMPLATE_DJANGO_REST_API
                    else "Install dependencies now (uv sync, npm install, labb build)?",
                    default=True,
                )
            )
            if interactive
            else False
        )
    else:
        resolved_install = install

    if raw_tty and not guided and not resolved_install and not lock:
        lock = bool(
            confirm_action(
                ui,
                "Create uv.lock without installing?",
                default=False,
                help_text="Requires uv and network access.",
            )
        )
    selected = [key for key in requested if key != "public-landing" or setup.public_landing]
    if interactive and layouts and setup.layouts != layouts:
        selected = [
            k for k in selected if k not in ("personal-layouts", "widget-editor", "role-defaults")
        ]
        selected.append("dashboard")
    for key, enabled in (
        ("dashboard", dashboard),
        ("public-landing", setup.public_landing),
        ("crud", setup.modules),
        ("docs", resolved_ai_docs),
        ("tests", resolved_tests),
        ("install", resolved_install),
        ("lock", lock),
    ):
        if enabled and key not in plan.resolved:
            selected.append(key)
    plan = resolve(selected, disabled=disabled, layout=setup.layouts if dashboard else None)
    options = config.InitOptions(
        project=project,
        template_id=spec.id,
        python_version=resolved_python,
        database=resolved_database,
        dashboard=dashboard,
        preset=preset or "standard",
        setup=setup,
        standalone_auth="authentication" in plan.resolved and not dashboard,
        dashboard_theme=dashboard_theme or config.DEFAULT_DASHBOARD_THEME,
        ai_docs=bool(resolved_ai_docs),
        tests_enabled=bool(resolved_tests),
        output_dir=output_path,
        force=force,
        lock=lock,
        install=bool(resolved_install),
    )

    if dry_run or (interactive and not force):
        generator.check_destination(options)
    from .planning import preview

    if dry_run or interactive:
        summary = preview(options, plan)
        if json_output:
            typer.echo(json.dumps(summary, indent=2))
            return
        if not ui.quiet:
            print_configuration(
                ui,
                "Build review",
                [
                    ("Starter", plan.template),
                    ("Features", ", ".join(plan.resolved)),
                    (
                        "Why",
                        " · ".join(f"{k}: {reason}" for k, reason in plan.reasons.items())
                        or "Explicit choices",
                    ),
                    ("Modules", ", ".join(summary["modules"]) or "None"),
                    ("Files", str(len(summary["files"])) + " planned"),
                    ("Install", ", ".join(summary["install_steps"]) or "Skipped"),
                ],
            )
            if dry_run or ui.verbose:
                print_path_list(ui, summary["files"])
    if not interactive and not dry_run and not ui.quiet:
        print_configuration(
            ui,
            "Component plan",
            [
                ("Selected", ", ".join(plan.requested) or "Default starter"),
                ("Included automatically", ", ".join(plan.automatic) or "None"),
            ],
        )
    _print_generation_plan(ui, options, spec)
    if dry_run:
        ui.stdout.print("Preview only. No files were written.")
        return

    if interactive and (guided or raw_tty or dashboard) and not force:
        proceed = confirm_action(ui, "Create this project?", default=True)
        if not proceed:
            print_abort(ui, "Cancelled. No files were written.")

    def confirm_overwrite(differing: list[str]) -> bool:
        if yes:
            return True
        ui.stdout.print()
        print_warning(
            ui,
            "Destination already exists. Only these differing generated files would be replaced:",
        )
        print_path_list(ui, differing)
        note = (
            "No files are deleted. Existing Markdown documentation is preserved so user notes "
            "are never lost (refresh managed blocks with `lazy-lanzy docs`), and .env is preserved."
        )
        ui.stdout.print(f"     [muted]{note}[/muted]" if not ui.plain else f"  {note}")
        return bool(confirm_action(ui, "Replace the files listed above?", default=False))

    tracker = TaskTracker(ui, f"Creating {project.slug}")
    tracker.start()
    with tracker.step("Generating project files in staging directory"):
        result = generator.generate_project(options, confirm_overwrite=confirm_overwrite)
    tracker.done(show_elapsed=not ui.quiet)

    _print_completion_screen(ui, options, result)


@app.command()
def init(
    ctx: typer.Context,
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
    feature_preset: Annotated[
        str | None,
        typer.Option(
            "--feature-preset",
            help="minimal, standard (sign-in), advanced (full dashboard), custom",
        ),
    ] = None,
    components: Annotated[
        list[str] | None,
        typer.Option(
            "--component", "--components", help="Component ID. Repeat or separate IDs with commas."
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Resolve the project plan without writing or installing."),
    ] = False,
    json_output: Annotated[
        bool, typer.Option("--json", help="Print a non-interactive JSON preview without writing.")
    ] = False,
    template: Annotated[
        list[str] | None,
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
        typer.Option("--database", help="Database backend (sqlite only)."),
    ] = None,
    dashboard: Annotated[
        bool | None,
        typer.Option(
            "--dashboard/--no-dashboard",
            help="Include a sidebar dashboard with authentication and roles (off by default).",
        ),
    ] = None,
    preset: Annotated[
        str | None, typer.Option("--preset", help="Dashboard content: standard or blank.")
    ] = None,
    modules: Annotated[
        list[str] | None,
        typer.Option(
            "--module", help="Add a dashboard CRUD module. Repeat NAME or NAME=SCHEMA.json."
        ),
    ] = None,
    public_landing: Annotated[
        bool,
        typer.Option(
            "--public-landing", help="Public homepage with protected dashboard under /dashboard/."
        ),
    ] = False,
    layouts: Annotated[
        str | None,
        typer.Option("--layouts", help="Dashboard editing mode: personal, roles, shared or fixed."),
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
            "--docs/--no-docs", help="Generate AI-facing documentation (default: enabled)."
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
            "--yes", "-y", help="Accept defaults and run non-interactively (never prompt)."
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
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """Create a runnable project from a template.

    Interactive by default; use --yes with flags for noninteractive runs.
    Existing non-empty destinations are never changed unless --force is given,
    and even then only differing generated files are replaced.
    """
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        _run_init(
            ui,
            project_name=project_name,
            output_dir=output_dir,
            template=template,
            components=components,
            feature_preset=feature_preset,
            dry_run=dry_run,
            json_output=json_output,
            python_version=python_version,
            database=database,
            dashboard=dashboard,
            dashboard_theme=dashboard_theme,
            preset=preset,
            modules=modules,
            public_landing=public_landing,
            layouts=layouts,
            ai_docs=ai_docs,
            tests_enabled=tests_enabled,
            yes=yes,
            force=force,
            lock=lock,
            install=install,
        )
    except (typer.Abort, KeyboardInterrupt, EOFError):
        print_abort(ui)
    except LazyLanzyError as exc:
        if json_output:
            typer.echo(
                json.dumps(
                    {
                        "error": type(exc).__name__,
                        "message": exc.message,
                        "hint": exc.hint,
                        "exit_code": exc.exit_code,
                    }
                )
            )
        else:
            print_error(ui, exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------


@app.command()
def check(
    ctx: typer.Context,
    path_arg: Annotated[
        Path | None,
        typer.Argument(metavar="[PATH]", help="Project directory (default: current directory)."),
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
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v", help="Show individual checks.")
    ] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """Validate a generated project without modifying anything.

    Checks the manifest, expected files, Django settings, labb/CSS artifacts,
    app configuration, and relative Markdown links. Exit code is 0 when the
    project passes (and has no warnings with --strict), 1 otherwise.
    """
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        from lazy_lanzy.inspection import load_manifest
        from lazy_lanzy.validator import check_project

        chosen = _resolve_path_arguments(path_arg, path)
        root = _require_project_root(chosen)
        manifest = load_manifest(root)
        report = check_project(root, manifest, strict=strict)
        if json_output:
            typer.echo(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        else:
            print_check_report(ui, report, display_path=_display_path(report.root))
        raise typer.Exit(code=0 if report.ok else 1)
    except LazyLanzyError as exc:
        print_error(ui, exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# docs
# ---------------------------------------------------------------------------


@app.command()
def docs(
    ctx: typer.Context,
    path_arg: Annotated[
        Path | None,
        typer.Argument(metavar="[PATH]", help="Project directory (default: current directory)."),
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
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """Refresh generated documentation blocks safely.

    Only the block between the lazy-lanzy managed markers is regenerated. The
    user-maintained block, unmanaged files, and files with broken markers are
    never overwritten. Missing managed files are created with a placeholder
    user block. --dry-run and --diff never write files.
    """
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        from lazy_lanzy.docs_generator import (
            STATUS_CONFLICT,
            DocPlanEntry,
            apply_docs_plan,
            plan_project_docs,
        )
        from lazy_lanzy.inspection import load_manifest

        chosen = _resolve_path_arguments(path_arg, path)
        root = _require_project_root(chosen)
        manifest = load_manifest(root)
        preview = dry_run or diff
        plan = plan_project_docs(root, manifest)

        written: list[DocPlanEntry] = []
        if not preview and plan.pending:
            written = apply_docs_plan(plan)

        print_docs_report(
            ui,
            plan,
            manifest=manifest,
            display_path=_display_path(root),
            preview=preview,
            diff=diff,
            written=written,
        )
        conflict_count = sum(1 for entry in plan.entries if entry.status == STATUS_CONFLICT)
        raise typer.Exit(code=1 if conflict_count else 0)
    except LazyLanzyError as exc:
        print_error(ui, exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# templates
# ---------------------------------------------------------------------------


@app.command("templates")
def list_templates(
    ctx: typer.Context,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Output available and roadmap templates as JSON."),
    ] = False,
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """List available templates and the clearly marked roadmap."""
    ui = make_ui()
    try:
        ui = _get_ui(ctx, quiet=quiet, verbose=verbose, debug=debug, no_color=no_color, plain=plain)
        from lazy_lanzy.registry import registry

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

        print_templates(ui, available, planned)
    except LazyLanzyError as exc:
        print_error(ui, exc)
        raise typer.Exit(code=exc.exit_code) from None


# ---------------------------------------------------------------------------
# Root callback & welcome screen
# ---------------------------------------------------------------------------


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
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
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Minimal output.")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Detailed output.")] = False,
    debug: Annotated[bool, typer.Option("--debug", help="Show debug tracebacks.")] = False,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable ANSI colors.")] = False,
    plain: Annotated[bool, typer.Option("--plain", help="Disable rich formatting.")] = False,
) -> None:
    """AI-first project foundation generator.

    Run `lazy-lanzy init PROJECT --yes` to generate a runnable starter,
    `lazy-lanzy check` to validate a generated project, and
    `lazy-lanzy docs` to refresh managed documentation blocks safely.
    """
    try:
        ui = make_ui(
            quiet=quiet,
            verbose=verbose,
            debug=debug,
            no_color=no_color,
            plain=plain,
        )
    except LazyLanzyError as exc:
        print_error(make_ui(no_color=no_color, plain=plain), exc)
        raise typer.Exit(code=exc.exit_code) from None
    ctx.obj = ui
    if ctx.invoked_subcommand is None:
        print_welcome(ui)


__all__ = ["app"]
