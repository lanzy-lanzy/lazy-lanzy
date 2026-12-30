"""Security diagnostics must stay offline, value-free and fail closed."""

import json
import secrets

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli, security_runtime


def run(*args, code=0):
    result = CliRunner().invoke(cli.app, list(map(str, args)))
    assert result.exit_code == code, (result.output, result.exception)
    return result.stdout


@pytest.mark.parametrize("starter", ["django-labb", "django-rest-api", "django-portfolio"])
def test_security_review(tmp_path, starter, monkeypatch):
    args = ["--module", "tickets"] if starter == "django-labb" else []
    run("init", "studio", "--template", starter, "-o", tmp_path, "--yes", *args)
    root = tmp_path / "studio"
    path = ["-p", root]
    assert "cannot certify" in run("security", "check", *path)
    grants = run("security", "permissions", *path)
    if args:
        assert "tickets.export_ticket" in grants
    for name in (
        "SECRET_KEY",
        "ALLOWED_HOSTS",
        "DEBUG",
        "TRUSTED_PROXY_IPS",
        "BEHIND_TLS_PROXY",
        "CSRF_TRUSTED_ORIGINS",
    ):
        monkeypatch.delenv("DJANGO_" + name, raising=False)
    report = ["security", "report", "--production", "--json", *path]
    result = json.loads(run(*report, code=1))
    assert result["unavailable"] and not result["failures"]
    secret = secrets.token_urlsafe(64)
    monkeypatch.setenv("DJANGO_SECRET_KEY", secret)
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "example.com")
    assert json.loads(run(*report))["ok"]
    monkeypatch.setenv("DJANGO_BEHIND_TLS_PROXY", "true")
    assert "DJANGO_TRUSTED_PROXY_IPS" in run(*report, code=1)
    monkeypatch.setenv("DJANGO_TRUSTED_PROXY_IPS", "192.0.2.1")
    run("security", "check", "--production", *path)
    production = root / "config/settings/production.py"
    with production.open("a") as stream:
        stream.write(f'\nDEBUG = True\nSECRET_KEY = "{secret}"\nraise RuntimeError()\n')
    output = run(*report, code=1)
    assert secret not in output and json.loads(output)["failures"]


@pytest.mark.parametrize(
    "name,value",
    [
        ("DJANGO_SECRET_KEY", "x" * 64),
        ("DJANGO_ALLOWED_HOSTS", "*"),
        ("DJANGO_ALLOWED_HOSTS", "example.com:8080"),
        ("DJANGO_DEBUG", "on"),
        ("DJANGO_CSRF_TRUSTED_ORIGINS", "http://example.com"),
        ("DJANGO_CSRF_TRUSTED_ORIGINS", "https://*.example.com"),
        ("DJANGO_TRUSTED_PROXY_IPS", "0.0.0.0/0"),
    ],
)
def test_invalid_inputs(name, value):
    assert name in security_runtime.production_errors({name: value})


def test_report_detects_policy_and_middleware_changes(tmp_path):
    run("init", "studio", "--module", "tickets", "-o", tmp_path, "--yes")
    root = tmp_path / "studio"
    for rel, before, after in [
        ("config/settings/base.py", "CsrfViewMiddleware", "Disabled"),
        ("apps/core/access.py", "return rows.none()", "return rows"),
        ("apps/tickets/views.py", '@protected("change")', "@protected()"),
        ("config/security.py", "WINDOW = 300", "WINDOW = 1"),
    ]:
        file = root / rel
        original = file.read_text(encoding="utf8")
        file.write_text(original.replace(before, after), encoding="utf8")
        result = run("security", "report", "--json", "-p", root, code=1)
        assert json.loads(result)["failures"]
        file.write_text(original, encoding="utf8")
