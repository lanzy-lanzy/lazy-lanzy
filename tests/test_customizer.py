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


def test_inspection_and_repair(tmp_path):
    import json

    (tmp_path / "with spaces").mkdir()
    root = generate(tmp_path / "with spaces", "--dashboard-theme", "paper")

    def status(state, code=0):
        r = customize(root, "--status", "--json")
        assert r.exit_code == code, r.output
        assert json.loads(r.output)["state"] == state
        assert str(tmp_path) not in r.output

    status("absent")
    assert customize(root).exit_code == 0
    status("enabled")
    assert "Already enabled" in customize(root).output
    for path in ASSETS:
        (root / path).unlink()
        status("incomplete", 1)
        for cmd in [["ui", "check", "--json"], ["check", "--strict"], ["ai", "validate"]]:
            assert runner.invoke(cli.app, [*cmd, "-p", str(root)]).exit_code != 0
        preview = json.loads(customize(root, "--dry-run", "--json").output)
        assert not (root / path).exists()
        assert (
            preview["changed_paths"]
            == json.loads(customize(root, "--json").output)["changed_paths"]
            == [path]
        )
    assert customize(root, "--disable").exit_code == 0
    status("disabled")
    assert "Already disabled" in customize(root, "--disable").output


def test_conflicting_hooks_and_rollback(tmp_path, monkeypatch):
    import os

    root = generate(tmp_path, "--dashboard-theme", "paper")
    original = {rel: (root / rel).read_bytes() for rel in HOOKS}
    replace = os.replace

    def fail(src, dst):
        if str(src).endswith("new3"):
            raise OSError("write failed")
        replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail)
        assert customize(root).exit_code == 1
    assert all((root / rel).read_bytes() == value for rel, value in original.items())
    assert not any((root / path).exists() for path in ASSETS)
    assert customize(root).exit_code == 0
    layout, settings = HOOKS
    (root / layout).write_bytes(original[layout])
    assert customize(root, "--status").exit_code == 1
    assert customize(root).exit_code == 0
    file = root / settings
    file.write_bytes(file.read_bytes() + HOOKS[settings][1].encode())
    before = file.read_bytes()
    assert customize(root).exit_code == 1
    assert file.read_bytes() == before


def test_baseline_and_local_changes(tmp_path, monkeypatch):
    import json
    from hashlib import sha256

    from lazy_lanzy.theme_editor import BASELINE

    root = generate(tmp_path, "--dashboard-theme", "paper")
    assert customize(root).exit_code == 0
    path = "static/js/custom-theme.js"
    script = root / path
    current = script.read_bytes()
    old = b"// previous version\n"
    monkeypatch.setitem(BASELINE, "theme.js", sha256(old).hexdigest())
    script.write_bytes(old.replace(b"\n", b"\r\n"))
    assert json.loads(customize(root, "--status", "--json").output)["outdated"] == [path]
    assert customize(root).exit_code == 0
    assert script.read_bytes() == current.replace(b"\n", b"\r\n")
    preview = customize(root, "--rollback", "--diff", "--json")
    assert "previous version" in json.loads(preview.output)["diff"]
    assert script.read_bytes() == current.replace(b"\n", b"\r\n")
    assert customize(root, "--rollback").exit_code == 0
    assert script.read_bytes() == old.replace(b"\n", b"\r\n")
    assert customize(root).exit_code == 0
    script.write_bytes(b"// locally edited")
    assert customize(root, "--rollback").exit_code == 1
    status = json.loads(customize(root, "--status", "--json").output)
    assert status["modified"] == [path] and status["state"] == "enabled"
    context = runner.invoke(cli.app, ["ai", "context", "--json", "-p", str(root)])
    assert json.loads(context.output)["theme_editor"]["modified"] == [path]
    assert customize(root).exit_code == 1
    assert customize(root, "--disable").exit_code == 0
    assert script.read_bytes() == b"// locally edited"
    assert customize(root, "--disable", "--status").exit_code == 2
