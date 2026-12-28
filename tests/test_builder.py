"""Release checks for feature plans, diagnostics and terminal interaction."""

import io
import json

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli, diagnostics
from lazy_lanzy.components import CATALOG, Component, resolve
from lazy_lanzy.errors import UsageError
from lazy_lanzy.ui.builder import choose_features
from lazy_lanzy.ui.console import make_ui
from lazy_lanzy.ui.prompts import GO_BACK

runner = CliRunner()


def invoke(*args, code=0, **kwargs):
    result = runner.invoke(cli.app, list(args), **kwargs)
    assert result.exit_code == code, (result.output, result.exception)
    return result.output


@pytest.mark.parametrize(
    "preset,extras",
    [
        ("minimal", []),
        ("standard", ["--no-dashboard"]),
        ("custom", ["--component", "authentication", "--no-tests", "--no-docs"]),
        ("advanced", ["--preset", "blank", "--module", "tasks", "--layouts", "roles"]),
        ("minimal", ["--template", "django-portfolio"]),
        ("minimal", ["--template", "django-rest-api"]),
    ],
)
def test_preview_parity(tmp_path, preset, extras):
    args = ["init", "sample", "-o", str(tmp_path), "--feature-preset", preset, *extras]
    plan = json.loads(invoke(*args, "--json"))
    assert not list(tmp_path.iterdir())
    assert set(plan["automatic"]) == set(plan["reasons"])
    invoke(*args, "--yes")
    root = tmp_path / "sample"
    assert (
        sorted(f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file())
        == plan["files"]
    )
    invoke("check", "--strict", str(root))
    if preset in ("standard", "custom"):
        assert "dashboard" not in plan["resolved"]
        if preset == "standard":
            invoke("docs", "--path", str(root))
            for path in ("AGENTS.md", "docs/SECURITY.md", "docs/PROJECT_OVERVIEW.md", "README.md"):
                contents = (root / path).read_text(encoding="utf8")
                assert "/login/" in contents
                assert (
                    "admin only" not in contents and "No other authentication pages" not in contents
                )
        assert not any("widgets" in p or "dashboard" in p for p in plan["files"])
        assert "templates/registration/login.html" in plan["files"]
        assert ("tests/test_signin.py" in plan["files"]) == (preset == "standard")
    current = json.loads(invoke("inspect", "--json", "--path", str(root)))
    assert set(current["installed"]) == set(plan["resolved"])
    assert not set(current["available"]).intersection(current["installed"])


def test_missing_dependency_and_conflict(tmp_path, monkeypatch):
    monkeypatch.setitem(CATALOG, "docs", Component("broken", ("absent",)))
    with pytest.raises(UsageError, match="absent"):
        resolve(["docs"])
    error = json.loads(
        invoke(
            "init",
            "sample",
            "-o",
            str(tmp_path),
            "--json",
            "--component",
            "rest-api,dashboard",
            code=2,
        )
    )
    assert error["exit_code"] == 2 and "does not support" in error["message"]
    assert not list(tmp_path.iterdir())


def test_inspection_states(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostics.shutil, "which", lambda name: None)
    assert json.loads(invoke("doctor", "--path", str(tmp_path), "--json", code=1))["fixes"]
    for cmd in ("inspect", "features"):
        assert (
            json.loads(invoke(cmd, "--path", str(tmp_path), "--json", code=2))["status"]
            == "unavailable"
        )
    invoke("init", "example", "--dashboard", "--yes", "-o", str(tmp_path))
    root = tmp_path / "example"
    opts = ["--path", str(root), "--json"]
    assert json.loads(invoke("inspect", *opts))["modules"] == {}
    invoke("add", "crud", "projects", "--path", str(root))
    report = json.loads(invoke("features", *opts))
    assert "crud" in report["installed"]
    assert json.loads(invoke("inspect", *opts))["modules"] == {"projects": "Project"}
    (root / "config/crud.json").write_text("invalid")
    assert "inspection_unavailable" in invoke("inspect", *opts, code=2)


@pytest.mark.parametrize("width", [26, 80])
def test_key_navigation(width):
    ui = make_ui(width=width, stdout_file=io.StringIO(), stderr_file=io.StringIO())

    def pick(*keys):
        return choose_features(ui, "django-labb", [], resolve, [], reader=iter(keys).__next__)

    selection, values = pick("/", *"auth", "enter", " ", "u", " ", "?", "enter")
    assert values == ["authentication"]
    assert "dashboard" not in selection.resolved
    assert pick("down", "up", "1", "left")[0] is GO_BACK
    with pytest.raises(KeyboardInterrupt):
        pick("esc")


def test_plain_back_and_search(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    args = [
        "init",
        "demo",
        "--plain",
        "--no-install",
        "-o",
        str(tmp_path),
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
    ]
    invoke(*args, input="1\nminimal\n/auth\nauthentication\nback\nminimal\ndone\ny\n")
    assert (tmp_path / "demo/templates/registration/login.html").exists()
    invoke(*args, input="1\nstandard\ncancel\n", code=130)
