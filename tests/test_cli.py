"""CLI tests for init, check, docs, templates, help, and exit codes."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lazy_lanzy import __version__, cli, config, generator
from lazy_lanzy.config import InitOptions
from lazy_lanzy.docs_generator import USER_END
from lazy_lanzy.generator import InstallOutcome, InstallStepOutcome, LockOutcome
from lazy_lanzy.inspection import load_manifest

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

runner = CliRunner(env={"NO_COLOR": "1", "TERM": "dumb"})


def _flat(text: str) -> str:
    return " ".join(_ANSI_RE.sub("", text).split())


def _init_project(
    tmp_path: Path, make_options: Callable[..., InitOptions], name: str = "demo-site"
) -> Path:
    options = make_options(name=name, output_dir=tmp_path)
    result = generator.generate_project(options)
    return result.destination


def test_help_version_and_command_help() -> None:
    root_help = runner.invoke(cli.app, ["--help"])
    assert root_help.exit_code == 0
    text = _flat(root_help.output)
    for expected in ("init", "check", "docs", "templates", "AI-first"):
        assert expected in text

    version = runner.invoke(cli.app, ["--version"])
    assert version.exit_code == 0
    assert version.output.strip() == f"lazy-lanzy {__version__}"

    init_help = runner.invoke(cli.app, ["init", "--help"])
    assert init_help.exit_code == 0
    init_text = _flat(init_help.output)
    for flag in (
        "--template",
        "--output-dir",
        "--python-version",
        "--database",
        "--dashboard",
        "--no-dashboard",
        "--dashboard-theme",
        "--docs",
        "--no-docs",
        "--tests",
        "--no-tests",
        "--yes",
        "--force",
        "--lock",
        "--install",
        "--no-install",
    ):
        assert flag in init_text

    check_help = runner.invoke(cli.app, ["check", "--help"])
    assert check_help.exit_code == 0
    assert "--strict" in check_help.output
    assert "--json" in check_help.output
    assert "--path" in check_help.output

    docs_help = runner.invoke(cli.app, ["docs", "--help"])
    assert docs_help.exit_code == 0
    assert "--dry-run" in docs_help.output
    assert "--diff" in docs_help.output
    assert "--path" in docs_help.output

    templates_help = runner.invoke(cli.app, ["templates", "--help"])
    assert templates_help.exit_code == 0
    assert "roadmap" in templates_help.output.lower()

    no_args = runner.invoke(cli.app, [])
    assert "init" in no_args.output
    assert "check" in no_args.output


def test_templates_command_separates_available_from_roadmap() -> None:
    result = runner.invoke(cli.app, ["templates"])
    assert result.exit_code == 0
    flat = _flat(result.output)
    assert "Available templates" in flat
    assert "django-labb" in flat
    assert config.SCAFFOLD_VERSION in flat
    assert "uv-lock" in flat
    assert "requires network" in flat
    assert "Roadmap - planned presets, NOT available in this release" in flat
    for planned in (
        "django-basic",
        "django-enterprise",
        "django-htmx",
        "fastapi",
        "python-cli",
        "python-library",
    ):
        assert planned in flat
    assert "not available" in flat
    assert "cannot be selected yet" in flat


def test_templates_command_json_output() -> None:
    result = runner.invoke(cli.app, ["templates", "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert [item["id"] for item in payload["available"]] == [
        "django-labb",
        "django-portfolio",
        "django-rest-api",
    ]
    assert payload["available"][0]["version"] == config.SCAFFOLD_VERSION
    assert payload["available"][0]["status"] == "available"
    planned_ids = {item["id"] for item in payload["planned"]}
    assert {"django-basic", "django-htmx", "fastapi", "python-cli"} <= planned_ids
    assert all(item["status"] == "planned" for item in payload["planned"])


def test_init_yes_noninteractive_creates_valid_project(tmp_path: Path) -> None:
    result = runner.invoke(cli.app, ["init", "demo-app", "--yes", "--output-dir", str(tmp_path)])
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "Success: generated Demo App" in flat
    assert "Files created: 60" in flat
    assert "uv.lock: not created" in flat
    assert "Next steps" in flat
    assert "uv sync" in flat

    root = tmp_path / "demo-app"
    manifest = load_manifest(root)
    assert manifest.project_name == "demo-app"
    assert manifest.project_title == "Demo App"
    assert manifest.ai_docs is True
    assert manifest.tests_enabled is True
    assert manifest.python_version == "3.12"
    assert manifest.database == "sqlite"
    assert manifest.template_id == "django-labb"
    assert not (root / "uv.lock").exists()

    check = runner.invoke(cli.app, ["check", "--path", str(root)])
    assert check.exit_code == 0, check.output
    assert "PASS" in check.output


def test_init_yes_with_options_and_flags(tmp_path: Path) -> None:
    result = runner.invoke(
        cli.app,
        [
            "init",
            "flag-app",
            "--template",
            "django-labb",
            "--output-dir",
            str(tmp_path),
            "--python-version",
            "3.13",
            "--database",
            "sqlite",
            "--no-docs",
            "--no-tests",
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.output
    root = tmp_path / "flag-app"
    manifest = load_manifest(root)
    assert manifest.python_version == "3.13"
    assert manifest.ai_docs is False
    assert manifest.tests_enabled is False
    assert not (root / "tests").exists()
    assert not (root / "docs").exists()
    assert not (root / "AGENTS.md").exists()
    assert (root / "README.md").is_file()
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert "pytest" not in pyproject
    assert "ruff" not in pyproject
    check = runner.invoke(cli.app, ["check", str(root)])
    assert check.exit_code == 0, check.output


def test_init_noninteractive_without_yes_is_usage_error(tmp_path: Path) -> None:
    result = runner.invoke(cli.app, ["init", "demo", "--output-dir", str(tmp_path)])
    assert result.exit_code == 2
    flat = _flat(result.output)
    assert "Interactive prompts need a terminal" in flat
    assert "--yes" in flat
    assert not (tmp_path / "demo").exists()


def test_init_yes_without_project_name_is_usage_error(tmp_path: Path) -> None:
    result = runner.invoke(cli.app, ["init", "--yes", "--output-dir", str(tmp_path)])
    assert result.exit_code == 2
    assert "project name is required" in _flat(result.output).lower()


@pytest.mark.parametrize(
    ("extra_args", "expected"),
    [
        (["1bad"], "Invalid project name"),
        (["../escape"], "Invalid project name"),
        (["my app"], "Invalid project name"),
        (["class"], "does not produce a valid Python identifier"),
        (["demo", "--python-version", "3.9"], "Unsupported Python version"),
        (["demo", "--database", "postgres"], "Unsupported database"),
        (["demo", "--template", "fastapi"], "roadmap"),
        (["demo", "--template", "nope"], "Unknown template"),
    ],
)
def test_init_rejects_invalid_options(tmp_path: Path, extra_args: list[str], expected: str) -> None:
    result = runner.invoke(cli.app, ["init", *extra_args, "--yes", "--output-dir", str(tmp_path)])
    assert result.exit_code == 2, result.output
    flat = _flat(result.output)
    assert "Error:" in flat
    assert expected in flat
    assert not any(path.is_dir() for path in tmp_path.iterdir())


def test_init_interactive_prompts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    inputs = "\n".join(
        [
            "interactive-demo",
            "",
            "minimal",
            "docs,install",
            "done",
            str(tmp_path),
            "3.13",
            "sqlite",
            "y",
            "",
        ]
    )
    result = runner.invoke(cli.app, ["init"], input=inputs)
    assert result.exit_code == 0, result.output
    root = tmp_path / "interactive-demo"
    assert root.is_dir()
    manifest = load_manifest(root)
    assert manifest.project_name == "interactive-demo"
    assert manifest.python_version == "3.13"
    assert manifest.database == "sqlite"
    assert manifest.ai_docs is False
    assert manifest.tests_enabled is True
    assert "Project name" in result.output
    assert "Template" in result.output
    assert "Python version" in result.output
    assert "AI documentation" in result.output
    assert "Tests and lint configuration" in result.output
    assert "Install dependencies" in result.output


def test_init_interactive_reprompts_on_invalid_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    inputs = "\n".join(
        [
            "9invalid",
            "good-app",
            "fastapi",
            "",
            "minimal",
            "docs,tests,install",
            "done",
            str(tmp_path),
            "3.10",
            "3.14",
            "postgres",
            "sqlite",
            "y",
        ]
    )
    result = runner.invoke(cli.app, ["init"], input=inputs)
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "Invalid value" in flat
    assert "roadmap" in flat
    assert "Unsupported database" in flat
    root = tmp_path / "good-app"
    manifest = load_manifest(root)
    assert manifest.python_version == "3.14"
    assert manifest.ai_docs is False
    assert manifest.tests_enabled is False


def test_init_aborted_prompt_exits_130(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    result = runner.invoke(cli.app, ["init"], input="")
    assert result.exit_code == 130
    assert "Aborted" in result.output


def test_init_collision_and_force_flow(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    root = _init_project(tmp_path, make_options)
    manage = root / "manage.py"
    fresh_manage = manage.read_text(encoding="utf-8")
    manage.write_text(fresh_manage + "\n# local change\n", encoding="utf-8", newline="\n")
    agents = root / "AGENTS.md"
    agents_text = agents.read_text(encoding="utf-8").replace(
        "_Add project-specific decisions", "USER NOTE. _Add project-specific decisions", 1
    )
    agents.write_text(agents_text, encoding="utf-8", newline="\n")
    (root / ".env").write_text("DJANGO_SECRET_KEY=keep\n", encoding="utf-8")

    collision = runner.invoke(
        cli.app, ["init", "demo-site", "--yes", "--output-dir", str(tmp_path)]
    )
    assert collision.exit_code == 1
    flat_collision = _flat(collision.output)
    assert "Destination already exists and is not empty" in flat_collision
    assert "--force" in flat_collision
    assert manage.read_text(encoding="utf-8") == fresh_manage + "\n# local change\n"
    assert agents.read_text(encoding="utf-8") == agents_text

    forced = runner.invoke(
        cli.app,
        ["init", "demo-site", "--force", "--yes", "--output-dir", str(tmp_path)],
    )
    assert forced.exit_code == 0, forced.output
    flat_forced = _flat(forced.output)
    assert "Replaced (1)" in flat_forced
    assert "Preserved documentation (1)" in flat_forced
    assert "AGENTS.md" in flat_forced
    assert ".env" in flat_forced
    assert "lazy-lanzy docs" in flat_forced
    assert manage.read_text(encoding="utf-8") == fresh_manage
    assert agents.read_text(encoding="utf-8") == agents_text
    assert (root / ".env").read_text(encoding="utf-8") == "DJANGO_SECRET_KEY=keep\n"


def test_init_force_interactive_confirmation_decline_and_accept(
    tmp_path: Path,
    make_options: Callable[..., InitOptions],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _init_project(tmp_path, make_options)
    manage = root / "manage.py"
    fresh = manage.read_text(encoding="utf-8")
    manage.write_text(fresh + "\n# edit\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(cli, "_stdin_is_tty", lambda: True)
    base_args = [
        "init",
        "demo-site",
        "--template",
        "django-labb",
        "--output-dir",
        str(tmp_path),
        "--python-version",
        "3.12",
        "--database",
        "sqlite",
        "--docs",
        "--tests",
        "--no-install",
        "--no-dashboard",
        "--force",
    ]
    declined = runner.invoke(cli.app, base_args, input="n\n")
    assert declined.exit_code == 1
    assert "Aborted: no files were changed." in _flat(declined.output)
    assert "manage.py" in declined.output
    assert manage.read_text(encoding="utf-8") == fresh + "\n# edit\n"

    accepted = runner.invoke(cli.app, base_args, input="y\n")
    assert accepted.exit_code == 0, accepted.output
    assert manage.read_text(encoding="utf-8") == fresh
    assert "Replaced (1)" in _flat(accepted.output)


def test_init_install_success_updates_next_steps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called_dirs: list[Path] = []

    def fake_install(project_dir: Path, *, timeout: int = 300) -> InstallOutcome:
        called_dirs.append(project_dir)
        return InstallOutcome(
            status="completed",
            steps=(
                InstallStepOutcome("uv-sync", "ok", "Installed Python dependencies."),
                InstallStepOutcome("npm-install", "ok", "Installed node_modules."),
                InstallStepOutcome("labb-build", "ok", "Built CSS."),
            ),
        )

    monkeypatch.setattr(generator, "run_post_install", fake_install)
    result = runner.invoke(
        cli.app,
        ["init", "ready-app", "--yes", "--install", "--output-dir", str(tmp_path)],
    )
    assert result.exit_code == 0, result.output
    assert called_dirs == [(tmp_path / "ready-app").resolve()]
    flat = _flat(result.output)
    assert "uv-sync: Installed Python dependencies." in flat
    assert "npm-install: Installed node_modules." in flat
    assert "labb-build: Built CSS." in flat
    assert "uv run labb dev" in flat
    assert "uv run labb build" in flat
    assert "  uv sync\n" not in result.output


def test_init_install_partial_when_npm_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_install(project_dir: Path, *, timeout: int = 300) -> InstallOutcome:
        return InstallOutcome(
            status="partial",
            steps=(
                InstallStepOutcome("uv-sync", "ok", "Installed Python dependencies."),
                InstallStepOutcome("npm-install", "unavailable", "npm was not found on PATH."),
                InstallStepOutcome("labb-build", "skipped", "Skipped labb build."),
            ),
        )

    monkeypatch.setattr(generator, "run_post_install", fake_install)
    result = runner.invoke(
        cli.app,
        ["init", "partial-app", "--yes", "--install", "--output-dir", str(tmp_path)],
    )
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "npm was not found on PATH." in flat
    assert "npm install" in flat
    assert "uv run labb build" in flat
    assert "uv run labb dev" in flat


def test_init_lock_success_and_reporting(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_lock(project_dir: Path, *, timeout: int = 300) -> LockOutcome:
        (Path(project_dir) / "uv.lock").write_text("version = 1\n", encoding="utf-8")
        return LockOutcome("created", "Resolved dependencies and wrote uv.lock with `uv lock`.")

    monkeypatch.setattr(generator, "run_uv_lock", fake_lock)
    result = runner.invoke(
        cli.app, ["init", "locked-app", "--lock", "--yes", "--output-dir", str(tmp_path)]
    )
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "uv.lock: Resolved dependencies and wrote uv.lock" in flat
    root = tmp_path / "locked-app"
    assert (root / "uv.lock").is_file()
    check = runner.invoke(cli.app, ["check", "--path", str(root)])
    assert check.exit_code == 0, check.output


def test_init_lock_failure_still_generates_and_reports_limitation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    message = (
        "`uv lock` failed (network unreachable). The project was still generated; "
        "run `uv lock` inside the project after fixing the cause."
    )
    monkeypatch.setattr(
        generator, "run_uv_lock", lambda project_dir, **kwargs: LockOutcome("failed", message)
    )
    result = runner.invoke(
        cli.app, ["init", "unlocked-app", "--lock", "--yes", "--output-dir", str(tmp_path)]
    )
    assert result.exit_code == 0, result.output
    flat = _flat(result.output)
    assert "uv.lock was not created" in flat
    assert "network unreachable" in flat
    assert "run `uv lock` inside the project" in flat
    root = tmp_path / "unlocked-app"
    assert root.is_dir()
    assert not (root / "uv.lock").exists()
    check = runner.invoke(cli.app, ["check", "--path", str(root)])
    assert check.exit_code == 0, check.output


def test_check_success_json_and_argument_handling(generated_project: Path, tmp_path: Path) -> None:
    from_cwd = runner.invoke(cli.app, ["check"])
    # Not inside a generated project, so this must fail cleanly.
    assert from_cwd.exit_code == 1
    assert "No .lazy-lanzy.json found" in _flat(from_cwd.output)
    assert "--path" in _flat(from_cwd.output)

    by_option = runner.invoke(cli.app, ["check", "--path", str(generated_project)])
    assert by_option.exit_code == 0, by_option.output
    assert "PASS" in by_option.output
    assert "errors: 0" in _flat(by_option.output)

    by_position = runner.invoke(cli.app, ["check", str(generated_project)])
    assert by_position.exit_code == 0, by_position.output

    json_result = runner.invoke(cli.app, ["check", "--json", "--path", str(generated_project)])
    assert json_result.exit_code == 0, json_result.output
    data = json.loads(json_result.output)
    assert data["passed"] is True
    assert data["project"] == "demo-site"
    assert data["summary"]["errors"] == 0
    assert data["summary"]["warnings"] == 0
    assert data["strict"] is False
    assert len(data["items"]) == (
        data["summary"]["ok"] + data["summary"]["warnings"] + data["summary"]["errors"]
    )

    both = runner.invoke(
        cli.app, ["check", str(generated_project), "--path", str(generated_project)]
    )
    assert both.exit_code == 2
    assert "not both" in _flat(both.output)

    missing = tmp_path / "empty-dir"
    missing.mkdir()
    no_manifest = runner.invoke(cli.app, ["check", "--path", str(missing)])
    assert no_manifest.exit_code == 1
    assert "No .lazy-lanzy.json" in _flat(no_manifest.output)

    nonexistent = runner.invoke(cli.app, ["check", "--path", str(tmp_path / "nope")])
    assert nonexistent.exit_code == 2
    assert "does not exist" in _flat(nonexistent.output)

    file_path = tmp_path / "some-file.txt"
    file_path.write_text("x", encoding="utf-8")
    not_dir = runner.invoke(cli.app, ["check", "--path", str(file_path)])
    assert not_dir.exit_code == 2
    assert "not a directory" in _flat(not_dir.output)


def test_check_failure_and_strict_exit_codes(generated_project: Path, project_copy: Path) -> None:
    (generated_project / "manage.py").unlink()
    failed = runner.invoke(cli.app, ["check", "--path", str(generated_project)])
    assert failed.exit_code == 1
    flat = _flat(failed.output)
    assert "FAIL" in flat
    assert "Core project files" in flat
    assert "manage.py" in flat
    assert "Hint:" in flat

    failed_json = runner.invoke(cli.app, ["check", "--json", "--path", str(generated_project)])
    assert failed_json.exit_code == 1
    data = json.loads(failed_json.output)
    assert data["passed"] is False
    assert data["summary"]["errors"] >= 1

    (project_copy / "CONTRIBUTING.md").write_text("# manual\n", encoding="utf-8")
    normal = runner.invoke(cli.app, ["check", "--path", str(project_copy)])
    assert normal.exit_code == 0, normal.output
    assert "Unmanaged documentation files" in _flat(normal.output)
    assert "PASS" in normal.output

    strict = runner.invoke(cli.app, ["check", "--strict", "--path", str(project_copy)])
    assert strict.exit_code == 1
    strict_flat = _flat(strict.output)
    assert "FAIL" in strict_flat
    assert "strict mode" in strict_flat
    assert "Warnings (strict mode treats these as failures)" in strict_flat


def test_docs_dry_run_diff_and_apply_are_safe_and_idempotent(
    generated_project: Path,
) -> None:
    agents = generated_project / "AGENTS.md"
    original = agents.read_text(encoding="utf-8")
    modified = original.replace(
        "The generated block describes the scaffold as Lazy-Lanzy produced it.",
        "STALE MANAGED CONTENT",
        1,
    ).replace(USER_END, "USER NOTE THAT MUST SURVIVE.\n" + USER_END, 1)
    agents.write_text(modified, encoding="utf-8", newline="\n")

    dry = runner.invoke(cli.app, ["docs", "--dry-run", "--path", str(generated_project)])
    assert dry.exit_code == 0, dry.output
    dry_flat = _flat(dry.output)
    assert "Would update AGENTS.md" in dry_flat
    assert "no files were written" in dry_flat
    assert agents.read_text(encoding="utf-8") == modified

    diff = runner.invoke(cli.app, ["docs", "--diff", "--path", str(generated_project)])
    assert diff.exit_code == 0, diff.output
    assert "Unified diff" in diff.output
    assert "--- a/AGENTS.md" in diff.output
    assert "+++ b/AGENTS.md" in diff.output
    assert "STALE MANAGED CONTENT" in diff.output
    assert "The generated block describes the scaffold" in diff.output
    assert agents.read_text(encoding="utf-8") == modified

    applied = runner.invoke(cli.app, ["docs", "--path", str(generated_project)])
    assert applied.exit_code == 0, applied.output
    assert "Documentation refreshed: 0 created, 1 updated" in _flat(applied.output)
    updated = agents.read_text(encoding="utf-8")
    assert "STALE MANAGED CONTENT" not in updated
    assert "USER NOTE THAT MUST SURVIVE." in updated

    again = runner.invoke(cli.app, ["docs", "--path", str(generated_project)])
    assert again.exit_code == 0, again.output
    assert "Documentation is up to date." in _flat(again.output)
    assert agents.read_text(encoding="utf-8") == updated

    check = runner.invoke(cli.app, ["check", "--path", str(generated_project)])
    assert check.exit_code == 0, check.output


def test_docs_command_enables_ai_docs_on_no_docs_project(
    tmp_path: Path, make_options: Callable[..., InitOptions]
) -> None:
    root = tmp_path / "plain-app"
    generator.generate_project(make_options(name="plain-app", ai_docs=False, output_dir=tmp_path))
    assert load_manifest(root).ai_docs is False

    dry = runner.invoke(cli.app, ["docs", "--dry-run", "--path", str(root)])
    assert dry.exit_code == 0, dry.output
    assert "15 to create, 1 to update" in _flat(dry.output)
    assert not (root / "AGENTS.md").exists()

    applied = runner.invoke(cli.app, ["docs", "--path", str(root)])
    assert applied.exit_code == 0, applied.output
    assert "15 created, 1 updated" in _flat(applied.output)
    assert load_manifest(root).ai_docs is True
    assert (root / "AGENTS.md").is_file()
    assert "Start with [AGENTS.md](AGENTS.md)" in (root / "README.md").read_text(encoding="utf-8")

    again = runner.invoke(cli.app, ["docs", "--path", str(root)])
    assert again.exit_code == 0, again.output
    assert "Documentation is up to date." in _flat(again.output)
    check = runner.invoke(cli.app, ["check", "--strict", "--path", str(root)])
    assert check.exit_code == 0, check.output


def test_docs_conflicts_and_skips_exit_nonzero_without_overwriting(
    generated_project: Path,
) -> None:
    readme = generated_project / "README.md"
    readme_text = readme.read_text(encoding="utf-8")
    readme.write_text(
        readme_text.replace(
            "<!-- lazy-lanzy:managed:begin -->",
            "<!-- lazy-lanzy:managed:begin -->\n<!-- lazy-lanzy:managed:begin -->",
            1,
        ),
        encoding="utf-8",
        newline="\n",
    )
    conflict_bytes = readme.read_bytes()
    contributing = generated_project / "CONTRIBUTING.md"
    contributing.write_text("# Hand-written\n", encoding="utf-8", newline="\n")
    (generated_project / "docs/SECURITY.md").unlink()
    agents = generated_project / "AGENTS.md"
    agents.write_text(
        agents.read_text(encoding="utf-8").replace(
            "The generated block describes the scaffold as Lazy-Lanzy produced it.",
            "STALE TEXT",
            1,
        ),
        encoding="utf-8",
        newline="\n",
    )

    dry = runner.invoke(cli.app, ["docs", "--dry-run", "--path", str(generated_project)])
    assert dry.exit_code == 1
    dry_flat = _flat(dry.output)
    assert "Conflicts (1) - left untouched" in dry_flat
    assert "README.md" in dry_flat
    assert "Skipped (1) - not managed by lazy-lanzy" in dry_flat
    assert "CONTRIBUTING.md" in dry_flat
    assert "Would create docs/SECURITY.md" in dry_flat
    assert "Would update AGENTS.md" in dry_flat
    assert "Action needed: 1 conflicting file(s)" in dry_flat
    assert not (generated_project / "docs/SECURITY.md").exists()
    assert readme.read_bytes() == conflict_bytes
    assert contributing.read_text(encoding="utf-8") == "# Hand-written\n"

    applied = runner.invoke(cli.app, ["docs", "--path", str(generated_project)])
    assert applied.exit_code == 1
    applied_flat = _flat(applied.output)
    assert "Documentation refreshed: 1 created, 1 updated" in applied_flat
    assert "1 skipped, 1 conflicts" in applied_flat
    assert (generated_project / "docs/SECURITY.md").is_file()
    assert readme.read_bytes() == conflict_bytes
    assert contributing.read_text(encoding="utf-8") == "# Hand-written\n"
    agents_after = agents.read_text(encoding="utf-8")
    assert "STALE TEXT" not in agents_after
    assert "<!-- lazy-lanzy:managed:end -->" in agents_after


def test_docs_missing_manifest_and_bad_path(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    missing = runner.invoke(cli.app, ["docs", "--path", str(empty)])
    assert missing.exit_code == 1
    assert "No .lazy-lanzy.json" in _flat(missing.output)

    nonexistent = runner.invoke(cli.app, ["docs", "--path", str(tmp_path / "nope")])
    assert nonexistent.exit_code == 2
    assert "does not exist" in _flat(nonexistent.output)


def test_python_module_entry_point(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "lazy_lanzy", "--version"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == f"lazy-lanzy {__version__}"
