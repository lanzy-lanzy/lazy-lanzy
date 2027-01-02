"""Exercise offline comparisons and rollback using both bundled template releases."""

import json
import os
from importlib.resources import files
from pathlib import Path

import pytest
from jinja2 import DictLoader
from typer.testing import CliRunner

from lazy_lanzy import cli, config
from lazy_lanzy.crud import add_crud, render_module
from lazy_lanzy.errors import GenerationError
from lazy_lanzy.generator import scaffold_context, scaffold_environment
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.registry import registry
from lazy_lanzy.upgrade import MANIFEST, NEW, Upgrade, plan_upgrade

runner = CliRunner()


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def legacy(tmp_path, docs=True, version="0.5.0"):
    old = version == "0.5.0"
    args = ["init", "legacy", "--dashboard", "--yes", "-o", str(tmp_path)]
    if not docs:
        args.append("--no-docs")
    assert runner.invoke(cli.app, args).exit_code == 0
    root = tmp_path / "legacy"
    add_crud(root, "projects", None, False)
    baselines = {
        "0.5.0": "reference_050.json",
        "0.6.0": "reference_060.json",
        "0.6.1": "reference_061.json",
        "0.6.3": "reference_064.json",
        "0.6.4": "reference_064.json",
        "0.6.5": "reference_065.json",
        "0.6.6": "reference_066.json",
        "0.6.7": "reference_067.json",
        "0.6.9": "reference_069.json",
        "0.6.8": "reference_068.json",
    }
    reference = json.loads(
        files("lazy_lanzy").joinpath(baselines[version]).read_text(encoding="utf8")
    )
    env = scaffold_environment().overlay(loader=DictLoader(reference))
    opts = config.InitOptions(
        project=config.validate_project_name("legacy"), dashboard=True, ai_docs=docs
    )
    context = scaffold_context(opts, registry.get("django-labb"))
    context.update(template_version=version, generator_version=version)
    data = load_manifest(root).raw
    paths = data["files"]["scaffold"]
    cfg = "apps/projects/table_config.py"
    (root / cfg).unlink()
    paths.remove(cfg)
    data.pop("modules", None)
    if version not in {"0.6.8", "0.6.9"}:
        for rel in config.LAYOUT_FILES:
            (root / rel).unlink()
            paths.remove(rel)
    if version not in {"0.6.6", "0.6.7", "0.6.8", "0.6.9"}:
        for rel in config.EDITOR_FILES:
            (root / rel).unlink()
            paths.remove(rel)
    if version not in {"0.6.5", "0.6.6", "0.6.7", "0.6.8", "0.6.9"}:
        for rel in config.WIDGET_FILES:
            (root / rel).unlink()
            paths.remove(rel)
        for folder in ("apps/widgets", "config/pages"):
            (root / folder).rmdir()
        for key in ("preset", "page_version"):
            data["options"].pop(key, None)
        if docs:
            guide = "docs/WIDGET_GUIDE.md"
            (root / guide).unlink()
            data["files"]["documentation"].remove(guide)
            # The earlier releases predate the widget guide and its AGENTS link.
            agents = root / "AGENTS.md"
            lines = agents.read_text(encoding="utf8").splitlines(keepends=True)
            agents.write_text("".join(line for line in lines if guide not in line), encoding="utf8")
    if old:
        for rel in (*NEW, "apps/projects/migrations/0002_export.py"):
            (root / rel).unlink()
            paths.remove(rel)
        paths.append("apps/core/sample_sales.py")
    for rel in paths:
        key = "django_labb/" + rel
        if key in reference and rel != "config/crud.json":
            source = (
                reference[key]
                if rel.startswith("static/")
                else env.get_template(key).render(context)
            )
            (root / rel).write_text(source, encoding="utf8")
    for rel, body in render_module("projects", "Project", True, env, legacy=old).items():
        (root / rel).write_text(body, encoding="utf8")
    data["template"]["version"] = data["generator"]["version"] = version
    (root / MANIFEST).write_text(json.dumps(data), encoding="utf8")
    return root


@pytest.mark.parametrize("docs", [True, False])
def test_upgrade(tmp_path, docs):
    root = legacy(tmp_path, docs)
    args = ["upgrade", "--path", str(root)]
    before = snapshot(root)
    with pytest.raises(GenerationError, match="upgrade"):
        add_crud(root, "events", None, False)
    for flag in ("--dry-run", "--check", "--diff"):
        preview = runner.invoke(cli.app, [*args, flag])
        assert preview.exit_code == 0, preview.output
        assert "0002_export.py" in preview.output
    assert snapshot(root) == before
    extra = root / "apps/projects/migrations/0002_local.py"
    extra.write_text("# custom migration", encoding="utf8")
    assert "custom migration history" in plan_upgrade(root).guide()
    with pytest.raises(GenerationError):
        plan_upgrade(root).apply()
    extra.unlink()
    path = root / "apps/projects/views.py"
    proposal = plan_upgrade(root).updates["apps/projects/views.py"]
    path.write_bytes(path.read_bytes() + b"# custom")
    before = snapshot(root)
    assert runner.invoke(cli.app, [*args, "--apply"]).exit_code != 0
    assert snapshot(root) == before
    assert runner.invoke(cli.app, [*args, "--guide"]).exit_code == 0
    assert "apps/projects/views.py" in (root / "UPGRADE_GUIDE.md").read_text(encoding="utf8")
    path.write_bytes(proposal + b"# custom")
    result = runner.invoke(cli.app, [*args, "--keep", "apps/projects/views.py", "--apply"])
    assert result.exit_code == 0, result.output
    assert path.read_bytes() == proposal + b"# custom"
    assert (root / "AGENTS.md").exists() == docs
    assert not plan_upgrade(root).updates
    assert runner.invoke(cli.app, ["check", "--strict", str(root)]).exit_code == 0


def test_upgrade_rollback(tmp_path, monkeypatch):
    plan = Upgrade(tmp_path)
    for i in range(53):
        name = str(i)
        (tmp_path / name).write_bytes(b"old" if i < 50 else b"edit")
        plan.compare(name, "old", "new", ())
    assert len(plan.updates) == 50 and len(plan.conflicts) == 3
    before = snapshot(tmp_path)
    with pytest.raises(GenerationError):
        plan.apply()
    assert snapshot(tmp_path) == before
    plan.conflicts.clear()
    plan.compare(MANIFEST, None, "new manifest", ())
    replace = os.replace

    def fail_manifest(src, dst):
        if dst.name == MANIFEST:
            raise OSError("write failure")
        replace(src, dst)

    monkeypatch.setattr(os, "replace", fail_manifest)
    with pytest.raises(OSError, match="write failure"):
        plan.apply()
    assert snapshot(tmp_path) == before
    (tmp_path / "4").write_bytes(b"changed")
    with pytest.raises(GenerationError, match="changed"):
        plan.apply()
    assert (tmp_path / "0").read_bytes() == b"old"


@pytest.mark.parametrize("docs", [True, False])
def test_modal_upgrade(tmp_path, docs):
    root = legacy(tmp_path, docs, "0.6.0")
    nav = root / "apps/core/navigation.py"
    original = nav.read_bytes()
    nav.write_bytes(original + b"# custom")
    before = snapshot(root)
    plan = plan_upgrade(root)
    assert "apps/core/navigation.py" in plan.conflicts
    assert "modal_or_redirect" in plan.guide()
    with pytest.raises(GenerationError):
        plan.apply()
    assert snapshot(root) == before
    nav.write_bytes(original)
    plan = plan_upgrade(root)
    assert not plan.conflicts
    assert [x for x in plan.updates if "/migrations/" in x] == [
        "apps/accounts/migrations/0002_layout.py"
    ]
    plan.apply()
    assert b"modal_or_redirect" in (root / "apps/projects/views.py").read_bytes()
    assert b"dash-rail-toggle" in (root / "templates/layouts/dashboard.html").read_bytes()
    assert not plan_upgrade(root).updates
    assert runner.invoke(cli.app, ["check", "--strict", str(root)]).exit_code == 0


@pytest.mark.parametrize("docs", [True, False])
def test_actions_upgrade(tmp_path, docs):
    root = legacy(tmp_path, docs, "0.6.1")
    table = root / "templates/core/table.html"
    original = table.read_bytes()
    table.write_bytes(original + b"<!-- custom -->")
    before = snapshot(root)
    plan = plan_upgrade(root)
    assert "templates/core/table.html" in plan.conflicts
    with pytest.raises(GenerationError):
        plan.apply()
    assert snapshot(root) == before
    table.write_bytes(original)
    plan = plan_upgrade(root)
    assert not plan.conflicts
    assert [x for x in plan.updates if "/migrations/" in x] == [
        "apps/accounts/migrations/0002_layout.py"
    ]
    plan.apply()
    assert b".table-actions" in (root / "static/css/dashboard.css").read_bytes()
    assert b'class="table-actions"' in table.read_bytes()
    assert b'name == "eye"' in (root / "templates/cotton/components/icon.html").read_bytes()
    assert b'name="edit"' in (root / "apps/projects/templates/projects/detail.html").read_bytes()
    assert b'name="trash"' in (root / "apps/projects/templates/projects/delete.html").read_bytes()
    assert not plan_upgrade(root).updates
    assert runner.invoke(cli.app, ["check", "--strict", str(root)]).exit_code == 0


@pytest.mark.parametrize("version", ["0.6.3", "0.6.4"])
def test_widget_upgrade(tmp_path, version):
    root = legacy(tmp_path, version=version)
    folder = root / "config/pages"
    folder.mkdir()
    before = snapshot(root)
    with pytest.raises(GenerationError):
        plan_upgrade(root).apply()
    assert snapshot(root) == before
    folder.rmdir()
    plan_upgrade(root).apply()
    assert json.loads((folder / "overview.json").read_text())["widgets"]
    assert not plan_upgrade(root).updates
    check = runner.invoke(cli.app, ["check", str(root), "--strict"])
    assert not check.exit_code, check.output


@pytest.mark.parametrize("version", ["0.6.5", "0.6.6", "0.6.7", "0.6.8", "0.6.9"])
def test_editor_upgrade_preserves_custom_pages(tmp_path, version):
    root = legacy(tmp_path, version=version)
    manifest = load_manifest(root).raw
    manifest["options"]["preset"] = "blank"
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf8")
    folder = root / "config/pages"
    custom = json.loads((folder / "overview.json").read_text())
    custom.update(title="Department", widgets=[])
    for name in ("overview", "department"):
        (folder / f"{name}.json").write_text(json.dumps(custom), encoding="utf8")
    pages = snapshot(folder)
    collision = root / "apps/core/tables.py"
    prior = collision.read_bytes() if collision.exists() else None
    collision.write_text("# local", encoding="utf8")
    before = snapshot(root)
    with pytest.raises(GenerationError):
        plan_upgrade(root).apply()
    assert snapshot(root) == before
    if prior is None:
        collision.unlink()
    else:
        collision.write_bytes(prior)
    plan_upgrade(root).apply()
    assert "self.config" in collision.read_text(encoding="utf8")
    assert pages == snapshot(folder)
    assert load_manifest(root).raw["options"]["preset"] == "blank"
    assert not plan_upgrade(root).updates
    assert all((root / rel).is_file() for rel in config.EDITOR_FILES)
    result = runner.invoke(cli.app, ["check", "--strict", str(root)])
    assert not result.exit_code, result.output


def test_review_custom_migrations(tmp_path):
    root = legacy(tmp_path, version="0.6.9")
    rel = "apps/projects/migrations/0002_export.py"
    path = root / rel
    path.write_bytes(path.read_bytes() + b"# custom")
    before = snapshot(root)
    plan = plan_upgrade(root)
    assert rel in plan.conflicts and "divergent migration" in plan.guide()
    with pytest.raises(GenerationError):
        plan.apply()
    assert snapshot(root) == before


def test_builder_upgrade_keeps_schema_modules(tmp_path):
    from lazy_lanzy.schema import load_schema

    root = tmp_path / "studio"
    args = ["init", "studio", "--dashboard", "--yes", "-o", str(tmp_path)]
    assert runner.invoke(cli.app, args).exit_code == 0
    baseline = json.loads(
        files("lazy_lanzy").joinpath("reference_070.json").read_text(encoding="utf8")
    )
    env = scaffold_environment().overlay(loader=DictLoader(baseline))
    opts = config.InitOptions(project=config.validate_project_name("studio"), dashboard=True)
    context = scaffold_context(opts, registry.get("django-labb"))
    for key in baseline:
        (root / key.split("/", 1)[1]).write_text(
            env.get_template(key).render(context), encoding="utf8"
        )
    manifest = load_manifest(root).raw
    manifest["template"]["version"] = manifest["generator"]["version"] = "0.7.0"
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf8")
    sample = files("lazy_lanzy").joinpath("examples/tickets.json")
    add_crud(root, "tickets", None, False, schema=load_schema(sample, None))
    module = root / "apps/tickets"
    with (module / "models.py").open("a", encoding="utf8") as stream:
        stream.write("# project extension")
    before = snapshot(module)
    pages = snapshot(root / "config/pages")
    plan = plan_upgrade(root)
    assert not plan.conflicts
    assert "config/settings/base.py" in plan.updates
    assert all("migrations/" not in path for path in plan.updates)
    plan.apply()
    after = snapshot(module)
    assert b"scope_form" in after.pop(Path("views.py"))
    before.pop(Path("views.py"))
    for page, flag in (("list", b"table.can_add"), ("detail", b"table.can_edit")):
        rel = Path(f"templates/tickets/{page}.html")
        assert flag in after.pop(rel)
        before.pop(rel)
    assert after == before
    assert snapshot(root / "config/pages") == pages
    assert not plan_upgrade(root).updates
    assert 'DASHBOARD_LAYOUTS = "personal"' in (root / "config/settings/base.py").read_text()
    result = runner.invoke(cli.app, ["check", "--strict", str(root)])
    assert not result.exit_code, result.output


def test_theme_upgrade_preserves_project_and_blocks_custom_css(tmp_path):
    root = tmp_path / "studio"
    args = [
        "init",
        "studio",
        "--dashboard-theme",
        "glass",
        "--module",
        "orders",
        "--yes",
        "-o",
        str(tmp_path),
    ]
    assert runner.invoke(cli.app, args).exit_code == 0
    baseline = json.loads(
        files("lazy_lanzy").joinpath("reference_077.json").read_text(encoding="utf8")
    )
    env = scaffold_environment().overlay(loader=DictLoader(baseline))
    for key in baseline:
        (root / key.split("/", 1)[1]).write_text(env.get_template(key).render(), encoding="utf8")
    manifest = load_manifest(root).raw
    manifest["generator"]["version"] = "0.7.8"
    manifest["template"]["version"] = "0.7.7"
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf8")
    css = root / "static/css/dashboard.css"
    original = css.read_bytes()
    css.write_bytes(original + b"/* custom */")
    before = snapshot(root)
    plan = plan_upgrade(root)
    assert "static/css/dashboard.css" in plan.conflicts
    assert runner.invoke(cli.app, ["upgrade", "--apply", "--path", str(root)]).exit_code != 0
    assert snapshot(root) == before
    css.write_bytes(original)
    plan = plan_upgrade(root)
    switcher = "templates/cotton/components/theme_switcher.html"
    assert {
        switcher,
        "design/themes.json",
        "static/js/theme-init.js",
        "static/css/dashboard.css",
    } <= plan.updates.keys()
    assert not any(path.startswith(("apps/", "config/pages/")) for path in plan.updates)
    plan.apply()
    assert load_manifest(root).dashboard_theme == "glass"
    assert (root / switcher).read_text().count('class="swatch ') == 8
    assert not plan_upgrade(root).updates


def test_metrics_upgrade_keeps_local_layout_and_editor(tmp_path):
    args = ["init", "studio", "--dashboard-theme", "grove", "--yes", "-o", str(tmp_path)]
    assert runner.invoke(cli.app, args).exit_code == 0
    root = tmp_path / "studio"
    assert runner.invoke(cli.app, ["ui", "customize", "--path", str(root)]).exit_code == 0
    manifest = load_manifest(root).raw
    baseline = json.loads(
        files("lazy_lanzy").joinpath("reference_079.json").read_text(encoding="utf8")
    )
    env = scaffold_environment().overlay(loader=DictLoader(baseline))
    for key in baseline:
        (root / key.split("/", 1)[1]).write_text(
            env.get_template(key).render(
                dashboard=True, dashboard_theme="grove", project_title="Studio"
            ),
            encoding="utf8",
        )
    for rel in config.METRIC_FILES:
        (root / rel).unlink()
        manifest["files"]["scaffold"].remove(rel)
    manifest["generator"]["version"] = "0.7.12"
    manifest["template"]["version"] = "0.7.9"
    (root / MANIFEST).write_text(json.dumps(manifest), encoding="utf8")
    css = root / "static/css/dashboard.css"
    css.write_bytes(css.read_bytes() + b"/* custom */")
    before = snapshot(root)
    plan = plan_upgrade(root)
    assert not plan.conflicts
    assert config.METRIC_FILES <= plan.updates.keys()
    plan.apply()
    after = snapshot(root)
    for path, data in before.items():
        if path.as_posix().startswith("config/pages/") or path.as_posix() in {
            "static/css/dashboard.css",
            "templates/layouts/dashboard.html",
            "static/js/custom-theme.js",
        }:
            assert after[path] == data
    assert not plan_upgrade(root).updates


def test_workspace_upgrade_from_0713(tmp_path):
    assert (
        runner.invoke(
            cli.app, ["init", "studio", "--dashboard", "--yes", "-o", str(tmp_path)]
        ).exit_code
        == 0
    )
    root = tmp_path / "studio"
    data = load_manifest(root).raw
    baseline = json.loads(
        files("lazy_lanzy").joinpath("reference_0713.json").read_text(encoding="utf8")
    )
    env = scaffold_environment().overlay(loader=DictLoader(baseline))
    context = scaffold_context(
        config.InitOptions(project=config.validate_project_name("studio"), dashboard=True),
        registry.get("django-labb"),
    )
    for key, src in baseline.items():
        rel = key.split("/", 1)[1]
        (root / rel).write_text(
            src if rel.startswith("static/") else env.get_template(key).render(context),
            encoding="utf8",
        )
    for rel in config.WORKSPACE_FILES:
        (root / rel).unlink()
        data["files"]["scaffold"].remove(rel)
    data["generator"]["version"] = data["template"]["version"] = "0.7.13"
    (root / MANIFEST).write_text(json.dumps(data), encoding="utf8")
    assert runner.invoke(cli.app, ["ui", "customize", "--path", str(root)]).exit_code == 0
    local = root / "static/css/dashboard.css"
    local.write_bytes(local.read_bytes() + b"/* local */")
    before = snapshot(root)
    conflict = root / "templates/core/settings.html"
    conflict.write_bytes(conflict.read_bytes() + b"<!-- local -->")
    customized = snapshot(root)
    with pytest.raises(GenerationError):
        plan_upgrade(root).apply()
    assert snapshot(root) == customized
    conflict.write_bytes(before[conflict.relative_to(root)])
    plan_upgrade(root).apply()
    assert local.read_bytes() == before[local.relative_to(root)]
    shell = (root / "templates/layouts/dashboard.html").read_text(encoding="utf8")
    assert 'data-workspace-default="legacy"' in shell and "custom-theme.js" in shell
    assert not plan_upgrade(root).updates
