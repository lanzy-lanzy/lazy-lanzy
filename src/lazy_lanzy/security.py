"""Offline policy review. Do not import project code or print user-controlled settings."""

import ast
import json
import os
from pathlib import Path

import typer

from . import ai, config, diagnostics, security_runtime, validator
from .generator import scaffold_environment
from .inspection import load_manifest

app = typer.Typer(help="Review scaffold security, deployment inputs and declared grants.")
SCOPE = (
    "Static scaffold checks only. No project execution, .env loading, live grants, "
    "network or dependency scans. Results cannot certify application security."
)


def inspect_project(root, production):
    failures, advice, unavailable, permissions = [], [], [], []
    root = root.resolve()
    try:
        state = ai.inspect(root)
        m = load_manifest(root)
        if m.template_version != config.TEMPLATE_VERSIONS.get(m.template_id):
            failures.append("Review the template upgrade before checking this version.")
        permissions = state["permissions"]
        if m.dashboard:
            issues = set()
            ai.check_access(root, issues)
            for key, model in state["modules"].items():
                ai.check_module(root, key, model, m.raw["modules"][key], issues)
            if issues:
                failures.append("Review dashboard grants, record visibility and CSV allowlists.")
            policy = ai.read(root, "apps/core/access.py")
            expected = scaffold_environment().get_template("django_labb/apps/core/access.py")
            if ast.dump(ast.parse(policy)) != ast.dump(ast.parse(expected.render())):
                failures.append("Review changes to the shared record policy.")
        if state["api"]["rest_starter"]:
            permissions.append("items: authenticated owner only")
            views = ast.unparse(ast.parse(ai.read(root, "apps/items/views.py")))
            if not all(
                part in views
                for part in (
                    "permissions.IsAuthenticated,",
                    "filter(owner=user)",
                    "save(owner=self.request.user)",
                )
            ):
                failures.append("Restore authenticated owner scope for API items.")
        runtime = ai.read(root, "config/security.py")
        if ast.dump(ast.parse(runtime)) != ast.dump(
            ast.parse(Path(security_runtime.__file__).read_text(encoding="utf8"))
        ):
            failures.append("Review changes to request guards and production validation.")
        base = ai.assignments(ast.parse(ai.read(root, "config/settings/base.py")))
        middleware = ast.literal_eval(base["MIDDLEWARE"])
        for name in ("security.SecurityMiddleware", "csrf.CsrfViewMiddleware"):
            if "django.middleware." + name not in middleware:
                failures.append(f"Restore {name}.")
        for name in (
            "sessions.middleware.SessionMiddleware",
            "auth.middleware.AuthenticationMiddleware",
        ):
            if "django.contrib." + name not in middleware:
                failures.append(f"Restore {name}.")
        for mode in ("development", "production"):
            source = ai.read(root, f"config/settings/{mode}.py")
            tree = ast.parse(source)
            flags = ai.assignments(tree)
            if ast.unparse(flags["MIDDLEWARE"]) != "['config.security.RequestGuard', *MIDDLEWARE]":
                failures.append(f"Restore the {mode} request guard.")
            if "DJANGO_PUBLIC_SIGNUP" not in ast.unparse(flags["PUBLIC_SIGNUP"]):
                failures.append(f"Require explicit signup in {mode}.")
        report = validator.CheckReport(root, m)
        validator._check_production_settings(report, tree, source)
        if report.errors:
            failures.append("Restore production debug, HTTPS, secure cookie and header settings.")
        expected = (
            scaffold_environment()
            .get_template(m.template_id.replace("-", "_") + "/config/settings/production.py")
            .render(dashboard=m.dashboard)
        )
        expected_tree = ast.parse(expected)
        expected_flags = ai.assignments(expected_tree)

        def proxy_rules(module):
            return [
                ast.dump(n)
                for n in ast.walk(module)
                if isinstance(n, (ast.If, ast.Assign, ast.AnnAssign))
                and "SECURE_PROXY_SSL_HEADER" in ast.unparse(n)
            ]

        if proxy_rules(tree) != proxy_rules(expected_tree):
            failures.append("Restore the trusted proxy boundary.")
        for key in (
            "SECRET_KEY",
            "ALLOWED_HOSTS",
            "TRUSTED_PROXY_IPS",
            "PUBLIC_SIGNUP",
            "LOGGING",
            "CSRF_TRUSTED_ORIGINS",
        ):
            if ast.dump(flags[key]) != ast.dump(expected_flags[key]):
                failures.append(f"Review production {key} configuration.")
        if not any(
            ast.dump(node) == ast.dump(check)
            for node in tree.body
            for check in expected_tree.body
            if isinstance(check, ast.For)
        ):
            failures.append("Restore production environment validation.")
    except ai.FAILURES:
        unavailable.append("Scaffold inspection incomplete. Review project files and settings.")
        failures.append("Required security controls could not be verified.")
    if not (root / "uv.lock").is_file():
        advice.append("Create and review uv.lock before deployment.")
    advice.append("Run dependency audits and verify shared throttling across workers.")
    if os.getenv("DJANGO_PUBLIC_SIGNUP", "").strip().lower() in security_runtime.TRUE:
        advice.append("Public signup requested. Review enrollment and default grants.")
    if production:
        for key in security_runtime.production_errors(os.environ):
            if key not in os.environ:
                unavailable.append(f"Missing process environment variable {key}.")
            else:
                failures.append(f"Unsafe production value for {key}.")
    else:
        unavailable.append("Production environment not evaluated. Use --production.")
    return {
        "ok": not failures and not (production and unavailable),
        "production": production,
        "scope": SCOPE,
        "permissions": permissions,
        "failures": failures,
        "recommendations": advice,
        "unavailable": unavailable,
    }


def display(path, production, structured, grants=False):
    result = inspect_project(path, production)
    if structured:
        typer.echo(json.dumps(result, indent=2))
    else:
        typer.echo(
            "Security review passed" if result["ok"] else "Security review incomplete or failed"
        )
        typer.echo(SCOPE)
        if grants:
            typer.echo(
                "Expected permissions · view plus the action grant, scoped to visible records"
            )
            for grant in result["permissions"]:
                typer.echo(f"  {grant}")
        for key in ("failures", "recommendations", "unavailable"):
            for item in result[key]:
                typer.echo(f"{key.title()} · {item}")
    if not result["ok"]:
        raise typer.Exit(1)


@app.command()
def check(
    path: diagnostics.Root = Path("."),
    production: bool = False,
    json_output: diagnostics.Json = False,
):
    """Check browser protections and optionally the production process environment."""
    display(path, production, json_output)


@app.command()
def permissions(path: diagnostics.Root = Path("."), json_output: diagnostics.Json = False):
    """List expected grants without querying user accounts."""
    display(path, False, json_output, True)


@app.command()
def report(
    path: diagnostics.Root = Path("."),
    production: bool = False,
    json_output: diagnostics.Json = False,
):
    """Report checks, limitations and permissions without disclosing values."""
    display(path, production, json_output, True)
