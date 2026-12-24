"""Tests for the read-only project validator."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lazy_lanzy.config import InitOptions, validate_project_name
from lazy_lanzy.docs_generator import MANAGED_BEGIN, USER_END
from lazy_lanzy.errors import ManifestError
from lazy_lanzy.generator import generate_project
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.validator import check_project, format_report


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def test_fresh_project_passes_without_warnings(generated_project: Path) -> None:
    report = check_project(generated_project, load_manifest(generated_project))
    assert report.ok is True
    assert report.errors == []
    assert report.warnings == []
    assert len(report.passed_items) >= 30
    text = format_report(report)
    assert "Result: PASS" in text
    assert "0 warnings" in text
    data = report.to_dict()
    assert data["passed"] is True
    assert data["project"] == "demo-site"
    assert data["template"] == "django-labb"
    assert data["summary"]["errors"] == 0


def test_check_is_read_only(tmp_path: Path) -> None:
    options = InitOptions(
        project=validate_project_name("readonly-check"),
        output_dir=tmp_path,
    )
    result = generate_project(options)
    root = result.destination
    before = _snapshot(root)
    report = check_project(root, load_manifest(root), strict=True)
    assert report.ok is True
    assert _snapshot(root) == before


def test_unmanaged_document_is_warning_and_strict_fails(project_copy: Path, tmp_path: Path) -> None:
    (project_copy / "CONTRIBUTING.md").write_text("# Hand-written\n", encoding="utf-8")
    manifest = load_manifest(project_copy)
    normal = check_project(project_copy, manifest, strict=False)
    assert normal.ok is True
    assert normal.errors == []
    warning_titles = [item.title for item in normal.warnings]
    assert "Unmanaged documentation files" in warning_titles
    detail = next(
        item.detail for item in normal.warnings if item.title == "Unmanaged documentation files"
    )
    assert "CONTRIBUTING.md" in detail

    strict = check_project(project_copy, manifest, strict=True)
    assert strict.ok is False
    assert strict.errors == []
    assert strict.warnings
    formatted = format_report(strict)
    assert "Result: FAIL" in formatted
    assert "strict mode" in formatted
    data = json.loads(json.dumps(strict.to_dict()))
    assert data["passed"] is False
    assert data["strict"] is True


def test_missing_required_file_is_an_error(project_copy: Path) -> None:
    (project_copy / "manage.py").unlink()
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    titles = [item.title for item in report.errors]
    assert "Core project files" in titles
    item = next(item for item in report.errors if item.title == "Core project files")
    assert "manage.py" in item.detail
    assert item.hint


def test_missing_compiled_css_is_an_error(project_copy: Path) -> None:
    (project_copy / "static/css/output.css").unlink()
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(item for item in report.errors if "output.css" in item.detail)
    assert item.title == "Templates and static assets"
    assert item.hint


def test_placeholder_compiled_css_is_rejected(project_copy: Path) -> None:
    (project_copy / "static/css/output.css").write_text(
        "/* placeholder stylesheet */\nbody { color: black; }\n" * 80, encoding="utf-8"
    )
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(
        item
        for item in report.errors
        if item.title == "Compiled stylesheet (static/css/output.css)"
    )
    assert "placeholder" in item.detail


def test_broken_markdown_link_is_an_error(project_copy: Path) -> None:
    readme = project_copy / "README.md"
    text = readme.read_text(encoding="utf-8")
    readme.write_text(
        text.replace(USER_END, "[Missing guide](docs/DOES_NOT_EXIST.md)\n" + USER_END, 1),
        encoding="utf-8",
        newline="\n",
    )
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(item for item in report.errors if item.title == "Documentation links")
    assert "DOES_NOT_EXIST.md" in item.detail


def test_malformed_marker_is_an_error(project_copy: Path) -> None:
    target = project_copy / "docs/SECURITY.md"
    text = target.read_text(encoding="utf-8")
    target.write_text(
        text.replace(MANAGED_BEGIN, MANAGED_BEGIN + "\n" + MANAGED_BEGIN, 1),
        encoding="utf-8",
        newline="\n",
    )
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(item for item in report.errors if item.title == "Malformed documentation markers")
    assert "docs/SECURITY.md" in item.detail


def test_outdated_managed_block_is_a_warning(project_copy: Path) -> None:
    agents = project_copy / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    agents.write_text(
        text.replace("The generated block describes the scaffold", "OLD WORDING", 1),
        encoding="utf-8",
        newline="\n",
    )
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is True
    titles = [item.title for item in report.warnings]
    assert "Outdated managed documentation blocks" in titles


def test_weakened_base_settings_are_detected(project_copy: Path) -> None:
    base = project_copy / "config/settings/base.py"
    text = base.read_text(encoding="utf-8")
    assert '"django_cotton"' in text
    base.write_text(text.replace('"django_cotton"', '"not_cotton"', 1), encoding="utf-8")
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(item for item in report.errors if item.title == "INSTALLED_APPS")
    assert "missing" in item.detail.lower()
    assert item.hint


def test_weakened_production_hardening_is_detected(project_copy: Path) -> None:
    production = project_copy / "config/settings/production.py"
    text = production.read_text(encoding="utf-8")
    assert "DEBUG = False" in text
    production.write_text(text.replace("DEBUG = False", "DEBUG = True", 1), encoding="utf-8")
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is False
    item = next(item for item in report.errors if item.title == "Production settings hardening")
    assert "DEBUG" in item.detail


def test_invalid_labb_yaml_is_detected(project_copy: Path) -> None:
    labb = project_copy / "labb.yaml"
    text = labb.read_text(encoding="utf-8")
    labb.write_text(
        text.replace("templates/**/*.html", "wrong-dir/**/*.html"),
        encoding="utf-8",
    )
    report = check_project(project_copy, load_manifest(project_copy))
    assert report.ok is True
    scan_warning = next(item for item in report.warnings if item.title == "labb template scanning")
    assert "css.scan.templates" in scan_warning.detail
    assert scan_warning.hint
    strict = check_project(project_copy, load_manifest(project_copy), strict=True)
    assert strict.ok is False


def test_missing_manifest_file_is_reported_by_loader(generated_project: Path) -> None:
    (generated_project / ".lazy-lanzy.json").unlink()
    with pytest.raises(ManifestError) as excinfo:
        load_manifest(generated_project)
    assert ".lazy-lanzy.json" in excinfo.value.message
    assert "--path" in (excinfo.value.hint or "")


def test_corrupt_manifest_json_is_reported(generated_project: Path) -> None:
    (generated_project / ".lazy-lanzy.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ManifestError) as excinfo:
        load_manifest(generated_project)
    assert "not valid JSON" in excinfo.value.message
