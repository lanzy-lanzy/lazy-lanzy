"""Dashboard-only assets, portable token generation and safe upgrades."""

import json
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from lazy_lanzy import config
from lazy_lanzy.cli import app
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.upgrade import plan_upgrade
from lazy_lanzy.widget_schema import preset


def generate(tmp_path, *flags):
    result = CliRunner().invoke(app, ["init", "studio", "--yes", "-o", str(tmp_path), *flags])
    assert result.exit_code == 0, result.output
    return tmp_path / "studio"


def test_design_tokens(tmp_path):
    root = generate(tmp_path, "--dashboard")
    css = root / "static/css/tokens.css"
    guide = root / "design/REFERENCE.md"
    tokens = root / "design/tokens.json"

    def rebuild():
        subprocess.run([sys.executable, "design/build.py"], cwd=root, check=True)
        return css.read_bytes(), guide.read_bytes()

    before = css.read_bytes(), guide.read_bytes()
    assert rebuild() == before
    data = json.loads(tokens.read_text())
    data["base"]["type-title"] = "28px"
    tokens.write_text(json.dumps(data))
    assert all(b"28px" in text for text in rebuild())
    css.unlink()
    assert CliRunner().invoke(app, ["check", "--strict", str(root)]).exit_code != 0


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--component", "authentication"],
        ["--component", "portfolio"],
        ["--component", "rest-api"],
    ],
)
def test_design_is_dashboard_only(tmp_path, args):
    root = generate(tmp_path, *args)
    assert not any((root / f).exists() for f in config.DESIGN_FILES)


def test_preset_roles():
    assert [w["type"] for w in preset("overview")["widgets"]] == [
        "stat-group",
        "recent-records",
        "data-table",
    ]
    assert sum(w["type"] == "bar-chart" for w in preset("analytics")["widgets"]) == 2
    assert all(not preset(name, True)["widgets"] for name in ("overview", "analytics"))


def test_upgrade_preserves_owned_layout_and_protects_design_files(tmp_path):
    root = generate(tmp_path, "--preset", "blank")
    manifest = load_manifest(root).raw
    manifest["generator"]["version"] = manifest["template"]["version"] = "0.7.3"
    for rel in config.DESIGN_FILES:
        (root / rel).unlink()
        manifest["files"]["scaffold"].remove(rel)
    (root / config.MANIFEST_FILENAME).write_text(json.dumps(manifest))
    path = root / "config/pages/overview.json"
    original = path.read_bytes()
    conflict = root / "design/tokens.json"
    conflict.write_text("custom")
    assert "design/tokens.json" in plan_upgrade(root).conflicts
    conflict.unlink()
    plan_upgrade(root).apply()
    assert path.read_bytes() == original
    assert not plan_upgrade(root).updates
