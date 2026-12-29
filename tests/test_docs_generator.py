"""Tests for marker-based documentation planning and safe application."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from lazy_lanzy import docs_generator
from lazy_lanzy.config import InitOptions
from lazy_lanzy.docs_generator import (
    MANAGED_BEGIN,
    STATUS_CONFLICT,
    STATUS_CREATE,
    STATUS_SKIP,
    STATUS_UNCHANGED,
    STATUS_UPDATE,
    USER_BEGIN,
    USER_END,
    USER_PLACEHOLDER,
    apply_docs_plan,
    plan_project_docs,
    render_managed_block,
)
from lazy_lanzy.errors import DocsError
from lazy_lanzy.generator import generate_project
from lazy_lanzy.inspection import inspect_project, load_manifest
from lazy_lanzy.validator import check_project


def _entries_by_path(plan: object) -> dict[str, object]:
    return {entry.spec.path: entry for entry in plan.entries}  # type: ignore[attr-defined]


def test_fresh_docs_plan_is_unchanged_and_idempotent(generated_project: Path) -> None:
    manifest = load_manifest(generated_project)
    plan = plan_project_docs(generated_project, manifest)
    assert len(plan.entries) == 16
    assert [entry.spec.path for entry in plan.entries] == [
        "docs/AI_DEVELOPMENT.md",
        "README.md",
        "AGENTS.md",
        "GEMINI.md",
        "CLAUDE.md",
        "ARCHITECTURE.md",
        "DEVELOPMENT.md",
        "CONTRIBUTING.md",
        "docs/PROJECT_OVERVIEW.md",
        "docs/SYSTEM_ARCHITECTURE.md",
        "docs/DATABASE_DESIGN.md",
        "docs/CODING_STANDARDS.md",
        "docs/UI_GUIDELINES.md",
        "docs/SECURITY.md",
        "docs/TESTING.md",
        "docs/DEPLOYMENT.md",
    ]
    assert plan.pending == []
    assert plan.conflicts == []
    assert plan.skipped == []
    assert len(plan.unchanged) == 16
    assert all(entry.status == STATUS_UNCHANGED for entry in plan.entries)

    before = {
        path.relative_to(generated_project).as_posix(): path.read_bytes()
        for path in generated_project.rglob("*.md")
    }
    assert apply_docs_plan(plan) == []
    after = {
        path.relative_to(generated_project).as_posix(): path.read_bytes()
        for path in generated_project.rglob("*.md")
    }
    assert after == before


def test_docs_refresh_repairs_managed_block_and_preserves_user_block(
    generated_project: Path,
) -> None:
    agents = generated_project / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    changed = text.replace(
        "The generated block describes the scaffold as Lazy-Lanzy produced it.",
        "STALE MANAGED CONTENT",
        1,
    ).replace(USER_END, "My project-specific convention lives here.\n" + USER_END, 1)
    assert "STALE MANAGED CONTENT" in changed
    agents.write_text(changed, encoding="utf-8", newline="\n")
    expected_user_section = changed[changed.index(USER_BEGIN) :]

    manifest = load_manifest(generated_project)
    plan = plan_project_docs(generated_project, manifest)
    assert [entry.spec.path for entry in plan.pending] == ["AGENTS.md"]
    assert plan.pending[0].status == STATUS_UPDATE
    assert len(plan.unchanged) == 15

    written = apply_docs_plan(plan)
    assert [entry.spec.path for entry in written] == ["AGENTS.md"]
    assert written[0].status == STATUS_UPDATE
    updated = agents.read_text(encoding="utf-8")
    assert "STALE MANAGED CONTENT" not in updated
    assert "My project-specific convention lives here." in updated
    assert updated[updated.index(USER_BEGIN) :] == expected_user_section
    # The managed block matches what the renderer produces, and the file layout
    # stays byte-identical to a freshly generated document.
    assert (
        render_managed_block(plan.pending[0].spec, inspect_project(generated_project, manifest))
        in updated
    )
    assert updated.endswith(expected_user_section)

    replan = plan_project_docs(generated_project, manifest)
    assert replan.pending == []
    assert len(replan.unchanged) == 16
    report = check_project(generated_project, load_manifest(generated_project))
    assert report.ok is True
    assert report.errors == []


def test_docs_creates_missing_managed_file_with_placeholder(generated_project: Path) -> None:
    target = generated_project / "docs/SECURITY.md"
    target.unlink()
    manifest = load_manifest(generated_project)
    plan = plan_project_docs(generated_project, manifest)
    security = _entries_by_path(plan)["docs/SECURITY.md"]
    assert security.status == STATUS_CREATE  # type: ignore[attr-defined]
    assert len(plan.pending) == 1

    written = apply_docs_plan(plan)
    assert [entry.spec.path for entry in written] == ["docs/SECURITY.md"]
    text = target.read_text(encoding="utf-8")
    assert text.startswith(MANAGED_BEGIN)
    assert USER_PLACEHOLDER in text
    assert text.endswith(USER_END + "\n")
    assert check_project(generated_project, load_manifest(generated_project)).ok is True

    replan = plan_project_docs(generated_project, load_manifest(generated_project))
    assert replan.pending == []
    assert len(replan.unchanged) == 16


def test_docs_enables_ai_docs_from_no_docs_project_in_one_idempotent_run(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    result = generate_project(make_options(name="plain-app", ai_docs=False, output_dir=tmp_path))
    root = result.destination
    assert load_manifest(root).ai_docs is False
    assert [path.name for path in root.glob("*.md")] == ["README.md"]

    manifest = load_manifest(root)
    plan = plan_project_docs(root, manifest)
    statuses = {entry.spec.path: entry.status for entry in plan.entries}
    assert statuses["README.md"] == STATUS_UPDATE
    assert statuses["docs/SECURITY.md"] == STATUS_CREATE
    assert len(plan.unchanged) == 0

    written = apply_docs_plan(plan)
    assert len(written) == 16
    updated_manifest = load_manifest(root)
    assert updated_manifest.ai_docs is True
    assert sorted(updated_manifest.documentation_files) == sorted(
        entry.spec.path for entry in plan.entries
    )
    assert (root / "docs/DEPLOYMENT.md").is_file()
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "Start with [AGENTS.md](AGENTS.md)" in readme
    raw = json.loads((root / ".lazy-lanzy.json").read_text(encoding="utf-8"))
    assert raw["options"]["ai_docs"] is True
    assert len(raw["files"]["documentation"]) == 16

    replan = plan_project_docs(root, load_manifest(root))
    assert replan.pending == []
    assert len(replan.unchanged) == 16
    report = check_project(root, load_manifest(root))
    assert report.ok is True
    assert report.warnings == []
    assert report.errors == []


def test_docs_skips_unmanaged_and_flags_conflicts_without_overwriting(
    generated_project: Path,
) -> None:
    readme = generated_project / "README.md"
    readme.write_bytes(b"\xff\xfe\x00not utf8")
    testing_doc = generated_project / "docs/TESTING.md"
    testing_text = testing_doc.read_text(encoding="utf-8")
    testing_doc.write_text(
        testing_text.replace(MANAGED_BEGIN, MANAGED_BEGIN + "\n" + MANAGED_BEGIN, 1),
        encoding="utf-8",
        newline="\n",
    )
    ui_doc = generated_project / "docs/UI_GUIDELINES.md"
    ui_text = ui_doc.read_text(encoding="utf-8")
    ui_doc.write_text(ui_text.replace(USER_END + "\n", "", 1), encoding="utf-8", newline="\n")
    contributing = generated_project / "CONTRIBUTING.md"
    contributing.write_text("# Hand-written contributing guide\n", encoding="utf-8")
    deployment = generated_project / "docs/DEPLOYMENT.md"
    deployment.unlink()
    agents = generated_project / "AGENTS.md"
    agents_text = agents.read_text(encoding="utf-8")
    agents.write_text(
        agents_text.replace(
            "The generated block describes the scaffold as Lazy-Lanzy produced it.",
            "STALE TEXT",
            1,
        ).replace(USER_END, "Keep this user note.\n" + USER_END, 1),
        encoding="utf-8",
        newline="\n",
    )
    conflict_bytes = {
        "README.md": readme.read_bytes(),
        "docs/TESTING.md": testing_doc.read_bytes(),
        "docs/UI_GUIDELINES.md": ui_doc.read_bytes(),
    }

    manifest = load_manifest(generated_project)
    plan = plan_project_docs(generated_project, manifest)
    entries = _entries_by_path(plan)
    assert entries["README.md"].status == STATUS_CONFLICT  # type: ignore[attr-defined]
    assert "could not read file as UTF-8" in entries["README.md"].message  # type: ignore[attr-defined]
    assert entries["docs/TESTING.md"].status == STATUS_CONFLICT  # type: ignore[attr-defined]
    assert "2 managed begin" in entries["docs/TESTING.md"].message  # type: ignore[attr-defined]
    assert entries["docs/UI_GUIDELINES.md"].status == STATUS_CONFLICT  # type: ignore[attr-defined]
    assert "missing the user end marker" in entries["docs/UI_GUIDELINES.md"].message  # type: ignore[attr-defined]
    assert entries["CONTRIBUTING.md"].status == STATUS_SKIP  # type: ignore[attr-defined]
    assert "not managed" in entries["CONTRIBUTING.md"].message  # type: ignore[attr-defined]
    assert entries["docs/DEPLOYMENT.md"].status == STATUS_CREATE  # type: ignore[attr-defined]
    assert entries["AGENTS.md"].status == STATUS_UPDATE  # type: ignore[attr-defined]
    assert len(plan.conflicts) == 3
    assert len(plan.skipped) == 1
    assert len(plan.unchanged) == 10

    written = apply_docs_plan(plan)
    assert sorted(entry.spec.path for entry in written) == ["AGENTS.md", "docs/DEPLOYMENT.md"]
    for rel, data in conflict_bytes.items():
        assert (generated_project / rel).read_bytes() == data
    assert contributing.read_text(encoding="utf-8") == "# Hand-written contributing guide\n"
    assert deployment.is_file()
    agents_after = agents.read_text(encoding="utf-8")
    assert "STALE TEXT" not in agents_after
    assert "Keep this user note." in agents_after

    # A second plan is stable: conflicts and skips remain, nothing new is written.
    replan = plan_project_docs(generated_project, load_manifest(generated_project))
    assert replan.pending == []
    assert len(replan.conflicts) == 3
    assert len(replan.skipped) == 1
    assert len(replan.unchanged) == 12
    assert apply_docs_plan(replan) == []


def test_docs_conflict_when_document_path_is_a_directory(generated_project: Path) -> None:
    target = generated_project / "docs/CODING_STANDARDS.md"
    target.unlink()
    target.mkdir()
    plan = plan_project_docs(generated_project, load_manifest(generated_project))
    entry = _entries_by_path(plan)["docs/CODING_STANDARDS.md"]
    assert entry.status == STATUS_CONFLICT  # type: ignore[attr-defined]
    assert "not a regular file" in entry.message  # type: ignore[attr-defined]
    assert apply_docs_plan(plan) == []
    assert target.is_dir()


def test_docs_manifest_updated_when_unmanaged_readme_is_skipped(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    result = generate_project(
        make_options(name="manual-readme", ai_docs=False, output_dir=tmp_path)
    )
    root = result.destination
    (root / "README.md").write_text("# Hand-written README\n", encoding="utf-8", newline="\n")
    plan = plan_project_docs(root, load_manifest(root))
    written = apply_docs_plan(plan)
    assert len(written) == 15
    assert load_manifest(root).ai_docs is True
    assert (root / "README.md").read_text(encoding="utf-8") == "# Hand-written README\n"
    replan = plan_project_docs(root, load_manifest(root))
    assert replan.pending == []
    assert len(replan.skipped) == 1
    assert len(replan.unchanged) == 15
    report = check_project(root, load_manifest(root))
    assert report.ok is True
    assert report.errors == []
    assert report.warnings
    assert any("Unmanaged documentation files" == item.title for item in report.warnings)


def test_atomic_write_permission_failure_reports_hint_and_preserves_original(
    generated_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = generated_project / "AGENTS.md"
    original = agents.read_bytes()

    def deny_replace(src: object, dst: object) -> None:
        raise PermissionError("simulated permission denied")

    monkeypatch.setattr(docs_generator.os, "replace", deny_replace)
    with pytest.raises(DocsError, match="Could not write") as excinfo:
        docs_generator.atomic_write_text(agents, "replacement text\n")
    assert "write permission" in (excinfo.value.hint or "")
    assert agents.read_bytes() == original
    assert not list(agents.parent.glob(".AGENTS.md.*.tmp"))


def test_docs_apply_permission_failure_stops_before_manifest_update(
    generated_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = generated_project / "docs/SECURITY.md"
    target.unlink()
    plan = plan_project_docs(generated_project, load_manifest(generated_project))
    manifest_before = (generated_project / ".lazy-lanzy.json").read_bytes()

    def deny_write(path: Path, text: str) -> None:
        raise DocsError(
            f"Could not write {path}: simulated permission denied",
            hint="Check that the file is not read-only and that you have write permission.",
        )

    monkeypatch.setattr(docs_generator, "atomic_write_text", deny_write)
    with pytest.raises(DocsError, match="simulated permission denied"):
        apply_docs_plan(plan)
    assert not target.exists()
    assert (generated_project / ".lazy-lanzy.json").read_bytes() == manifest_before
