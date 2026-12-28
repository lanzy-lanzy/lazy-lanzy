"""Interaction and staging contracts for the application builder."""

import io
import json
from dataclasses import replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.ui.console import make_ui
from lazy_lanzy.ui.prompts import SelectChoice, select_option
from lazy_lanzy.validator import check_project

runner = CliRunner()
example = Path(__file__).parents[1] / "src/lazy_lanzy/examples/tickets.json"


@pytest.mark.parametrize("width", [26, 60, 120])
def test_one_list_per_selection(width):
    buf = io.StringIO()
    ui = replace(make_ui(width=width, stdout_file=buf, no_color=True), interactive_stdout=True)
    keys = iter(["down", "up", "down", "down", "1", "down", "enter"])
    choices = [
        SelectChoice(name, name, "Long description " * 10)
        for name in ("Starter", "Portfolio", "API")
    ]
    assert select_option(ui, "Template", choices, key_reader=lambda: next(keys)) == "Portfolio"
    output = buf.getvalue()
    assert output.count("(default)") == 1
    assert output.count("Long") == 30
    assert "\x1b[J" not in output
    for frame in output.split("\r")[1:-1]:
        assert len(frame) < width


def test_plain_dashboard_builder(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    args = [
        "init",
        "site",
        "-o",
        str(tmp_path),
        "--plain",
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
        "--docs",
        "--tests",
        "--no-install",
    ]
    answers = [
        "1",
        "advanced",
        "done",
        "2",
        "2",
        "module",
        "projects",
        "standard",
        "",
        "module",
        "tickets",
        "schema",
        str(example),
        "page",
        "team-reports",
        "widget",
        "team-reports",
        "data-table",
        "tickets",
        "Team tickets",
        "3",
        "layouts",
        "roles",
        "home",
        "public",
        "done",
    ]

    def run(confirmed):
        return runner.invoke(cli.app, args, input="\n".join([*answers, confirmed, ""]))

    assert run("n").exit_code == 130
    assert not list(tmp_path.iterdir())
    result = run("y")
    assert result.exit_code == 0, result.output
    assert result.output.count("Django Portfolio") == 1
    assert "lazy-lanzy add crud projects" not in result.output
    root = tmp_path / "site"
    manifest = load_manifest(root)
    assert manifest.dashboard_theme == "glass" and manifest.raw["options"]["preset"] == "blank"
    assert set(manifest.raw["modules"]) == {"projects", "tickets"}
    page = json.loads((root / "config/pages/team-reports.json").read_text())
    assert page["widgets"][0]["source"] == {"module": "tickets"}
    assert page["widgets"][0]["span"] == 6
    assert "config/pages/team-reports.json" in manifest.scaffold_files
    assert "tickets.export_ticket" in (root / "docs/DASHBOARD_GUIDE.md").read_text(encoding="utf8")
    settings = (root / "config/settings/base.py").read_text()
    assert 'DASHBOARD_LAYOUTS = "roles"' in settings and '"DJANGO_PUBLIC_LANDING", "1"' in settings
    assert check_project(root, manifest, strict=True).ok


def test_automated_setup(tmp_path):
    args = [
        "init",
        "app",
        "--yes",
        "-o",
        str(tmp_path),
        "--module",
        "projects",
        "--module",
        f"tickets={example}",
        "--no-docs",
        "--no-tests",
    ]
    for extra in (
        ["--layouts", "unknown"],
        ["--module", "projects"],
        ["--no-dashboard"],
        ["--template", "django-rest-api"],
        ["--module", "broken=missing.json"],
    ):
        assert runner.invoke(cli.app, [*args, *extra]).exit_code != 0
        assert not list(tmp_path.iterdir())
    result = runner.invoke(cli.app, [*args, "--public-landing", "--layouts", "fixed"])
    assert result.exit_code == 0, result.output
    root = tmp_path / "app"
    assert (root / "apps/tickets/table_config.py").exists()
    assert not (root / "tests").exists() and not (root / "AGENTS.md").exists()
    assert check_project(root, load_manifest(root), strict=True).ok
    assert runner.invoke(cli.app, [*args, "--force"]).exit_code != 0


def test_guided_add(tmp_path, monkeypatch):
    root = tmp_path / "studio"
    assert (
        runner.invoke(
            cli.app, ["init", "studio", "--dashboard", "--yes", "-o", str(tmp_path)]
        ).exit_code
        == 0
    )
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)

    def run(answers, *flags):
        result = runner.invoke(
            cli.app, ["add", *flags, "--path", str(root)], input="\n".join([*answers, ""])
        )
        assert result.exit_code == 0, (result.output, result.exception)
        return result.output

    def snapshot():
        return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}

    before = snapshot()
    fields = [
        "tickets",
        "build",
        "subject",
        "140",
        "y",
        "priority",
        "choice",
        "y",
        "low,normal,high",
        "y",
        "due_date",
        "date",
        "n",
        "n",
        "1,2,3",
        "1",
        "3,1",
        "all",
        "1,2",
        "Ticket",
    ]
    assert "EXPORT_FIELDS" in run(["module", *fields], "--dry-run")
    cancelled = run([*fields, "n"], "crud")
    assert "Review module" in cancelled and "No files were changed" in cancelled
    assert "0001_initial.py" not in cancelled
    run(["page", "reports", "n"])
    assert snapshot() == before
    run(["module", *fields, "y"])
    schema = load_manifest(root).raw["modules"]["tickets"]["schema"]
    assert schema["fields"]["priority"]["choices"] == ["low", "normal", "high"]
    assert schema["table"]["sort"] == ["due_date", "subject"]
    assert schema["export_fields"] == ["subject", "priority"]
    run(["page", "reports", "y"])
    before = snapshot()
    widget = ["widget", "reports", "data-table", "tickets", "Tickets", "1"]
    run(widget, "--dry-run")
    run([*widget, "n"])
    assert snapshot() == before
    run([*widget, "y"])
    data = json.loads((root / "config/pages/reports.json").read_text())
    assert data["widgets"][0]["source"]["module"] == "tickets"
    assert runner.invoke(cli.app, ["docs", "--path", str(root)]).exit_code == 0
    assert check_project(root, load_manifest(root), strict=True).ok


def test_undo_and_review(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    args = [
        "init",
        "undo-app",
        "--template",
        "django-labb",
        "-o",
        str(tmp_path),
        "--plain",
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
        "--dashboard-theme",
        "glass",
        "--preset",
        "blank",
        "--no-docs",
        "--no-tests",
        "--no-install",
    ]
    result = runner.invoke(
        cli.app, args, input="page\nextra\nreview\nundo\nhome\npublic\nundo\ndone\ny\n"
    )
    assert result.exit_code == 0, result.output
    root = tmp_path / "undo-app"
    assert "Current choices" in result.output
    assert not (root / "config/pages/extra.json").exists()
    assert '"DJANGO_PUBLIC_LANDING", ""' in (root / "config/settings/base.py").read_text()
