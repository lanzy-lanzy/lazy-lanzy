"""Contracts for the installed Django console shortcuts."""

import sys
import tomllib
from pathlib import Path
from subprocess import CompletedProcess

import pytest
from typer.testing import CliRunner

from lazy_lanzy import cli, shortcuts


def test_commands_are_installed_and_discoverable():
    metadata = Path(__file__).parents[1] / "pyproject.toml"
    scripts = tomllib.loads(metadata.read_text(encoding="utf8"))["project"]["scripts"]
    listing = CliRunner().invoke(cli.app, ["shortcuts"])
    assert listing.exit_code == 0
    for name in ("uvd", *shortcuts.COMMANDS):
        assert 3 <= len(name) <= 4
        assert scripts[name] == "lazy_lanzy.shortcuts:main"
        assert name in listing.stdout


@pytest.mark.parametrize(
    "name,command",
    [
        ("uvm.exe", ["makemigrations"]),
        ("uvmi", ["migrate"]),
        ("uvsu", ["createsuperuser"]),
        ("uvd", []),
    ],
)
def test_forwarding(tmp_path, monkeypatch, name, command):
    monkeypatch.chdir(tmp_path)
    Path("manage.py").touch()
    args = ["orders", "--name", "keep spaces & punctuation"]
    monkeypatch.setattr(sys, "argv", [name, *args])

    def run(argv, *, check):
        assert not check
        assert argv == ["uv", "run", "python", "manage.py", *command, *args]
        return CompletedProcess(argv, 7)

    monkeypatch.setattr(shortcuts.subprocess, "run", run)
    assert shortcuts.main() == 7


def test_no_project_or_uv(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["uvd"])
    assert shortcuts.main() == 0
    assert "makemigrations" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["uvmi"])
    assert shortcuts.main() == 2
    assert "manage.py" in capsys.readouterr().err
    Path("manage.py").touch()

    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(shortcuts.subprocess, "run", missing)
    assert shortcuts.main() == 127
    assert "Cannot find uv" in capsys.readouterr().err
