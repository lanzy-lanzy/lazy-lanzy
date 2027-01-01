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


VARIANTS = {
    "grid": {"split"},
    "button": {"primary", "danger"},
    "feedback": {"success", "error"},
    "overlay": {"dialog", "drawer", "sheet"},
    "badge": {"active", "neutral"},
}


def findings(root):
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
    paths = [root / "templates", *(root / "apps").glob("*/templates")]
    for file in sorted(file for path in paths for file in path.rglob("*.html")):
        for n, line in enumerate(file.read_text(encoding="utf8").splitlines(), 1):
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
def check(path: Root = Path("."), json_output: bool = typer.Option(False, "--json")):
    """Check static UI conventions without running project code."""
    root = dashboard(path)
    try:
        issues = list(findings(root))
    except (OSError, UnicodeError) as exc:
        issues = [str(exc)]
    if json_output:
        typer.echo(json.dumps({"ok": not issues, "issues": issues}))
    else:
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
):
    """Enable the optional theme editor under Settings → Appearance."""
    from .theme_editor import plan_customizer

    root = dashboard(path)
    try:
        plan = plan_customizer(root, not disable)
        if not dry_run:
            plan.apply()
    except (LazyLanzyError, OSError, UnicodeError) as exc:
        typer.echo(f"Cannot update the theme editor. {exc}", err=True)
        raise typer.Exit(1) from exc
    for rel in plan.updates:
        typer.echo(f"  {rel}")
    state = "disabled" if disable else "enabled"
    if dry_run:
        typer.echo(f"Preview only. {len(plan.updates)} files would change.")
    else:
        typer.echo(f"Custom themes {state}. Reload the dashboard to refresh Appearance.")
