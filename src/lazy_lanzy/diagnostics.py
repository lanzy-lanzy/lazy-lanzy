"""Read-only diagnostics. Never import project settings or execute project code."""

import ast
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path
from typing import Annotated

import typer

from . import config
from .components import ALIASES, BASES, CATALOG, resolve
from .crud import read_registry
from .errors import LazyLanzyError
from .inspection import load_manifest


def environment(root):
    checks = {"python": sys.version_info >= (3, 11), "uv": bool(shutil.which("uv"))}
    fixes = {"python": "Use Python 3.11 or later.", "uv": "Install uv and add it to PATH."}
    if (root / "package.json").is_file():
        for tool in ("node", "npm"):
            checks[tool] = bool(shutil.which(tool))
            fixes[tool] = "Install Node.js with npm for the CSS build."
    if (root / config.MANIFEST_FILENAME).is_file():
        m = load_manifest(root)
        data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf8"))
        deps = data["project"]["dependencies"]
        declared = {re.split(r"[^a-z0-9._-]", d.lower(), maxsplit=1)[0] for d in deps}
        for package in {"django", *CATALOG[ALIASES[m.template_id]].packages}:
            checks[package] = package in declared
            fixes[package] = f"Restore {package} in pyproject.toml."
        checks["project_python"] = (
            shutil.which("python" + m.python_version) is not None
            or (root / ".venv/pyvenv.cfg").is_file()
            or m.python_version == f"{sys.version_info.major}.{sys.version_info.minor}"
        )
        fixes["project_python"] = f"Run uv sync to provision Python {m.python_version}."
    return {
        "status": "ok" if all(checks.values()) else "attention",
        "checks": checks,
        "fixes": [fixes[key] for key, ok in checks.items() if not ok],
    }


def project(root):
    m = load_manifest(root)
    base = ALIASES[m.template_id]
    requested = [base]
    record = m.raw.get("components", {})
    initial = record.get("resolved", [])
    if not isinstance(initial, list) or not all(isinstance(k, str) for k in initial):
        raise ValueError
    modules = {}
    layout = None
    if m.dashboard:
        requested.append("dashboard")
        modules = read_registry(root)
        if modules:
            requested.append("crud")
        tree = ast.parse((root / "config/settings/base.py").read_text(encoding="utf8"))
        assignments = {
            node.targets[0].id: node.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        }
        if "DASHBOARD_LAYOUTS" in assignments:
            layout = ast.literal_eval(assignments["DASHBOARD_LAYOUTS"])
            if layout not in ("fixed", "personal", "roles", "shared"):
                raise ValueError
        else:
            layout = "fixed"
        landing = assignments.get("PUBLIC_LANDING")
        if landing is not None:
            if isinstance(landing, ast.Constant):
                enabled = bool(landing.value)
            else:
                defaults = [
                    node.args[1]
                    for node in ast.walk(landing)
                    if isinstance(node, ast.Call)
                    and len(node.args) == 2
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == "DJANGO_PUBLIC_LANDING"
                ]
                if len(defaults) != 1:
                    raise ValueError
                enabled = ast.literal_eval(defaults[0]).lower() in ("1", "yes", "true")
            if enabled:
                requested.append("public-landing")
    elif (root / "templates/registration/login.html").is_file() and base == "django-labb":
        requested.append("authentication")
    for key, path in (
        ("tests", "tests"),
        ("docs", "AGENTS.md"),
        ("lock", "uv.lock"),
        ("install", ".venv/pyvenv.cfg"),
    ):
        if (root / path).exists():
            requested.append(key)
    installed = resolve(requested, layout=layout).resolved
    missing = [p for p in m.scaffold_files if not (root / p).is_file()]
    return {
        **({"hint": "Run lazy-lanzy check --strict and restore missing files."} if missing else {}),
        "status": "incomplete" if missing else "ok",
        "project": m.project_name,
        "template": m.template_id,
        "version": m.template_version,
        "python": m.python_version,
        "database": m.database,
        "dashboard": m.dashboard,
        "layouts": layout,
        "modules": modules,
        "initial": initial,
        "installed": list(installed),
        "available": [
            k
            for k, item in CATALOG.items()
            if k not in BASES and base in item.starters and k not in installed
        ],
        "missing_files": missing,
        "source": "Manifest, filesystem and static settings defaults. Runtime overrides excluded.",
    }


def run(action, root, structured):
    root = root.expanduser()
    try:
        if not root.is_dir():
            raise FileNotFoundError
        data = environment(root) if action == "doctor" else project(root)
        if action == "features":
            data = {
                k: data[k]
                for k in ("status", "installed", "available", "missing_files", "source", "hint")
                if k in data
            }
    except (LazyLanzyError, OSError, SyntaxError, KeyError, ValueError, TypeError, AttributeError):
        data = {
            "status": "unavailable",
            "error": "inspection_unavailable",
            "hint": "Check --path, .lazy-lanzy.json and project files. Run lazy-lanzy check for details.",
        }
    if structured:
        typer.echo(json.dumps(data, indent=2))
    else:
        for key, value in data.items():
            if isinstance(value, list):
                value = ", ".join(value) or "none"
            if isinstance(value, dict):
                value = ", ".join(f"{k}={v}" for k, v in value.items()) or "none"
            typer.echo(f"{key.replace('_', ' ').title():16} {value}")
    if data["status"] != "ok":
        raise typer.Exit(2 if data["status"] == "unavailable" else 1)


Root = Annotated[Path, typer.Option("--path", "-p", help="Project directory.")]
Json = Annotated[bool, typer.Option("--json", help="Print machine-readable diagnostics.")]


def doctor(path: Root = Path("."), json_output: Json = False):
    """Check Python, uv and project build prerequisites."""
    run("doctor", path, json_output)


def inspect(path: Root = Path("."), json_output: Json = False):
    """Read project configuration without importing the application."""
    run("inspect", path, json_output)


def features(path: Root = Path("."), json_output: Json = False):
    """Compare configured capabilities with available additions."""
    run("features", path, json_output)
