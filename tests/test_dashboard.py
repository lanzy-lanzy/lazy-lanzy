"""Dashboard generation, compatibility and managed guidance."""

import json

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli, config
from lazy_lanzy.docs_generator import USER_END, apply_docs_plan, plan_project_docs
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.validator import check_project

runner = CliRunner()


def create(tmp_path, *args, answers=None):
    result = runner.invoke(
        cli.app, ["init", "workspace", "-o", str(tmp_path), *args], input=answers
    )
    assert result.exit_code == 0, result.output
    return tmp_path / "workspace"


@pytest.mark.parametrize("style", config.SUPPORTED_DASHBOARD_THEMES)
@pytest.mark.parametrize("extras", [True, False])
def test_dashboard(tmp_path, style, extras):
    flags = [] if extras else ["--no-docs", "--no-tests"]
    root = create(tmp_path, "--dashboard-theme", style.upper(), "--yes", *flags)
    manifest = load_manifest(root)
    assert manifest.dashboard and manifest.dashboard_theme == style
    assert (root / "templates/core/components.html").is_file()
    readme = (root / "README.md").read_text(encoding="utf8")
    assert "/components/" in readme
    assert "/register/" in readme and "DJANGO_PUBLIC_LANDING" in readme
    assert "All three example pages are public" not in readme
    assert "DASHBOARD_SHOWCASE" not in (root / "config/settings/production.py").read_text()
    assert "DASHBOARD_SHOWCASE" in (root / "config/settings/development.py").read_text()
    assert config.DASHBOARD_FILES | config.AUTH_FILES | config.ROLE_FILES <= set(
        manifest.scaffold_files
    )
    assert (root / "tests/test_roles.py").is_file() == extras
    assert "Dashboard Manager" in readme
    assert (root / "tests/test_accounts.py").is_file() == extras
    assert (root / "tests").exists() == extras
    guide = root / "docs/DASHBOARD_GUIDE.md"
    assert guide.exists() == extras
    if extras:
        ui = (root / "docs/UI_GUIDELINES.md").read_text(encoding="utf8")
        assert "no theme switcher" not in ui and "dashboard.css" in ui
        assert "No theme toggle" not in ui
    assert f'data-dashboard-style="{style}"' in (root / "templates/base.html").read_text()
    catalog = json.loads((root / "design/themes.json").read_text())
    assert catalog["dashboardStyle"] == list(config.SUPPORTED_DASHBOARD_THEMES)
    switcher = (root / "templates/cotton/components/theme_switcher.html").read_text()
    css = (root / "static/css/dashboard.css").read_text()
    for theme in config.SUPPORTED_DASHBOARD_THEMES:
        assert switcher.count(f"swatch {theme}-preview") == 1
        if theme != config.DEFAULT_DASHBOARD_THEME:
            assert f'[data-dashboard-style="{theme}"]' in css
    assert check_project(root, manifest, strict=True).ok
    if not extras:
        apply_docs_plan(plan_project_docs(root, manifest))
        manifest = load_manifest(root)
    guide.write_text(
        guide.read_text(encoding="utf8")
        .replace(USER_END, "My note\n" + USER_END)
        .replace("Extending the dashboard", "Old heading"),
        encoding="utf8",
    )
    apply_docs_plan(plan_project_docs(root, manifest))
    assert "My note" in guide.read_text(encoding="utf8")
    assert len(plan_project_docs(root, manifest).unchanged) == 23
    assert check_project(root, manifest, strict=True).ok
    (root / "static/css/dashboard.css").unlink()
    report = check_project(root, manifest, strict=True)
    assert any("dashboard.css" in error.detail for error in report.errors)


@pytest.mark.parametrize(
    "flags", [["--dashboard-theme", "bento"], ["--no-dashboard", "--dashboard-theme", "glass"]]
)
def test_bad_flags(tmp_path, flags):
    result = runner.invoke(cli.app, ["init", "invalid-app", "-o", str(tmp_path), "--yes", *flags])
    assert result.exit_code == 2
    assert not (tmp_path / "invalid-app").exists()


def test_dashboard_prompt(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    root = create(
        tmp_path,
        "--template",
        "django-labb",
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
        "--no-install",
        "--docs",
        "--tests",
        answers="y\nwrong\nglass\nstandard\ndone\ny\n",
    )
    assert load_manifest(root).dashboard_theme == "glass"


def test_default_and_wiring(tmp_path):
    root = create(tmp_path, "--dashboard", "--yes")
    manifest = load_manifest(root)
    assert manifest.dashboard and manifest.dashboard_theme == "minimalist"
    base = root / "templates/base.html"
    base.write_text(base.read_text().replace("js/dashboard.js", "js/missing.js"))
    assert not check_project(root, manifest, strict=True).ok


def test_legacy_manifest(generated_project):
    path = generated_project / config.MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf8"))
    for key in ("dashboard", "dashboard_theme"):
        del data["options"][key]
    path.write_text(json.dumps(data), encoding="utf8")
    manifest = load_manifest(generated_project)
    assert not (generated_project / "templates/core/components.html").exists()
    assert "/components/" not in (generated_project / "apps/core/urls.py").read_text()
    assert not manifest.dashboard
    assert not (config.DASHBOARD_FILES | config.AUTH_FILES | config.ROLE_FILES).intersection(
        manifest.scaffold_files
    )
    assert check_project(generated_project, manifest, strict=True).ok


def test_previous_dashboard_template(tmp_path):
    root = create(tmp_path, "--dashboard", "--yes")
    path = root / config.MANIFEST_FILENAME
    data = json.loads(path.read_text(encoding="utf8"))
    data["template"]["version"] = "0.2.0"
    data["files"]["scaffold"].remove("templates/core/components.html")
    (root / "templates/core/components.html").unlink()
    path.write_text(json.dumps(data), encoding="utf8")
    report = check_project(root, load_manifest(root))
    assert not report.errors


def test_authentication_checks(tmp_path):
    root = create(tmp_path, "--dashboard", "--yes")
    manifest = load_manifest(root)
    views = root / "apps/core/views.py"
    views.write_text(views.read_text().replace("@login_required\n", "", 1))
    (root / "templates/accounts/login.html").unlink()
    report = check_project(root, manifest, strict=True)
    assert any("login_required on home" in e.detail for e in report.errors)
    assert any("accounts/login.html" in e.detail for e in report.errors)


def test_permission_guards(tmp_path):
    root = create(tmp_path, "--dashboard", "--yes")
    for path, permission in (("core/views", "ANALYTICS"), ("accounts/members", "MANAGE")):
        file = root / f"apps/{path}.py"
        file.write_text(
            file.read_text().replace(
                f"@permission_required({permission}, raise_exception=True)", ""
            )
        )
    report = check_project(root, load_manifest(root), strict=True)
    for view in ("analytics", "users", "update_user"):
        assert any(f"Missing permission guard on {view}" in e.detail for e in report.errors)


def test_ui_commands(tmp_path, monkeypatch):
    root = create(tmp_path, "--dashboard", "--yes")
    args = ["ui", "check", "--json", "--path", str(root)]
    assert json.loads(runner.invoke(cli.app, args).stdout) == {"ok": True, "issues": []}
    assert config.UI_FILES <= set(load_manifest(root).scaffold_files)
    (root / "templates/custom.html").write_text(
        '<c-ui.button variant="oops">Test</c-ui.button><c-ui.missing />'
        '<button><c-components.icon name="plus" /></button><b style="color:#fff">x</b>'
    )
    (root / "static/css/tokens.css").write_text("")
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 1
    errors = json.loads(result.stdout)["issues"]
    for term in ("unsupported", "unknown", "accessible name", "inline colors", "rebuild"):
        assert any(term in item for item in errors)
    preview = ["ui", "preview", "--path", str(root), "--port", "9001"]
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.production")
    assert runner.invoke(cli.app, preview).exit_code == 2
    monkeypatch.delenv("DJANGO_SETTINGS_MODULE")
    calls = []

    def run(cmd, cwd):
        calls.append((cmd, cwd))
        return type("Result", (), {"returncode": 0})

    monkeypatch.setattr(cli.ui_commands.subprocess, "run", run)
    assert runner.invoke(cli.app, preview).exit_code == 0
    assert calls[0][1] == root and "127.0.0.1:9001" in calls[0][0]


def test_ui_requires_dashboard(generated_project):
    assert not (generated_project / "design/COMPONENTS.md").exists()
    for command in ("check", "preview"):
        result = runner.invoke(cli.app, ["ui", command, "-p", str(generated_project)])
        assert result.exit_code == 2


def test_metric_guidance_and_static_checks(tmp_path):
    root = create(tmp_path, "--dashboard", "--yes")
    project = ["-p", str(root)]
    result = runner.invoke(cli.app, ["ai", "context", "--json", *project])
    metric = json.loads(result.output)["metric_card"]
    assert set(metric["guides"]) == config.METRIC_GUIDES
    assert "financial" in metric["options"]["variant"]
    assert "CARD_GUIDELINES.md" in (root / "AGENTS.md").read_text(encoding="utf8")
    report = root / "templates/core/example.html"
    report.write_text(
        '<c-dashboard.metric_card title="Value"\n format="currency" variant="wrong" />'
    )
    failed = runner.invoke(cli.app, ["ui", "check", *project])
    assert failed.exit_code == 1
    assert "currency format requires currency" in failed.output
    assert "unsupported metric variant" in failed.output
    assert runner.invoke(cli.app, ["ai", "validate", *project]).exit_code == 1
    report.write_text(
        '<c-dashboard.metric_card :value="total" format="currency" :currency="code" />'
    )
    assert runner.invoke(cli.app, ["ui", "check", *project]).exit_code == 0
    (root / "design/CARD_GUIDELINES.md").unlink()
    assert runner.invoke(cli.app, ["ui", "check", *project]).exit_code == 1
