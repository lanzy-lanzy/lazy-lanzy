"""CRUD generation must leave previously edited application code intact."""

from pathlib import Path

from typer.testing import CliRunner

from lazy_lanzy import cli
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.validator import check_project

runner = CliRunner()


def command(root, *args):
    return runner.invoke(cli.app, ["add", "crud", *args, "--path", str(root)])


def project(tmp_path, *flags):
    result = runner.invoke(cli.app, ["init", "catalog", "--yes", "-o", str(tmp_path), *flags])
    assert result.exit_code == 0, result.output
    return tmp_path / "catalog"


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_add_modules(tmp_path):
    root = project(tmp_path, "--dashboard")
    before = snapshot(root)
    preview = command(root, "products", "--dry-run")
    assert preview.exit_code == 0 and "apps/products/models.py" in preview.output
    assert snapshot(root) == before
    assert command(root, "products").exit_code == 0
    model = root / "apps/products/models.py"
    model.write_text(model.read_text() + "\n# developer edit\n")
    old = snapshot(root)
    assert command(root, "people", "--model", "Person").exit_code == 0
    for path, original in old.items():
        if path.as_posix() not in {"config/crud.json", ".lazy-lanzy.json"}:
            assert (root / path).read_bytes() == original
    assert "class Person(" in (root / "apps/people/models.py").read_text()
    assert "tests/test_crud_people.py" in load_manifest(root).scaffold_files
    assert runner.invoke(cli.app, ["docs", "--path", str(root)]).exit_code == 0
    assert check_project(root, load_manifest(root), strict=True).ok
    database = (root / "docs/DATABASE_DESIGN.md").read_text(encoding="utf8")
    assert "Product" in database and "Person" in database
    assert "No concrete project models" not in database
    guidance = (root / "AGENTS.md").read_text(encoding="utf8")
    assert "Product" in guidance and "Person" in guidance and "EXPORT_FIELDS" in guidance
    before = snapshot(root)
    assert command(root, "products").exit_code != 0
    assert snapshot(root) == before
    path = root / "apps/products/views.py"
    path.write_text(path.read_text().replace('@protected("change")', ""))
    assert not check_project(root, load_manifest(root), strict=True).ok


def test_no_extras(tmp_path):
    root = project(tmp_path, "--dashboard", "--no-tests", "--no-docs")
    assert command(root, "categories").exit_code == 0
    assert not (root / "tests").exists()
    assert "class Category(" in (root / "apps/categories/models.py").read_text()
    assert check_project(root, load_manifest(root), strict=True).ok


def test_invalid_and_conflicting(tmp_path):
    root = project(tmp_path, "--dashboard")
    (root / "tests/test_crud_orders.py").write_text("# custom")
    before = snapshot(root)
    for key in ("../bad", "auth", "accounts", "users", "class", "foo-bar", "orders", "con"):
        assert command(root, key).exit_code != 0
    assert command(root, "products", "--model", "Invalid()").exit_code != 0
    assert snapshot(root) == before


def test_clean_starter(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    assert command(root, "products").exit_code != 0
    assert snapshot(root) == before


def test_rollback(tmp_path, monkeypatch):
    root = project(tmp_path, "--dashboard")
    before = snapshot(root)
    replace = Path.replace

    def blocked(self, target):
        if target.name == ".lazy-lanzy.json":
            raise PermissionError("locked")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", blocked)
    assert command(root, "products").exit_code != 0
    assert snapshot(root) == before
    assert not (root / "apps/products").exists()
