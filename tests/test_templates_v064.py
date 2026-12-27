"""Generation, validation, docs, and CLI tests for v0.6.4 templates."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from lazy_lanzy import cli
from lazy_lanzy.inspection import load_manifest

runner = CliRunner(env={"NO_COLOR": "1", "TERM": "dumb"})


def test_templates_lists_all_three_available_presets() -> None:
    res = runner.invoke(cli.app, ["templates"])
    assert res.exit_code == 0, res.output
    for tid in ("django-labb", "django-portfolio", "django-rest-api"):
        assert tid in res.output

    js = runner.invoke(cli.app, ["templates", "--json"])
    assert js.exit_code == 0, js.output
    payload = json.loads(js.output)
    assert [item["id"] for item in payload["available"]] == [
        "django-labb",
        "django-portfolio",
        "django-rest-api",
    ]


def test_django_portfolio_generation_check_and_docs(tmp_path: Path) -> None:
    res = runner.invoke(
        cli.app,
        [
            "init",
            "studio-folio",
            "--template",
            "django-portfolio",
            "--yes",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "seed_portfolio" in res.output
    assert "/projects/" in res.output

    root = tmp_path / "studio-folio"
    manifest = load_manifest(root)
    assert manifest.template_id == "django-portfolio"
    assert manifest.dashboard is False
    assert (root / "apps/portfolio/models.py").is_file()
    assert (root / "apps/portfolio/management/commands/seed_portfolio.py").is_file()
    assert (root / "static/css/portfolio.css").is_file()
    guide = (root / "AGENTS.md").read_text(encoding="utf8")
    for expected in ("seed_portfolio", "ContactMessage", "/projects/", "/writing/"):
        assert expected in guide
    assert "SimpleJWT" not in guide and "labb build" in guide
    assert (root / "templates/portfolio/home.html").is_file()
    assert (root / "tests/test_portfolio.py").is_file()
    assert "seed_portfolio" in (root / "AGENTS.md").read_text(encoding="utf-8")

    check = runner.invoke(cli.app, ["check", "--strict", "--path", str(root)])
    assert check.exit_code == 0, check.output
    assert "PASS" in check.output

    docs = runner.invoke(cli.app, ["docs", "--path", str(root)])
    assert docs.exit_code == 0, docs.output
    assert "Documentation is up to date." in docs.output

    # Rejects --dashboard on django-portfolio
    bad = runner.invoke(
        cli.app,
        [
            "init",
            "bad-folio",
            "--template",
            "django-portfolio",
            "--dashboard",
            "--yes",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert bad.exit_code == 2
    assert "does not support --dashboard" in bad.output


def test_django_rest_api_generation_check_and_docs(tmp_path: Path) -> None:
    res = runner.invoke(
        cli.app,
        [
            "init",
            "acme-api",
            "--template",
            "django-rest-api",
            "--yes",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "/api/docs/" in res.output
    assert "/api/redoc/" in res.output
    assert "labb build" not in res.output

    root = tmp_path / "acme-api"
    manifest = load_manifest(root)
    assert manifest.template_id == "django-rest-api"
    assert manifest.dashboard is False
    assert not (root / "package.json").exists()
    assert not (root / "labb.yaml").exists()
    assert (root / "apps/api/urls.py").is_file()
    assert (root / "apps/common/exceptions.py").is_file()
    assert (root / "apps/accounts/views.py").is_file()
    assert (root / "apps/items/views.py").is_file()
    assert (root / "tests/test_api.py").is_file()
    assert "drf-spectacular" in (root / "AGENTS.md").read_text(encoding="utf-8")
    guide = "\n".join(path.read_text(encoding="utf8") for path in root.rglob("*.md"))
    for expected in ("SimpleJWT", "/api/v1/auth/me/", "/api/v1/items/", "CORS"):
        assert expected in guide
    for absent in ("labb build", "placeholder accounts", "no API endpoints", "seed_portfolio"):
        assert absent not in guide

    check = runner.invoke(cli.app, ["check", "--strict", "--path", str(root)])
    assert check.exit_code == 0, check.output
    assert "PASS" in check.output

    docs = runner.invoke(cli.app, ["docs", "--path", str(root)])
    assert docs.exit_code == 0, docs.output
    assert "Documentation is up to date." in docs.output

    # --no-tests and --no-docs work cleanly
    minimal = runner.invoke(
        cli.app,
        [
            "init",
            "slim-api",
            "--template",
            "django-rest-api",
            "--no-tests",
            "--no-docs",
            "--yes",
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert minimal.exit_code == 0, minimal.output
    slim_root = tmp_path / "slim-api"
    assert not (slim_root / "tests").exists()
    assert not (slim_root / "AGENTS.md").exists()
    slim_check = runner.invoke(cli.app, ["check", "--strict", "--path", str(slim_root)])
    assert slim_check.exit_code == 0, slim_check.output
