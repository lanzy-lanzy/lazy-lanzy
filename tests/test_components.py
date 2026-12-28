"""Component graph, multi-select interaction, previews and release upgrades."""

import io
import json
from dataclasses import replace

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli
from lazy_lanzy.components import CATALOG, Component, resolve
from lazy_lanzy.errors import UsageError
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.ui.console import make_ui
from lazy_lanzy.ui.prompts import SelectChoice, select_many
from lazy_lanzy.upgrade import plan_upgrade

runner = CliRunner()


def test_catalog_and_transitive_closure():
    result = runner.invoke(cli.app, ["components", "--json"])
    assert result.exit_code == 0, result.output
    assert [entry["id"] for entry in json.loads(result.output)] == list(CATALOG)
    for key in CATALOG:
        plan = resolve([key, key])
        assert plan.requested == (key,)
        assert len(set(plan.resolved)) == len(plan.resolved)
        for dep in plan.resolved:
            assert set(CATALOG[dep].requires) <= set(plan.resolved[: plan.resolved.index(dep)])
    assert resolve(["jwt"]).template == "django-rest-api"
    assert resolve(["contact-inbox"]).template == "django-portfolio"
    plan = resolve(["role-defaults", "public-landing", "crud"])
    assert {
        "dashboard",
        "roles",
        "permissions",
        "authentication",
        "widgets",
        "widget-editor",
    } <= set(plan.automatic)
    assert "personal-layouts" not in plan.resolved


def test_cycle(monkeypatch):
    monkeypatch.setitem(CATALOG, "dashboard", Component("Loop", ("crud",)))
    with pytest.raises(UsageError, match="Circular"):
        resolve(["crud"])


def test_selection_recovery_and_cancel():
    stream = io.StringIO()
    ui = replace(
        make_ui(width=34, stdout_file=stream, stderr_file=stream, no_color=True),
        interactive_stdout=True,
    )
    choices = [SelectChoice(k, k) for k in ("dashboard", "portfolio", "public-landing")]

    def pick(*keys):
        events = iter(keys)
        return select_many(
            ui, "Select features", choices, validate=resolve, key_reader=lambda: next(events)
        )

    plan = pick(" ", "down", " ", "enter", " ", "down", " ", "enter")
    assert plan.requested == ("dashboard", "public-landing")
    assert stream.getvalue().count("Select features") == 2
    assert stream.getvalue().count("  2. portfolio") == 1
    assert "does not support" in " ".join(stream.getvalue().split())
    with pytest.raises(KeyboardInterrupt):
        pick("1", "esc")


@pytest.mark.parametrize(
    "args",
    [
        ["--component", "portfolio,dashboard"],
        ["--component", "rest-api,portfolio"],
        ["--component", "openapi", "--template", "django-labb"],
        ["--component", "unknown"],
        ["--component", "crud"],
        ["--component", "widgets", "--no-dashboard"],
        ["--component", "tests", "--no-tests"],
        ["--component", "install", "--no-install"],
        ["--template", "django-portfolio", "--template", "django-rest-api"],
        ["--component", "personal-layouts", "--layouts", "fixed"],
    ],
)
def test_conflicts_write_nothing(tmp_path, args):
    result = runner.invoke(
        cli.app, ["init", "site", "--yes", "-o", str(tmp_path / "missing"), *args]
    )
    assert result.exit_code == 2, result.output
    assert not list(tmp_path.iterdir())


def test_plan_matches_project(tmp_path):
    args = [
        "init",
        "studio",
        "-o",
        str(tmp_path),
        "--component",
        "public-landing,role-defaults",
        "--component",
        "crud",
        "--module",
        "tickets",
        "--no-tests",
    ]
    preview = runner.invoke(cli.app, [*args, "--json"])
    plan = json.loads(preview.output)
    assert plan["template"] == "django-labb" and plan["layouts"] == "roles"
    assert "authentication" in plan["automatic"]
    assert "tests" not in plan["resolved"]
    human = runner.invoke(cli.app, [*args, "--dry-run", "--lock", "--install"])
    assert human.exit_code == 0 and "Preview only" in human.output
    assert not list(tmp_path.iterdir())
    created = runner.invoke(cli.app, [*args, "--yes"])
    assert created.exit_code == 0, created.output
    root = tmp_path / "studio"
    assert (root / "apps/tickets/table_config.py").is_file()
    assert not (root / "tests").exists()
    assert "Initial components" in (root / "AGENTS.md").read_text(encoding="utf8")
    assert runner.invoke(cli.app, ["docs", "--path", str(root)]).exit_code == 0
    assert load_manifest(root).raw["components"]["resolved"] == sorted(plan["resolved"])
    assert runner.invoke(cli.app, [*args, "--dry-run"]).exit_code != 0
    assert runner.invoke(cli.app, ["check", "--strict", str(root)]).exit_code == 0


def test_plain_multi(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    args = [
        "init",
        "studio",
        "-o",
        str(tmp_path),
        "--plain",
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
        "--no-install",
        "--no-docs",
        "--tests",
    ]
    result = runner.invoke(
        cli.app,
        args,
        input="2,3\n1\nminimal\npublic-landing,crud,role-defaults\ndone\n1\n2\ntickets\n1\n\ndone\ny\n",
    )
    assert result.exit_code == 0, result.output
    assert result.output.count("Django Portfolio") == 1
    root = tmp_path / "studio"
    assert load_manifest(root).dashboard
    assert (root / "apps/tickets/models.py").exists()
    assert 'DASHBOARD_LAYOUTS = "roles"' in (root / "config/settings/base.py").read_text()


def test_upgrade_071_preserves_app(tmp_path):
    args = [
        "init",
        "studio",
        "-o",
        str(tmp_path),
        "--yes",
        "--layouts",
        "shared",
        "--module",
        "notes",
    ]
    assert runner.invoke(cli.app, args).exit_code == 0
    root = tmp_path / "studio"
    data = load_manifest(root).raw
    data.pop("components")
    data["template"]["version"] = data["generator"]["version"] = "0.7.1"
    (root / ".lazy-lanzy.json").write_text(json.dumps(data))
    before = {
        f: f.read_bytes()
        for f in root.rglob("*")
        if f.is_file() and f.suffix in (".py", ".html", ".json") and f.name != ".lazy-lanzy.json"
    }
    plan = plan_upgrade(root)
    assert not plan.conflicts
    plan.apply()
    assert all(f.read_bytes() == old for f, old in before.items())
    assert not plan_upgrade(root).updates
    assert runner.invoke(cli.app, ["check", "--strict", str(root)]).exit_code == 0
