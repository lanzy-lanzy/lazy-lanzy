"""Tests for safe staging, generation, ``--force``, and real lock handling."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from lazy_lanzy import __version__, config, generator
from lazy_lanzy.config import InitOptions
from lazy_lanzy.errors import (
    CollisionError,
    GenerationError,
    PlannedTemplateError,
)
from lazy_lanzy.generator import LockOutcome, generate_project, run_uv_lock
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.validator import check_project


def _staging_dirs(parent: Path) -> list[Path]:
    return list(parent.glob(".lazy-lanzy-stage-*"))


def test_generate_full_project_manifest_and_assets(generated: generator.GenerationResult) -> None:
    root = generated.destination
    assert root == generated.destination
    assert generated.lock.status == "skipped"
    assert len(generated.scaffold_files) == 43
    assert len(generated.docs_files) == 16
    assert len(generated.created_files) == 60

    manifest = load_manifest(root)
    assert manifest.project_name == "demo-site"
    assert manifest.project_title == "Demo Site"
    assert manifest.python_module == "demo_site"
    assert manifest.template_id == "django-labb"
    assert manifest.template_version == config.SCAFFOLD_VERSION
    assert manifest.python_version == "3.12"
    assert manifest.database == "sqlite"
    assert manifest.ai_docs is True
    assert manifest.tests_enabled is True
    assert len(manifest.scaffold_files) == 43
    assert len(manifest.documentation_files) == 16
    raw = json.loads((root / ".lazy-lanzy.json").read_text(encoding="utf-8"))
    assert raw["generator"]["name"] == "lazy-lanzy"
    assert raw["generator"]["version"] == __version__

    for rel in (
        "manage.py",
        "pyproject.toml",
        "labb.yaml",
        "package.json",
        ".env.example",
        ".gitignore",
        ".python-version",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "apps/core/views.py",
        "apps/accounts/apps.py",
        "apps/common/models.py",
        "apps/common/storage.py",
        "templates/base.html",
        "templates/core/home.html",
        "templates/cotton/components/site_header.html",
        "templates/cotton/components/site_footer.html",
        "static_src/input.css",
        "static/css/output.css",
        "tests/test_home.py",
        "tests/test_settings.py",
        "AGENTS.md",
        "GEMINI.md",
        "CLAUDE.md",
        "README.md",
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
    ):
        assert (root / rel).is_file(), rel

    css = (root / "static/css/output.css").read_text(encoding="utf-8")
    assert css.startswith("/*! tailwindcss v4.3.5")
    assert len(css) > 20_000
    package_json = json.loads((root / "package.json").read_text(encoding="utf-8"))
    dev_dependencies = package_json["devDependencies"]
    assert set(dev_dependencies) == {"@tailwindcss/cli", "tailwindcss", "daisyui"}
    generated_text = (
        (root / "package.json").read_text(encoding="utf-8")
        + (root / "pyproject.toml").read_text(encoding="utf-8")
    ).lower()
    for forbidden_framework in ("react", "vue", "next.js", "nextjs"):
        assert forbidden_framework not in generated_text
    for forbidden in ("node_modules", ".labb", "db.sqlite3", ".venv"):
        assert not (root / forbidden).exists()

    report = check_project(root, manifest)
    assert report.ok is True
    assert report.errors == []
    assert report.warnings == []
    assert len(report.passed_items) >= 30
    assert _staging_dirs(root.parent) == []


@pytest.mark.parametrize(
    ("ai_docs", "tests_enabled", "scaffold_count", "docs_count"),
    [
        (True, True, 43, 16),
        (True, False, 38, 16),
        (False, True, 43, 1),
        (False, False, 38, 1),
    ],
)
def test_generate_option_variants_pass_validation(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    ai_docs: bool,
    tests_enabled: bool,
    scaffold_count: int,
    docs_count: int,
) -> None:
    options = make_options(
        name="variant-app",
        ai_docs=ai_docs,
        tests_enabled=tests_enabled,
        output_dir=tmp_path,
    )
    result = generate_project(options)
    root = result.destination
    assert len(result.scaffold_files) == scaffold_count
    assert len(result.docs_files) == docs_count
    assert len(list(root.rglob("*.md"))) == docs_count

    manifest = load_manifest(root)
    assert manifest.ai_docs is ai_docs
    assert manifest.tests_enabled is tests_enabled
    assert (root / "tests").exists() is tests_enabled
    assert (root / "docs").exists() is ai_docs
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    if tests_enabled:
        assert "pytest" in pyproject
        assert "ruff" in pyproject
    else:
        assert "pytest" not in pyproject
        assert "ruff" not in pyproject

    report = check_project(root, manifest)
    assert report.ok is True
    assert report.errors == []


def test_generate_never_runs_lock_unless_requested(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_called(*args: object, **kwargs: object) -> LockOutcome:
        raise AssertionError("run_uv_lock must not be called unless --lock is requested")

    monkeypatch.setattr(generator, "run_uv_lock", fail_if_called)
    result = generate_project(make_options(output_dir=tmp_path))
    assert result.lock.status == "skipped"
    assert not (result.destination / "uv.lock").exists()


def test_collision_without_force_changes_nothing(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    before = {
        path.relative_to(generated_project).as_posix(): path.read_bytes()
        for path in generated_project.rglob("*")
        if path.is_file()
    }
    options = make_options(output_dir=tmp_path, force=False)
    with pytest.raises(CollisionError) as excinfo:
        generate_project(options)
    assert "--force" in (excinfo.value.hint or "")
    assert "--force" in excinfo.value.message or "--force" in (excinfo.value.hint or "")
    after = {
        path.relative_to(generated_project).as_posix(): path.read_bytes()
        for path in generated_project.rglob("*")
        if path.is_file()
    }
    assert after == before
    assert _staging_dirs(tmp_path) == []


def test_existing_empty_destination_is_replaced_safely(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    output_dir = tmp_path / "out"
    (output_dir / "demo-site").mkdir(parents=True)
    result = generate_project(make_options(output_dir=output_dir))
    assert result.destination == (output_dir / "demo-site").resolve()
    assert (result.destination / "manage.py").is_file()
    assert _staging_dirs(output_dir) == []
    check_project(result.destination, load_manifest(result.destination))


def test_force_only_replaces_differing_scaffold_and_preserves_user_content(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    original_manage = (generated_project / "manage.py").read_text(encoding="utf-8")
    original_pyproject = (generated_project / "pyproject.toml").read_text(encoding="utf-8")
    (generated_project / "manage.py").write_text(
        original_manage + "\n# local edit\n", encoding="utf-8", newline="\n"
    )
    (generated_project / "pyproject.toml").write_text(
        original_pyproject + "\n# local edit\n", encoding="utf-8", newline="\n"
    )
    agents = generated_project / "AGENTS.md"
    agents_text = agents.read_text(encoding="utf-8")
    stale_agents = agents_text.replace("This is the primary instruction file", "STALE TEXT", 1)
    agents.write_text(stale_agents, encoding="utf-8", newline="\n")
    (generated_project / ".env").write_text("DJANGO_SECRET_KEY=keep-me\n", encoding="utf-8")
    (generated_project / "notes.txt").write_text("my notes\n", encoding="utf-8")
    (generated_project / "custom").mkdir()
    (generated_project / "custom/keep.txt").write_text("custom\n", encoding="utf-8")

    seen: list[list[str]] = []

    def confirm(differing: list[str]) -> bool:
        seen.append(list(differing))
        return True

    options = make_options(output_dir=tmp_path, force=True)
    result = generate_project(options, confirm_overwrite=confirm)

    assert seen == [["manage.py", "pyproject.toml"]]
    assert result.overwritten_files == ["manage.py", "pyproject.toml"]
    assert result.preserved_doc_files == ["AGENTS.md"]
    assert result.created_files == []
    assert result.unchanged_files
    assert (generated_project / "manage.py").read_text(encoding="utf-8") == original_manage
    assert (generated_project / "pyproject.toml").read_text(encoding="utf-8") == original_pyproject
    # Existing Markdown is preserved verbatim on --force, even when it differs
    # from the current template; `lazy-lanzy docs` refreshes managed blocks.
    assert agents.read_text(encoding="utf-8") == stale_agents
    assert (generated_project / ".env").read_text(encoding="utf-8") == "DJANGO_SECRET_KEY=keep-me\n"
    assert (generated_project / "notes.txt").read_text(encoding="utf-8") == "my notes\n"
    assert (generated_project / "custom/keep.txt").read_text(encoding="utf-8") == "custom\n"
    assert _staging_dirs(tmp_path) == []
    report = check_project(generated_project, load_manifest(generated_project))
    assert report.ok is True
    assert any(item.title == "Outdated managed documentation blocks" for item in report.warnings)


def test_force_creates_missing_generated_files(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    (generated_project / "docs/SECURITY.md").unlink()
    (generated_project / "tests/test_health.py").unlink()
    result = generate_project(make_options(output_dir=tmp_path, force=True))
    assert result.created_files == ["docs/SECURITY.md", "tests/test_health.py"]
    assert result.overwritten_files == []
    assert result.preserved_doc_files == []
    assert (generated_project / "docs/SECURITY.md").is_file()
    assert (generated_project / "tests/test_health.py").is_file()
    assert check_project(generated_project, load_manifest(generated_project)).ok is True


def test_force_does_not_require_confirmation_for_docs_only_changes(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    agents = generated_project / "AGENTS.md"
    modified = agents.read_text(encoding="utf-8").replace(
        "_Add project-specific decisions", "MY USER NOTE. _Add project-specific decisions", 1
    )
    agents.write_text(modified, encoding="utf-8", newline="\n")

    def unexpected_confirmation(differing: list[str]) -> bool:
        raise AssertionError(f"confirmation should not be requested: {differing}")

    result = generate_project(
        make_options(output_dir=tmp_path, force=True),
        confirm_overwrite=unexpected_confirmation,
    )
    assert result.overwritten_files == []
    assert result.preserved_doc_files == ["AGENTS.md"]
    assert agents.read_text(encoding="utf-8") == modified


def test_force_declined_confirmation_aborts_without_changes(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    manage = generated_project / "manage.py"
    modified = manage.read_text(encoding="utf-8") + "\n# local edit\n"
    manage.write_text(modified, encoding="utf-8", newline="\n")
    calls: list[list[str]] = []

    def decline(differing: list[str]) -> bool:
        calls.append(list(differing))
        return False

    with pytest.raises(GenerationError, match="Aborted"):
        generate_project(make_options(output_dir=tmp_path, force=True), confirm_overwrite=decline)
    assert calls == [["manage.py"]]
    assert manage.read_text(encoding="utf-8") == modified
    assert _staging_dirs(tmp_path) == []


def test_interrupted_generation_cleans_staging_and_leaves_no_project(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def interrupt(staging: Path, *args: object, **kwargs: object) -> list[str]:
        raise KeyboardInterrupt

    monkeypatch.setattr(generator, "_write_documentation", interrupt)
    with pytest.raises(KeyboardInterrupt):
        generate_project(make_options(output_dir=tmp_path))
    assert not (tmp_path / "demo-site").exists()
    assert _staging_dirs(tmp_path) == []


def test_force_commit_rolls_back_replaced_and_created_files_on_write_error(
    tmp_path: Path,
    generated_project: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_example = generated_project / ".env.example"
    modified_env = env_example.read_text(encoding="utf-8") + "\n# local edit\n"
    env_example.write_text(modified_env, encoding="utf-8", newline="\n")
    labb_yaml = generated_project / "labb.yaml"
    modified_labb = labb_yaml.read_text(encoding="utf-8") + "\n# local edit\n"
    labb_yaml.write_text(modified_labb, encoding="utf-8", newline="\n")
    gitignore = generated_project / ".gitignore"
    gitignore.unlink()

    real_replace = os.replace
    calls = {"count": 0}

    def flaky_replace(src: object, dst: object) -> None:
        calls["count"] += 1
        if calls["count"] == 3:
            raise OSError("simulated disk full")
        real_replace(src, dst)

    monkeypatch.setattr(generator.os, "replace", flaky_replace)
    with pytest.raises(GenerationError, match="Failed while writing generated files"):
        generate_project(make_options(output_dir=tmp_path, force=True))

    assert calls["count"] == 3
    assert env_example.read_text(encoding="utf-8") == modified_env
    assert labb_yaml.read_text(encoding="utf-8") == modified_labb
    assert not gitignore.exists()
    assert not list(generated_project.rglob("*.tmp"))
    assert _staging_dirs(tmp_path) == []


def test_run_uv_lock_reports_missing_uv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(generator.shutil, "which", lambda name: None)
    outcome = run_uv_lock(tmp_path)
    assert outcome.status == "unavailable"
    assert "uv was not found" in outcome.message
    assert not (tmp_path / "uv.lock").exists()


def test_run_uv_lock_reports_failure_without_fabricating_lockfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generator.shutil, "which", lambda name: "uv")

    def failing_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="network unreachable")

    monkeypatch.setattr(generator.subprocess, "run", failing_run)
    outcome = run_uv_lock(tmp_path, timeout=5)
    assert outcome.status == "failed"
    assert "network unreachable" in outcome.message
    assert not (tmp_path / "uv.lock").exists()


def test_run_uv_lock_reports_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(generator.shutil, "which", lambda name: "uv")

    def timed_out(cmd: list[str], **kwargs: object) -> object:
        raise subprocess.TimeoutExpired(cmd="uv lock", timeout=5)

    monkeypatch.setattr(generator.subprocess, "run", timed_out)
    outcome = run_uv_lock(tmp_path, timeout=5)
    assert outcome.status == "failed"
    assert "timed out" in outcome.message


def test_run_uv_lock_requires_real_lockfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generator.shutil, "which", lambda name: "uv")

    def zero_exit_without_file(
        cmd: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(generator.subprocess, "run", zero_exit_without_file)
    outcome = run_uv_lock(tmp_path)
    assert outcome.status == "failed"
    assert not (tmp_path / "uv.lock").exists()


def test_run_uv_lock_success_uses_real_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generator.shutil, "which", lambda name: "C:/fake/uv.exe")
    captured: dict[str, object] = {}

    def successful_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["cmd"] = cmd
        captured.update(kwargs)
        Path(str(kwargs["cwd"]), "uv.lock").write_text("version = 1\n", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(generator.subprocess, "run", successful_run)
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    outcome = run_uv_lock(project_dir)
    assert outcome.status == "created"
    assert captured["cmd"] == ["C:/fake/uv.exe", "lock"]
    assert captured["cwd"] == project_dir
    assert captured["shell"] is False
    assert (project_dir / "uv.lock").is_file()


def test_generate_with_lock_success_reports_created(
    tmp_path: Path, make_options: Callable[..., InitOptions], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_lock(project_dir: Path, *, timeout: int = 300) -> LockOutcome:
        (Path(project_dir) / "uv.lock").write_text("version = 1\n", encoding="utf-8")
        return LockOutcome("created", "Resolved dependencies and wrote uv.lock.")

    monkeypatch.setattr(generator, "run_uv_lock", fake_lock)
    result = generate_project(make_options(output_dir=tmp_path, lock=True))
    assert result.lock.status == "created"
    assert (result.destination / "uv.lock").read_text(encoding="utf-8") == "version = 1\n"
    assert len(result.created_files) == 61
    report = check_project(result.destination, load_manifest(result.destination))
    assert report.ok is True


def test_generate_with_lock_failure_still_generates_project(
    tmp_path: Path, make_options: Callable[..., InitOptions], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        generator, "run_uv_lock", lambda project_dir, **kwargs: LockOutcome("failed", "boom")
    )
    result = generate_project(make_options(output_dir=tmp_path, lock=True))
    assert result.lock.status == "failed"
    assert result.lock.message == "boom"
    assert not (result.destination / "uv.lock").exists()
    report = check_project(result.destination, load_manifest(result.destination))
    assert report.ok is True


def test_generate_rejects_planned_template_before_writing(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    with pytest.raises(PlannedTemplateError):
        generate_project(make_options(output_dir=tmp_path, template_id="fastapi"))
    assert not (tmp_path / "demo-site").exists()


def test_generate_rejects_unsupported_python_or_database(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    with pytest.raises(GenerationError, match="does not support Python"):
        generate_project(make_options(output_dir=tmp_path, python_version="3.10"))
    with pytest.raises(GenerationError, match="does not support database"):
        generate_project(make_options(output_dir=tmp_path, database="postgresql"))
    assert not (tmp_path / "demo-site").exists()


def test_generate_rejects_output_dir_that_is_a_file(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    out_file = tmp_path / "out"
    out_file.write_text("not a directory", encoding="utf-8")
    with pytest.raises(GenerationError, match="not a directory"):
        generate_project(make_options(output_dir=out_file))


def test_generate_reports_missing_packaged_template_directory(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = tmp_path / "missing-template-root"
    monkeypatch.setattr(generator, "_template_base", lambda: missing)
    with pytest.raises(GenerationError, match="missing or empty") as excinfo:
        generate_project(make_options(name="no-template", output_dir=tmp_path / "out"))
    assert "reinstall" in (excinfo.value.hint or "")
    assert not (tmp_path / "out" / "no-template").exists()
    assert _staging_dirs(tmp_path / "out") == []


def test_generate_reports_missing_individual_template_file(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = generator._included_template_files

    def with_missing(tests_enabled: bool, dashboard: bool) -> list[object]:
        return [*real(tests_enabled, dashboard), generator.PurePosixPath("templates_missing.html")]

    monkeypatch.setattr(generator, "_included_template_files", with_missing)
    with pytest.raises(GenerationError, match="Failed to render scaffold template") as excinfo:
        generate_project(make_options(name="missing-template", output_dir=tmp_path / "out"))
    assert "templates_missing.html" in excinfo.value.message
    assert "reinstall" in (excinfo.value.hint or "")
    assert not (tmp_path / "out" / "missing-template").exists()
    assert _staging_dirs(tmp_path / "out") == []


def test_generate_wraps_staging_permission_failure(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def deny(*args: object, **kwargs: object) -> str:
        raise PermissionError("permission denied")

    monkeypatch.setattr(generator.tempfile, "mkdtemp", deny)
    with pytest.raises(GenerationError, match="Could not create a staging directory") as excinfo:
        generate_project(make_options(name="denied-app", output_dir=tmp_path))
    assert "write permission" in (excinfo.value.hint or "")
    assert not (tmp_path / "denied-app").exists()


def test_force_collision_preflight_rejects_file_directory_conflict(
    tmp_path: Path, generated_project: Path, make_options: Callable[..., InitOptions]
) -> None:
    apps_dir = generated_project / "apps"
    shutil.rmtree(apps_dir)
    apps_dir.write_text("a file where a directory must go", encoding="utf-8")
    with pytest.raises(CollisionError, match="exists as a file"):
        generate_project(make_options(output_dir=tmp_path, force=True))
    assert apps_dir.is_file()
    assert _staging_dirs(tmp_path) == []


def test_run_post_install_all_steps_succeed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands: list[list[str]] = []

    monkeypatch.setattr(
        generator.shutil,
        "which",
        lambda name: f"/usr/bin/{name}" if name in {"uv", "npm"} else None,
    )

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(cmd)
        env = kwargs["env"]
        assert isinstance(env, dict)
        assert "VIRTUAL_ENV" not in env
        assert env["PYTHONUTF8"] == "1"
        assert env["PYTHONIOENCODING"] == "utf-8"
        assert kwargs["encoding"] == "utf-8"
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(generator.subprocess, "run", fake_run)
    outcome = generator.run_post_install(tmp_path)
    assert outcome.status == "completed"
    assert [s.step for s in outcome.steps] == ["uv-sync", "npm-install", "labb-build"]
    assert all(s.status == "ok" for s in outcome.steps)
    assert commands == [
        ["/usr/bin/uv", "sync"],
        ["/usr/bin/npm", "install"],
        ["/usr/bin/uv", "run", "labb", "build"],
    ]


def test_run_post_install_gracefully_handles_missing_npm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        generator.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None
    )
    monkeypatch.setattr(
        generator.subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr=""),
    )
    outcome = generator.run_post_install(tmp_path)
    assert outcome.status == "partial"
    by_step = {s.step: s for s in outcome.steps}
    assert by_step["uv-sync"].status == "ok"
    assert by_step["npm-install"].status == "unavailable"
    assert by_step["labb-build"].status == "skipped"
