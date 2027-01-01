"""Explicit opt-in and safe installation of the appearance editor."""

from typer.testing import CliRunner

from lazy_lanzy import cli
from lazy_lanzy.theme_editor import ASSETS, HOOKS

runner = CliRunner()


def generate(tmp_path, *options):
    result = runner.invoke(cli.app, ["init", "studio", "-o", str(tmp_path), "--yes", *options])
    assert result.exit_code == 0, result.output
    return tmp_path / "studio"


def customize(root, *options):
    return runner.invoke(cli.app, ["ui", "customize", "-p", str(root), *options])


def test_opt_in_and_disable(tmp_path):
    root = generate(tmp_path, "--dashboard-theme", "paper")
    assert not any((root / rel).exists() for rel in ASSETS)
    settings = root / "templates/core/settings.html"
    settings.write_bytes(settings.read_bytes() + b"\r\n<!-- Local changes -->")
    original = {rel: (root / rel).read_bytes() for rel in HOOKS}
    assert b"custom-theme" not in original["templates/core/settings.html"]
    assert "6 files would change" in customize(root, "--dry-run").output
    assert all((root / rel).read_bytes() == data for rel, data in original.items())
    assert not any((root / rel).exists() for rel in ASSETS)
    assert customize(root).exit_code == 0
    assert all((root / rel).is_file() for rel in ASSETS)
    assert "0 files would change" in customize(root, "--dry-run").output
    assert customize(root).exit_code == 0
    assert settings.read_bytes().count(b"custom-theme.html") == 1
    assert customize(root, "--disable").exit_code == 0
    assert all((root / rel).read_bytes() == data for rel, data in original.items())
    assert customize(root).exit_code == 0


def test_asset_conflict_does_not_partially_install(tmp_path):
    root = generate(tmp_path, "--dashboard-theme", "grove")
    existing = root / "static/js/custom-theme.js"
    existing.write_bytes(b"// mine")
    result = customize(root)
    assert result.exit_code == 1 and "Preserving existing files" in result.output
    assert existing.read_bytes() == b"// mine"
    assert not (root / "static/css/custom-theme.css").exists()
    assert all(b"custom-theme" not in (root / rel).read_bytes() for rel in HOOKS)


def test_requires_dashboard(tmp_path):
    assert customize(generate(tmp_path)).exit_code != 0
