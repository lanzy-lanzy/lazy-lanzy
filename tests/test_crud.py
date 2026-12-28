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


def test_schema_cli(tmp_path, monkeypatch):
    import json

    root = project(tmp_path, "--dashboard")
    path = tmp_path / "tickets.json"
    sample = Path(__file__).parents[1] / "src/lazy_lanzy/examples/tickets.json"
    data = json.loads(sample.read_text())
    path.write_text(json.dumps(data))
    args = ("tickets", "--schema", str(path))
    before = snapshot(root)
    preview = command(root, *args, "--dry-run")
    assert preview.exit_code == 0, preview.output
    for item in (
        "tickets.export_ticket",
        "CreateModel",
        "SEARCH",
        "EXPORT_FIELDS",
        "table_config.py",
    ):
        assert item in preview.output
    assert command(root, *args, "--model", "Other").exit_code != 0
    assert snapshot(root) == before
    replace = Path.replace

    def fail(self, target):
        if target.name == ".lazy-lanzy.json":
            raise PermissionError("locked")
        return replace(self, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", fail)
        assert command(root, *args).exit_code != 0
        assert snapshot(root) == before
    for bad in (
        '{"version":1,"version":2}',
        '{"fields":[]}',
        '{"version":2}',
        json.dumps(dict(data, table={"sort": ["subject__bad"]})),
        json.dumps(dict(data, export_fields=["secret"])),
        json.dumps(dict(data, active_field="due_date")),
    ):
        path.write_text(bad)
        result = command(root, *args)
        assert result.exit_code and "tickets.json" in result.output
        assert snapshot(root) == before
    path.write_text(json.dumps(data))
    result = command(root, *args)
    assert result.exit_code == 0, result.output
    assert command(root, *args).exit_code != 0
    path.unlink()
    model = root / "apps/tickets/models.py"
    model.write_text(
        model.read_text().replace(
            "    class Meta:",
            "    extra = models.IntegerField()\n    class Meta:",
        )
    )

    def refresh():
        assert runner.invoke(cli.app, ["docs", "--path", str(root)]).exit_code == 0
        return snapshot(root)

    assert refresh() == refresh()
    docs = (root / "docs/DASHBOARD_GUIDE.md").read_text(encoding="utf8")
    assert "subject, priority, due_date, notes, extra" in docs and "tickets.export_ticket" in docs
    assert load_manifest(root).raw["modules"]["tickets"]["schema"] == data
    assert check_project(root, load_manifest(root), strict=True).ok


def test_fields(tmp_path):
    import pytest

    from lazy_lanzy.schema import field_code, validate

    for name, spec in [
        ("id", {"type": "string"}),
        ("save", {"type": "string"}),
        ("class", {"type": "integer"}),
        ("bad__key", {"type": "text"}),
        ("tail_", {"type": "string"}),
        ("a", {"type": "choice", "choices": ["a", "a"]}),
        ("a", {"type": "choice", "choices": ["a"], "default": "b"}),
        ("a", {"type": "decimal", "max_digits": 3, "decimal_places": 2, "default": "10.00"}),
        ("a", {"type": "date", "default": "2026-02-31"}),
        ("a", {"type": "integer", "default": True}),
        ("a", {"type": "boolean", "default": 1}),
        ("a", {"type": "string", "max_length": 0}),
        ("a", {"type": "foreign_key"}),
        ("a", {"type": "text", "unsafe": "bad"}),
    ]:
        with pytest.raises(ValueError, match="fields"):
            validate(
                {
                    "version": 1,
                    "display": "title",
                    "fields": {"title": {"type": "string"}, name: spec},
                }
            )
    code = field_code({"type": "choice", "choices": ["it's <data>"], "label": "He said 'hello'"})
    compile(code, "generated", "eval")


def test_optional_schema_files(tmp_path):
    root = project(tmp_path, "--dashboard", "--no-tests", "--no-docs")
    sample = Path(__file__).parents[1] / "src/lazy_lanzy/examples/teams.json"
    assert command(root, "teams", "--schema", str(sample)).exit_code == 0
    assert not (root / "tests").exists() and not (root / "AGENTS.md").exists()
    assert check_project(root, load_manifest(root), strict=True).ok
