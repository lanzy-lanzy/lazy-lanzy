"""Packaging and distribution smoke tests.

The lightweight resource checks always run. Building, inspecting, installing,
and running the wheel and sdist requires ``LAZY_LANZY_PACKAGING=1`` because it
invokes the build backend and creates temporary virtual environments.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from collections.abc import Iterator
from importlib.resources import files as resource_files
from importlib.resources.abc import Traversable
from pathlib import Path

import pytest

from lazy_lanzy import __version__

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGING_ENABLED = os.environ.get("LAZY_LANZY_PACKAGING") == "1"
requires_packaging = pytest.mark.skipif(
    not PACKAGING_ENABLED,
    reason="set LAZY_LANZY_PACKAGING=1 to build and install distributions",
)
FORBIDDEN_PATH_PARTS = frozenset(
    {"__pycache__", "node_modules", ".labb", ".venv", ".pytest_cache", ".ruff_cache"}
)
EXPECTED_TEMPLATE_COUNT = 155
EXPECTED_DOC_COUNT = 24


def _walk(base: Traversable, prefix: str = "") -> list[str]:
    entries: list[str] = []
    for child in sorted(base.iterdir(), key=lambda item: item.name):
        rel = f"{prefix}{child.name}"
        if child.is_dir():
            entries.extend(_walk(child, rel + "/"))
        else:
            entries.append(rel)
    return entries


def _source_template_files() -> list[str]:
    root = REPO_ROOT / "src" / "lazy_lanzy" / "templates" / "django_labb"
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())


def _source_documentation_files() -> list[str]:
    root = REPO_ROOT / "src" / "lazy_lanzy" / "documentation"
    return sorted(
        path.relative_to(root).as_posix() for path in root.rglob("*.j2") if path.is_file()
    )


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
        env.pop(key, None)
    env.update(
        {
            "NO_COLOR": "1",
            "TERM": "dumb",
            "COLUMNS": "160",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    return env


def _run(
    cmd: list[str], *, cwd: Path, timeout: int = 600, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        cmd,
        cwd=cwd,
        env=env or _clean_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    return completed


def _assert_ok(completed: subprocess.CompletedProcess[str], label: str) -> str:
    assert completed.returncode == 0, (
        f"{label} failed with exit code {completed.returncode}\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
    return completed.stdout


def test_packaged_resources_include_complete_scaffold_and_docs() -> None:
    package = resource_files("lazy_lanzy")
    template_root = package.joinpath("templates", "django_labb")
    doc_root = package.joinpath("documentation")

    template_files = _walk(template_root)
    assert len(template_files) == EXPECTED_TEMPLATE_COUNT
    assert {"templates/registration/login.html", "tests/test_signin.py"} <= set(template_files)
    assert sorted(template_files) == _source_template_files()
    for required in (
        "manage.py",
        "pyproject.toml",
        "config/settings/base.py",
        "config/settings/development.py",
        "config/settings/production.py",
        "templates/base.html",
        "templates/core/home.html",
        "templates/core/library.html",
        "templates/cotton/dashboard/metric_card.html",
        "apps/core/templatetags/dashboard_metrics.py",
        "static/css/metrics.css",
        "static/js/metrics.js",
        "design/CARD_GUIDELINES.md",
        "templates/cotton/ui/overlay.html",
        "design/COMPONENTS.md",
        "templates/cotton/components/site_header.html",
        "templates/cotton/components/site_footer.html",
        "static_src/input.css",
        "static/css/output.css",
        "labb.yaml",
        "package.json",
        "_gitignore",
        "_python-version",
    ):
        assert required in template_files
    assert not any(FORBIDDEN_PATH_PARTS.intersection(part.split("/")) for part in template_files)

    css = template_root.joinpath("static", "css", "output.css").read_text(encoding="utf-8")
    assert css.startswith("/*! tailwindcss v4.3.5")
    assert "placeholder stylesheet" not in css[:600]
    assert len(css.encode("utf-8")) > 20_000

    doc_files = sorted(_walk(doc_root))
    assert len([name for name in doc_files if name.endswith(".j2")]) == EXPECTED_DOC_COUNT
    assert sorted(name for name in doc_files if name.endswith(".j2")) == (
        _source_documentation_files()
    )
    assert "docs/SECURITY.md.j2" in doc_files
    assert "AGENTS.md.j2" in doc_files
    assert "README.md.j2" in doc_files
    assert not any(FORBIDDEN_PATH_PARTS.intersection(part.split("/")) for part in doc_files)


def test_packaged_metadata_declares_console_script_and_python_range() -> None:
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'lazy-lanzy = "lazy_lanzy.cli:app"' in pyproject
    assert 'requires-python = ">=3.11"' in pyproject
    assert "hatchling" in pyproject
    for dependency in ("jinja2", "pyyaml", "rich", "typer"):
        assert f'"{dependency}' in pyproject


@pytest.fixture(scope="module")
def distributions(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Path, Path]]:
    if not PACKAGING_ENABLED:
        pytest.skip("set LAZY_LANZY_PACKAGING=1 to build distributions")
    outdir = tmp_path_factory.mktemp("dist")
    completed = _run(
        [sys.executable, "-m", "build", "--outdir", str(outdir), str(REPO_ROOT)],
        cwd=REPO_ROOT,
        timeout=600,
    )
    _assert_ok(completed, "python -m build")
    wheels = sorted(outdir.glob(f"lazy_lanzy-{__version__}-*.whl"))
    sdists = sorted(outdir.glob(f"lazy_lanzy-{__version__}.tar.gz"))
    assert len(wheels) == 1, f"expected one wheel, found: {wheels}"
    assert len(sdists) == 1, f"expected one sdist, found: {sdists}"
    yield wheels[0], sdists[0]


@requires_packaging
@pytest.mark.packaging
def test_wheel_contains_assets_entry_point_and_clean_metadata(
    distributions: tuple[Path, Path],
) -> None:
    wheel, _ = distributions
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        assert "lazy_lanzy/__init__.py" in names
        assert "lazy_lanzy/cli.py" in names
        assert "lazy_lanzy/py.typed" in names
        assert not any(FORBIDDEN_PATH_PARTS.intersection(name.split("/")) for name in names)
        assert not any(name.endswith((".pyc", ".pyo")) for name in names)
        assert {"lazy_lanzy/audit.js", "lazy_lanzy/audit.py"} <= set(names)
        assert not any(name.startswith("tests/") for name in names)

        for rel in _source_template_files():
            assert f"lazy_lanzy/templates/django_labb/{rel}" in names
        for rel in _source_documentation_files():
            assert f"lazy_lanzy/documentation/{rel}" in names

        dist_infos = sorted(
            name for name in names if name.startswith(f"lazy_lanzy-{__version__}.dist-info/")
        )
        assert dist_infos
        metadata_name = next(name for name in dist_infos if name.endswith("/METADATA"))
        metadata = archive.read(metadata_name).decode("utf-8")
        assert "Name: lazy-lanzy" in metadata
        assert f"Version: {__version__}" in metadata
        assert "Requires-Python: >=3.11" in metadata
        for dependency in ("jinja2", "pyyaml", "rich", "typer"):
            assert f"Requires-Dist: {dependency}" in metadata

        entry_name = next(name for name in names if name.endswith("/entry_points.txt"))
        entry_points = archive.read(entry_name).decode("utf-8")
        assert "[console_scripts]" in entry_points
        assert "lazy-lanzy = lazy_lanzy.cli:app" in entry_points


@requires_packaging
@pytest.mark.packaging
def test_sdist_contains_sources_tests_docs_and_publishing_files(
    distributions: tuple[Path, Path],
) -> None:
    _, sdist = distributions
    with tarfile.open(sdist, "r:gz") as archive:
        members = [member for member in archive.getmembers() if member.isfile()]
        names = {member.name for member in members}
        prefix = f"lazy_lanzy-{__version__}/"
        assert all(name.startswith(prefix) for name in names)
        relative = {name[len(prefix) :] for name in names}

        for required in (
            "pyproject.toml",
            "README.md",
            "CHANGELOG.md",
            "PUBLISHING.md",
            "LICENSE",
            "src/lazy_lanzy/__init__.py",
            "src/lazy_lanzy/cli.py",
            "src/lazy_lanzy/templates/django_labb/manage.py",
            "src/lazy_lanzy/templates/django_labb/static/css/output.css",
            "src/lazy_lanzy/documentation/AGENTS.md.j2",
            "src/lazy_lanzy/documentation/docs/SECURITY.md.j2",
            "tests/conftest.py",
            "tests/test_cli.py",
            "tests/test_generation.py",
            "tests/test_packaging.py",
        ):
            assert required in relative, required

        for rel in _source_template_files():
            assert f"src/lazy_lanzy/templates/django_labb/{rel}" in relative
        for rel in _source_documentation_files():
            assert f"src/lazy_lanzy/documentation/{rel}" in relative
        assert not any(FORBIDDEN_PATH_PARTS.intersection(name.split("/")) for name in relative)
        assert not any(name.endswith((".pyc", ".pyo", ".tmp")) for name in relative)
        assert not any(name.startswith(("dist/", "build/")) for name in relative)


def _venv_paths(venv: Path) -> tuple[Path, Path, Path]:
    if os.name == "nt":
        scripts = venv / "Scripts"
        return scripts / "python.exe", scripts / "lazy-lanzy.exe", scripts
    scripts = venv / "bin"
    return scripts / "python", scripts / "lazy-lanzy", scripts


def _install_and_smoke(artifact: Path, work_root: Path, label: str) -> None:
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is required for the distribution smoke test")
    venv = work_root / f"{label}-venv"
    project_parent = work_root / f"{label}-projects"
    project_parent.mkdir(parents=True)
    unrelated = work_root / f"{label}-cwd"
    unrelated.mkdir(parents=True)

    env = _clean_env()
    _assert_ok(
        _run([uv, "venv", "--python", sys.executable, str(venv)], cwd=unrelated),
        f"uv venv for {label}",
    )
    venv_python, cli_exe, _ = _venv_paths(venv)
    assert venv_python.is_file()

    _assert_ok(
        _run(
            [uv, "pip", "install", "--python", str(venv_python), str(artifact)],
            cwd=unrelated,
            timeout=600,
            env=env,
        ),
        f"install {label}",
    )
    assert cli_exe.is_file()

    version = _assert_ok(_run([str(cli_exe), "--version"], cwd=unrelated), f"{label} --version")
    assert version.strip() == f"lazy-lanzy {__version__}"

    listing = _assert_ok(_run([str(cli_exe), "shortcuts"], cwd=unrelated), f"{label} shortcuts")
    for alias in ("uvd", "uvm", "uvmi", "uvsu", "uvr"):
        executable = cli_exe.with_name(alias + cli_exe.suffix)
        assert executable.is_file()
        assert alias in listing
    assert "makemigrations" in _assert_ok(
        _run([str(cli_exe.with_name("uvd" + cli_exe.suffix))], cwd=unrelated), f"{label} uvd"
    )

    installed = _assert_ok(
        _run(
            [
                str(cli_exe),
                "init",
                "packaged-app",
                "--yes",
                "--output-dir",
                str(project_parent),
            ],
            cwd=unrelated,
        ),
        f"{label} init",
    )
    assert "Success: generated Packaged App" in installed
    assert "Files created: 60" in installed

    project = project_parent / "packaged-app"
    assert (project / "manage.py").is_file()
    assert (project / ".python-version").read_text(encoding="utf-8").strip() == "3.12"
    assert (project / ".gitignore").is_file()
    assert (project / "AGENTS.md").is_file()
    assert (project / "docs/SECURITY.md").is_file()
    assert (project / "static/css/output.css").stat().st_size > 20_000
    assert not (project / "uv.lock").exists()
    assert not (project / "node_modules").exists()
    assert not (project / ".labb").exists()
    manifest = json.loads((project / ".lazy-lanzy.json").read_text(encoding="utf-8"))
    assert manifest["options"]["ai_docs"] is True
    assert manifest["template"]["id"] == "django-labb"

    checked = _assert_ok(
        _run([str(cli_exe), "check", "--strict", "--path", str(project)], cwd=unrelated),
        f"{label} check",
    )
    assert "PASS" in checked

    dry = _assert_ok(
        _run([str(cli_exe), "docs", "--dry-run", "--path", str(project)], cwd=unrelated),
        f"{label} docs --dry-run",
    )
    assert "no files were written" in " ".join(dry.split())
    assert "16 unchanged" in " ".join(dry.split())

    _assert_ok(
        _run(
            [
                str(cli_exe),
                "init",
                "dash",
                "--dashboard-theme",
                "neumorphic",
                "--yes",
                "-o",
                str(project_parent),
            ],
            cwd=unrelated,
        ),
        f"{label} dashboard",
    )
    dash = project_parent / "dash"
    assert (dash / "templates/core/components.html").is_file()
    assert not (dash / "static/js/custom-theme.js").exists()
    _assert_ok(
        _run([str(cli_exe), "ui", "customize", "--path", str(dash)], cwd=unrelated),
        f"{label} opt-in theme editor",
    )
    assert (dash / "static/js/custom-theme.js").is_file()
    assert (dash / "templates/layouts/auth.html").is_file()
    assert (dash / "apps/accounts/urls.py").is_file()
    assert (dash / "tests/test_accounts.py").is_file()
    assert (dash / "static/vendor/alpine.min.js").stat().st_size > 10000
    _assert_ok(
        _run([str(cli_exe), "check", "--strict", str(dash)], cwd=unrelated),
        f"{label} dashboard check",
    )
    report = _assert_ok(
        _run([str(cli_exe), "ui", "audit", "--json", "-p", str(dash)], cwd=unrelated),
        f"{label} audit",
    )
    assert json.loads(report)["status"] == "passed"
    for command in (["ui", "review"], ["ui", "recommend", "metrics"], ["ai", "brief"]):
        result = _assert_ok(
            _run([str(cli_exe), *command, "--json", "-p", str(dash)], cwd=unrelated),
            f"{label} {command}",
        )
        assert json.loads(result)["ok"]

    _assert_ok(
        _run([str(cli_exe), "add", "crud", "products", "--path", str(dash)], cwd=unrelated),
        f"{label} CRUD generator",
    )
    assert (dash / "apps/products/templates/products/list.html").is_file()

    roadmap = _assert_ok(_run([str(cli_exe), "templates"], cwd=unrelated), f"{label} templates")
    assert "django-labb" in roadmap
    assert "NOT available" in roadmap


@requires_packaging
@pytest.mark.packaging
def test_wheel_installs_and_runs_cli_from_another_directory(
    distributions: tuple[Path, Path], tmp_path: Path
) -> None:
    _install_and_smoke(distributions[0], tmp_path, "wheel")


@requires_packaging
@pytest.mark.packaging
def test_sdist_installs_and_runs_cli_from_another_directory(
    distributions: tuple[Path, Path], tmp_path: Path
) -> None:
    _install_and_smoke(distributions[1], tmp_path, "sdist")
