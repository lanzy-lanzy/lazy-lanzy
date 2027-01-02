"""Local component explorer and static dashboard checks."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Annotated

import typer

from . import config
from .errors import LazyLanzyError
from .inspection import load_manifest

app = typer.Typer(help="Inspect dashboard components and customize appearance.")
Root = Annotated[Path, typer.Option("--path", "-p", help="Dashboard project directory.")]


def dashboard(path):
    root = path.resolve()
    try:
        if not load_manifest(root).dashboard:
            raise typer.BadParameter("Choose a generated dashboard.")
    except LazyLanzyError as exc:
        raise typer.BadParameter(str(exc)) from exc
    return root


@app.command()
def preview(path: Root = Path("."), port: int = typer.Option(8000, min=1, max=65535)):
    """Start the authenticated component explorer on loopback in development."""
    root = dashboard(path)
    if (
        os.environ.get("DJANGO_SETTINGS_MODULE", "config.settings.development")
        != "config.settings.development"
    ):
        raise typer.BadParameter("Preview is available only in development.")
    if not (root / "templates/core/library.html").is_file():
        raise typer.BadParameter("Upgrade the dashboard to v0.7.5 first.")
    uv = shutil.which("uv")
    if not uv:
        raise typer.BadParameter("Install uv to run the development server.")
    address = f"127.0.0.1:{port}"
    typer.echo(f"Sign in at http://{address}/components/ · Stop with Ctrl+C")
    result = subprocess.run(
        [
            uv,
            "run",
            "python",
            "manage.py",
            "runserver",
            address,
            "--settings=config.settings.development",
        ],
        cwd=root,
    )
    raise typer.Exit(result.returncode)


METRIC_OPTIONS = {
    "variant": {"standard", "financial", "compact"},
    "format": {"number", "currency", "percentage", "status"},
    "state": {"loading", "error", "unavailable"},
    "direction": {"up", "down"},
}
VARIANTS = {
    "dashboard.metric_card": METRIC_OPTIONS["variant"],
    "grid": {"split"},
    "button": {"primary", "danger"},
    "feedback": {"success", "error"},
    "overlay": {"dialog", "drawer", "sheet"},
    "badge": {"active", "neutral"},
}


def findings(root, warnings=None):
    from .theme_editor import inspect_editor

    for issue in inspect_editor(root).issues:
        yield issue + ". Run lazy-lanzy ui customize --dry-run."
    for name in sorted(config.UI_FILES | config.DESIGN_FILES):
        if not (root / name).is_file():
            yield f"{name}: missing UI asset"
    try:
        data = json.loads((root / "design/tokens.json").read_text(encoding="utf8"))
        sheet = (root / "static/css/tokens.css").read_text(encoding="utf8")
        if data["version"] != 1 or data["light"].keys() != data["dark"].keys():
            yield "design/tokens.json: expected v1 and matching palettes"
        for group in ("base", "light", "dark"):
            for key, value in data[group].items():
                if f"--{key}: {value};" not in sheet:
                    yield f"design/tokens.json: rebuild tokens.css for {key}"
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        yield "design/tokens.json: invalid or missing design data"
    manifest = load_manifest(root)
    if manifest.template_version == config.SCAFFOLD_VERSION:
        from .workspace import REGISTRY, WIDTHS, project_default

        shell = root / "templates/layouts/dashboard.html"
        if shell.is_file():
            body = shell.read_text(encoding="utf8")
            match = re.search(r"data-layouts='([^']+)'", body)
            try:
                layouts = json.loads(match[1]) if match else {}
            except ValueError:
                layouts = {}
            if layouts != {k: v for k, v in REGISTRY.items() if k != "examples"}:
                yield "templates/layouts/dashboard.html: missing or inconsistent workspace registry"
        base = root / "templates/base.html"
        if base.is_file():
            body = base.read_text(encoding="utf8")
            for path in config.WORKSPACE_FILES:
                if path.removeprefix("static/") not in body:
                    yield f"templates/base.html: missing reference to {path}"

        if project_default(root) not in {*WIDTHS, "legacy"}:
            yield "templates/layouts/dashboard.html: missing or unknown workspace default"
        for name in sorted(config.METRIC_FILES | config.WORKSPACE_FILES):
            if not (root / name).is_file():
                yield f"{name}: missing metric resource"
    paths = [root / "templates", *(root / "apps").glob("*/templates")]
    for file in sorted(file for path in paths for file in path.rglob("*.html")):
        source = file.read_text(encoding="utf8")
        if manifest.template_version == config.SCAFFOLD_VERSION:
            from .workspace import PAGES

            for name, allowed in (("workspace-width", WIDTHS), ("page-type", PAGES)):
                block = name.replace("-", "_")
                values = re.findall(r"""data-""" + name + r"""\s*=\s*["']([^"']+)["']""", source)
                values += re.findall(
                    r"{%\s*block\s+" + block + r"\s*%}(.*?){%\s*endblock", source, re.S
                )
                literals = {v.strip() for v in values if "{" not in v and v.strip()}
                if warnings is not None and file != shell and any("{" in v for v in values):
                    warnings.add(f"{file.relative_to(root)}: verify dynamic {name} in a browser")
                if len(literals) > 1:
                    yield f"{file.relative_to(root)}: conflicting {name} declarations"
                for value in sorted(literals - set(allowed)):
                    yield f"{file.relative_to(root)}: unsupported {name} {value}"
        for match in re.finditer(r"<c-dashboard\.metric_card\b([^>]*)>", source):
            attrs = match[1]
            where = (
                f"{file.relative_to(root).as_posix()}:{source.count(chr(10), 0, match.start()) + 1}"
            )
            if not (root / "templates/cotton/dashboard/metric_card.html").is_file():
                yield f"{where}: missing metric_card component"
            literal = {
                k: v for k, v in re.findall(r"""\s(\w+)=["']([^"']*)["']""", attrs) if "{" not in v
            }
            for key, allowed in METRIC_OPTIONS.items():
                if key in literal and literal[key] not in allowed:
                    yield f"{where}: unsupported metric {key} {literal[key]}"
            if literal.get("format") == "currency" and not re.search(r"\s:?currency\s*=", attrs):
                yield f"{where}: currency format requires currency"
            if "currency" in literal and not re.fullmatch("[a-zA-Z]{3}", literal["currency"]):
                yield f"{where}: expected a three-letter currency"
            if "precision" in literal and literal["precision"] not in {str(i) for i in range(13)}:
                yield f"{where}: metric precision must be 0–12"
        for n, line in enumerate(source.splitlines(), 1):
            where = f"{file.relative_to(root).as_posix()}:{n}"
            for name, attrs in re.findall(r"<c-ui\.([\w-]+)\b([^>]*)>", line):
                if not (root / f"templates/cotton/ui/{name}.html").is_file():
                    yield f"{where}: unknown component {name}"
                variant = re.search(r"""\svariant=["']([\w-]+)["']""", attrs)
                if variant and variant[1] not in VARIANTS.get(name, set()):
                    yield f"{where}: unsupported {name} variant {variant[1]}"
            if re.search(r"""\sstyle=["'][^"']*#[a-fA-F0-9]{3,8}\b""", line):
                yield f"{where}: use a design token for inline colors"
            if re.search(
                r"<button\b(?![^>]*aria-label)[^>]*>\s*<c-components.icon[^>]*>\s*</button>", line
            ):
                yield f"{where}: give the icon button an accessible name"


@app.command()
def audit(
    path: Root = Path("."),
    browser: bool = typer.Option(False, "--browser", help="Measure a local page at 1440 px."),
    responsive: bool = typer.Option(
        False, "--responsive", help="Run the browser matrix across viewport and rail states."
    ),
    url: str = typer.Option("http://127.0.0.1:8000/components/", help="Local HTTP(S) test page."),
    storage_state: Annotated[
        Path | None,
        typer.Option(help="Private Playwright state for a disposable local test account."),
    ] = None,
    json_output: bool = typer.Option(False, "--json", help="Emit a versioned audit report."),
):
    """Inspect a dashboard without changing files. Browser execution is opt-in."""
    from .audit import render, run

    report = run(path, browser=browser, responsive=responsive, url=url, storage_state=storage_state)
    typer.echo(json.dumps(report, sort_keys=True) if json_output else render(report))
    if not report["ok"]:
        raise typer.Exit(2 if report["status"] == "incomplete" else 1)


def validate_page(page_type):
    from .workspace import PAGES

    if page_type is not None and page_type not in PAGES:
        raise typer.BadParameter("Choose a page type from " + ", ".join(PAGES))


@app.command()
def recommend(
    intent: Annotated[
        str | None,
        typer.Argument(
            help="metrics, table, crud, filters, detail, confirm, form, empty, controls, workspace or style. Omit for all."
        ),
    ] = None,
    path: Root = Path("."),
    page_type: Annotated[str | None, typer.Option(help="Include a shared page preset.")] = None,
    json_output: bool = typer.Option(False, "--json"),
):
    """Find reusable components and preview examples from a dashboard project."""
    from .review import INTENTS, render
    from .review import recommend as suggestions
    from .workspace import PAGES

    root = dashboard(path)
    validate_page(page_type)
    if intent is not None and intent not in INTENTS:
        raise typer.BadParameter("Choose an intent from " + ", ".join(INTENTS))
    intents = [intent] if intent else list(INTENTS)
    if page_type:
        intents.append("workspace")
    items = suggestions(root, intents, page_type)
    ok = all(not item["unavailable"] for item in items)
    report = dict(
        schema_version=1,
        ok=ok,
        status="passed" if ok else "incomplete",
        page_type=page_type,
        preset=PAGES.get(page_type),
        recommendations=items,
    )
    typer.echo(json.dumps(report, sort_keys=True) if json_output else render(report))
    if not ok:
        raise typer.Exit(2)


@app.command()
def review(
    path: Root = Path("."),
    template: Annotated[
        Path | None, typer.Option(help="Project template for additional manual design hints.")
    ] = None,
    page_type: Annotated[str | None, typer.Option(help="Intended workspace page type.")] = None,
    browser: bool = typer.Option(False, "--browser", help="Measure a local page at 1440 px."),
    responsive: bool = typer.Option(
        False, "--responsive", help="Measure the full local browser matrix."
    ),
    url: str = typer.Option("http://127.0.0.1:8000/components/", help="Local test page."),
    storage_state: Annotated[
        Path | None, typer.Option(help="Private local Playwright state.")
    ] = None,
    json_output: bool = typer.Option(False, "--json"),
):
    """Connect audit evidence to components, non-writing previews and verification steps."""
    from .review import render
    from .review import review as analyze

    validate_page(page_type)
    try:
        report = analyze(
            path.resolve(),
            template=template,
            page=page_type,
            browser=browser,
            responsive=responsive,
            url=url,
            storage_state=storage_state,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        raise typer.BadParameter(
            "Choose a readable .html file under a project templates directory."
        ) from exc
    typer.echo(json.dumps(report, sort_keys=True) if json_output else render(report))
    if not report["ok"]:
        raise typer.Exit(2 if report["status"] == "incomplete" else 1)


@app.command()
def check(path: Root = Path("."), json_output: bool = typer.Option(False, "--json")):
    """Check static UI conventions without running project code."""
    root = dashboard(path)
    try:
        warnings = set()
        issues = list(findings(root, warnings))
    except (OSError, UnicodeError) as exc:
        issues = [str(exc)]
    if json_output:
        typer.echo(
            json.dumps(
                {
                    "ok": not issues,
                    "issues": issues,
                    **({"warnings": sorted(warnings)} if warnings else {}),
                }
            )
        )
    else:
        for warning in sorted(warnings):
            typer.echo(warning)
        typer.echo("\n".join(issues) or "UI checks passed.")
    if issues:
        raise typer.Exit(1)


@app.command()
def customize(
    path: Root = Path("."),
    disable: bool = typer.Option(
        False, "--disable", help="Hide the editor and stop applying saved overrides."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview file changes without writing."),
    diff: bool = typer.Option(False, "--diff", help="Preview a unified diff without writing."),
    rollback: bool = typer.Option(
        False, "--rollback", help="Restore the previous managed editor assets."
    ),
    status: bool = typer.Option(False, "--status", help="Inspect the editor without writing."),
    json_output: bool = typer.Option(False, "--json", help="Return machine-readable results."),
):
    """Enable the optional theme editor under Settings → Appearance."""
    from .theme_editor import editor_diff, inspect_editor, update_history

    dry_run = dry_run or diff
    action = "rollback" if rollback else "status" if status else "disable" if disable else "enable"
    data = dict(
        operation=action,
        dry_run=dry_run,
        state="unknown",
        cli_version=config.GENERATOR_VERSION,
        scaffold_version=None,
        changed_paths=[],
        conflicts=[],
        issues=[],
        modified=[],
        outdated=[],
        next_steps=[],
    )
    code = 0
    try:
        root = path.resolve()
        manifest = load_manifest(root)
        data["scaffold_version"] = manifest.template_version
        if (
            not manifest.dashboard
            or (status and (disable or dry_run or rollback))
            or (rollback and disable)
        ):
            code = 2
            data["issues"] = [
                "Choose a generated dashboard."
                if not manifest.dashboard
                else "Choose one operation. Use --status alone or with --json."
            ]
        else:
            editor = inspect_editor(root, None if status or rollback else not disable)
            if not status and not disable:
                update_history(editor, rollback)
            plan = editor.plan
            data.update(editor.summary(), conflicts=plan.conflicts)
            if plan.conflicts or (status and editor.issues):
                code = 1
                if plan.conflicts and not editor.issues:
                    data["issues"] = [
                        "No safe update or rollback. Review " + ", ".join(plan.conflicts)
                    ]
                data["next_steps"] = [
                    "Preserving existing files. Review the listed paths."
                    if plan.conflicts
                    else "Run lazy-lanzy ui customize --dry-run."
                ]
            elif status:
                if editor.outdated:
                    data["next_steps"] = ["Preview updates with lazy-lanzy ui customize --dry-run."]
            else:
                if diff:
                    data["diff"] = editor_diff(plan)
                if not dry_run:
                    plan.apply()
                    data.update(inspect_editor(root).summary())
                data["changed_paths"] = list(plan.updates)
                if plan.updates and not dry_run:
                    data["next_steps"] = ["Refresh deployed static files and reload the dashboard."]
    except (LazyLanzyError, OSError, UnicodeError, RuntimeError) as exc:
        code = 1
        data["issues"] = [
            str(exc).replace(str(path.absolute()), ".")
            if not json_output
            else "Cannot read or update project. Check the manifest, permissions and local files."
        ]
    if json_output:
        typer.echo(json.dumps(data))
    else:
        if status:
            typer.echo(
                f"Editor {data['state']} · CLI {config.GENERATOR_VERSION} · scaffold {data['scaffold_version']}"
            )
            for key in ("modified", "outdated"):
                for rel in data[key]:
                    typer.echo(f"{rel}: {key}")
        for line in data["issues"] + data["changed_paths"]:
            typer.echo(line)
        if not status and not code:
            state = "disabled" if disable else "enabled"
            if diff:
                typer.echo(data["diff"])
            if rollback and not dry_run:
                typer.echo("Restored previous managed theme assets.")
            elif dry_run:
                typer.echo(f"Preview only. {len(data['changed_paths'])} files would change.")
            else:
                typer.echo(
                    ("Custom themes " if data["changed_paths"] else "Already ") + state + "."
                )
        for step in data["next_steps"]:
            typer.echo(step)
    if code:
        raise typer.Exit(code)
