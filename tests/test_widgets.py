"""Widget contracts, static inspection and project-owned configuration."""

import json

import pytest
from typer.testing import CliRunner

from lazy_lanzy.cli import app
from lazy_lanzy.widget_schema import CATALOG, loads, preset, validate


def run(*args, ok=True):
    res = CliRunner().invoke(app, list(map(str, args)))
    assert (res.exit_code == 0) == ok, res.output
    return res.output


def test_widget_commands(tmp_path):
    assert len(json.loads(run("widgets", "--json"))["widgets"]) == len(CATALOG) == 8
    run("init", "studio", "--yes", "--dashboard", "--preset", "blank", "-o", tmp_path)
    root = tmp_path / "studio"
    paths = ["--path", root]
    page = root / "config/pages/overview.json"
    before = page.read_bytes()
    assert not loads(before)["widgets"]
    assert not loads((page.parent / "analytics.json").read_bytes())["widgets"]
    run("add", "crud", "projects", *paths)
    args = [
        "add",
        "widget",
        "stat-card",
        "--title",
        "Total projects",
        "--module",
        "projects",
        "--page",
        "overview",
        "--span",
        "4",
        *paths,
    ]
    lock = page.with_suffix(".lock")
    lock.mkdir()
    run(*args, ok=False)
    assert page.read_bytes() == before
    lock.rmdir()
    run(*args, "--dry-run")
    assert page.read_bytes() == before
    run(*args)
    assert loads(page.read_bytes())["widgets"][0]["id"] == "total-projects"
    run(*args, ok=False)
    run("add", "page", "../outside", "--blank", *paths, ok=False)
    run("add", "page", "reports", "--blank", *paths)
    run("add", "page", "reports", "--blank", *paths, ok=False)
    for kind in CATALOG:
        run("add", "widget", kind, "--page", "reports", "--title", kind, *paths)
    run("docs", *paths)
    docs = {p: p.read_bytes() for p in root.rglob("*.md")}
    assert root / "docs/WIDGET_GUIDE.md" in docs
    run("docs", *paths)
    assert all(p.read_bytes() == body for p, body in docs.items())
    run("check", "--strict", *paths)
    page.write_text('{"version":1,"version":2}', encoding="utf8")
    assert "duplicate" in run("check", "--strict", *paths, ok=False)


@pytest.mark.parametrize(
    "args",
    [["--no-dashboard"], ["--template", "django-portfolio"], ["--template", "django-rest-api"]],
)
def test_invalid_preset(tmp_path, args):
    run("init", "studio", "--yes", "--preset", "blank", *args, "-o", tmp_path, ok=False)
    assert not (tmp_path / "studio").exists()


@pytest.mark.parametrize(
    "patch",
    [
        {"source": {"operation": "raw"}},
        {"source": {"module": "unregistered"}},
        {"source": {"limit": 51}},
        {"source": {"fields": ["secret"]}},
        {"permission": "any"},
        {"span": True},
        {"span": {"mobile": 12}},
        {"span": 13},
        {"type": "python"},
        {"template": "custom.html"},
        {"sql": "SELECT *"},
        {"id": "../secret"},
    ],
)
def test_invalid_widget(patch):
    page = preset("overview")
    page["widgets"][-1].update(patch)
    with pytest.raises(ValueError):
        validate(page, {})


def test_responsive():
    page = preset("overview")
    page["widgets"][0]["span"] = dict(mobile=12, tablet=8, desktop=4)
    validate(page, {})
    page["version"] = 2
    with pytest.raises(ValueError, match="version"):
        validate(page, {})
