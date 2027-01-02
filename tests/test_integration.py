"""Optional end-to-end test: install, check, test, build CSS, and serve a project.

Requires Node/npm and network access for the generated project's dependencies,
so it only runs when ``LAZY_LANZY_INTEGRATION=1``.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest

from lazy_lanzy.config import SUPPORTED_DASHBOARD_THEMES, InitOptions, validate_project_name
from lazy_lanzy.crud import add_crud
from lazy_lanzy.generator import generate_project
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.validator import check_project

INTEGRATION_ENABLED = os.environ.get("LAZY_LANZY_INTEGRATION") == "1"


def _env_with(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env.update({"NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"})
    if extra:
        env.update(extra)
    return env


def _run(
    cmd: list[str],
    *,
    cwd: Path,
    timeout: int = 600,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env or _env_with(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _ok(completed: subprocess.CompletedProcess[str], label: str) -> str:
    assert completed.returncode == 0, (
        f"{label} failed with exit code {completed.returncode}\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )
    return completed.stdout


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _terminate(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
            timeout=30,
        )
    else:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


@pytest.mark.integration
@pytest.mark.parametrize("style", [None, *SUPPORTED_DASHBOARD_THEMES])
def test_generated_project_install_tests_css_and_server(tmp_path: Path, style: str | None) -> None:
    if not INTEGRATION_ENABLED:
        pytest.skip("set LAZY_LANZY_INTEGRATION=1 to run the full generated-project test")
    uv = shutil.which("uv")
    npm = shutil.which("npm")
    assert uv is not None, "uv must be installed for the integration test"
    assert npm is not None, "npm must be installed for the integration test"

    result = generate_project(
        InitOptions(
            project=validate_project_name("integration-site"),
            output_dir=tmp_path,
            dashboard=bool(style),
            dashboard_theme=style or "minimalist",
        )
    )
    root = result.destination
    assert result.lock.status == "skipped"
    assert not (root / "uv.lock").exists()

    if style == "grove":
        from lazy_lanzy.theme_editor import plan_customizer

        plan_customizer(root, True).apply()

    initial = check_project(root, load_manifest(root), strict=True)
    assert initial.ok is True, [item.to_dict() for item in initial.errors + initial.warnings]

    if style:
        for name in ("products", "suppliers"):
            add_crud(root, name, None, False)
        from lazy_lanzy.schema import load_schema

        for name in ("tickets", "teams"):
            example = Path(__file__).parents[1] / "src" / "lazy_lanzy" / "examples" / f"{name}.json"
            add_crud(root, name, None, False, schema=load_schema(example, None))

        (root / "tests/test_metrics.py").write_bytes(
            Path(__file__).with_name("metric_workflow.py").read_bytes()
        )
        (root / "tests/test_schema_workflow.py").write_bytes(
            Path(__file__).with_name("schema_workflow.py").read_bytes()
        )

    # Real dependency resolution happens here, not during init without --lock.
    _ok(_run([uv, "sync"], cwd=root), "uv sync")
    assert (root / "uv.lock").is_file()
    assert (root / ".venv").is_dir()

    check_run = _ok(_run([uv, "run", "python", "manage.py", "check"], cwd=root), "manage.py check")
    assert "System check identified no issues" in check_run
    _ok(_run([uv, "run", "python", "manage.py", "migrate", "--noinput"], cwd=root), "migrate")
    _ok(
        _run(
            [uv, "run", "python", "manage.py", "makemigrations", "--check", "--dry-run"], cwd=root
        ),
        "migration consistency",
    )
    pytest_run = _ok(_run([uv, "run", "pytest", "-q"], cwd=root), "generated pytest")
    assert "passed" in pytest_run
    ruff_run = _ok(_run([uv, "run", "ruff", "check", "."], cwd=root), "generated ruff")
    assert "All checks passed" in ruff_run

    deploy_env = _env_with(
        {
            "DJANGO_SECRET_KEY": ("K7v!q2Wm9Zx4Lp8Rs3Tn6Yb1Hc5Jf0Dg7Ua2Ew9Qr4Xt8Mz3Vn6Bk1Cs5Pl0Fh"),
            "DJANGO_ALLOWED_HOSTS": "example.com",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://example.com",
            "DJANGO_SECURE_SSL_REDIRECT": "true",
        }
    )
    deploy_run = _ok(
        _run(
            [
                uv,
                "run",
                "python",
                "manage.py",
                "check",
                "--deploy",
                "--settings=config.settings.production",
            ],
            cwd=root,
            env=deploy_env,
        ),
        "production deploy check",
    )
    assert "System check identified no issues" in deploy_run

    production_probe = """
from django.conf import settings
from django.test import Client
from django.urls import resolve, Resolver404
try:
    resolve("/components/")
except Resolver404:
    pass
else:
    raise AssertionError("component showcase registered in production")
client = Client(HTTP_HOST="example.com")
response = client.get("/", secure=True)
if hasattr(settings, "PUBLIC_LANDING"):
    from django.contrib.auth import get_user_model
    assert response.status_code == 302 and response.url.startswith("/login/")
    client.force_login(get_user_model().objects.create_user(username="production-probe"))
    response = client.get("/", secure=True)
assert response.status_code == 200 and b"/components/" not in response.content
assert client.get("/components/", secure=True).status_code == 404
"""
    _ok(
        _run(
            [
                uv,
                "run",
                "python",
                "manage.py",
                "shell",
                "--settings=config.settings.production",
                "-c",
                production_probe,
            ],
            cwd=root,
            env=deploy_env,
        ),
        "production showcase isolation",
    )

    if style:
        public_probe = """
from django.test import Client
from django.urls import reverse
from django.contrib.auth import get_user_model
client = Client(HTTP_HOST="localhost")
assert reverse("core:home") == "/dashboard/"
assert reverse("core:analytics") == "/dashboard/analytics/"
assert reverse("core:settings") == "/dashboard/settings/"
assert reverse("core:users") == "/dashboard/users/"
assert reverse("tickets:list") == "/dashboard/tickets/"
assert reverse("products:list") == "/dashboard/products/"
assert reverse("suppliers:list") == "/dashboard/suppliers/"
assert client.get("/").status_code == 200
assert b"/admin/" not in client.get("/").content
assert client.get("/health/").status_code == 200
assert client.get("/analytics/?q=Retail").url == "/dashboard/analytics/?q=Retail"
assert client.get("/settings/").url == "/dashboard/settings/"
assert client.get("/dashboard/").url == "/login/?next=/dashboard/"
client.force_login(get_user_model().objects.get(username="production-probe"))
assert client.get("/dashboard/users/").status_code == 403
assert client.get("/dashboard/products/").status_code == 403
assert client.get("/dashboard/analytics/").status_code == 403
assert b"Open dashboard" in client.get("/").content
assert b"Workspace overview" in client.get("/dashboard/").content
"""
        _ok(
            _run(
                [uv, "run", "python", "manage.py", "shell", "-c", public_probe],
                cwd=root,
                env=_env_with({"DJANGO_PUBLIC_LANDING": "true"}),
            ),
            "optional landing page",
        )

    _ok(_run([npm, "install", "--no-audit", "--no-fund"], cwd=root), "npm install")
    build_run = _ok(_run([uv, "run", "labb", "build"], cwd=root), "labb build")
    assert "CSS built successfully" in build_run
    css = (root / "static/css/output.css").read_text(encoding="utf-8")
    assert css.startswith("/*! tailwindcss v4.3.5")
    assert len(css.encode("utf-8")) > 20_000
    assert not (root / ".labb/labb.css").read_text(encoding="utf-8").startswith("/* placeholder")

    # Rebuilding CSS may update its reported size in managed documentation.
    after_build = check_project(root, load_manifest(root), strict=True)
    if not after_build.ok:
        from lazy_lanzy.docs_generator import apply_docs_plan, plan_project_docs

        plan = plan_project_docs(root, load_manifest(root))
        assert plan.conflicts == []
        apply_docs_plan(plan)
    final_report = check_project(root, load_manifest(root), strict=True)
    assert final_report.ok is True, [
        item.to_dict() for item in final_report.errors + final_report.warnings
    ]
    assert final_report.warnings == []
    assert final_report.errors == []

    venv_python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    creationflags = (
        subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0  # type: ignore[attr-defined]
    )
    log = tmp_path / "server.log"
    with log.open("wb") as stream:
        process = subprocess.Popen(
            [str(venv_python), "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"],
            cwd=root,
            env=_env_with({"PYTHONUNBUFFERED": "1", "DJANGO_PUBLIC_SIGNUP": "1"}),
            stdout=stream,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
    try:
        deadline = time.time() + 40
        while True:
            if process.poll() is not None:
                output = log.read_text(encoding="utf8", errors="replace")
                pytest.fail(f"development server exited early:\n{output}")
            try:
                with urllib.request.urlopen(f"{base_url}/health/", timeout=2) as response:
                    assert response.status == 200
                    payload = json.loads(response.read().decode("utf-8"))
                    assert payload == {"status": "ok", "service": "integration-site"}
                    break
            except OSError:
                if time.time() > deadline:
                    pytest.fail("development server did not become ready in time")
                time.sleep(0.4)

        with urllib.request.urlopen(f"{base_url}/", timeout=5) as response:
            assert response.status == 200
            html = response.read().decode("utf-8")
            for expected in (
                "Integration Site",
                "Sign in" if style else "Django starter ready",
                "output.css",
            ):
                assert expected in html
            assert "{{" not in html and "{%" not in html

        if style and os.environ.get("LAZY_LANZY_BROWSER") == "1":
            script = Path(__file__).with_name("browser_dashboard.py")
            browser_env = _env_with({"DJANGO_SUPERUSER_PASSWORD": secrets.token_urlsafe(32)})
            _ok(
                _run(
                    [
                        uv,
                        "run",
                        "python",
                        "manage.py",
                        "createsuperuser",
                        "--noinput",
                        "--username",
                        "test-owner",
                        "--email",
                        "owner@example.com",
                    ],
                    cwd=root,
                    env=browser_env,
                ),
                "browser test owner",
            )
            _ok(
                _run(
                    [uv, "run", "--with", "playwright", "python", str(script), base_url, style],
                    cwd=script.parent.parent,
                    env=browser_env,
                ),
                "dashboard browser checks",
            )

        with urllib.request.urlopen(f"{base_url}/static/css/output.css", timeout=5) as response:
            assert response.status == 200
            css_bytes = response.read()
            assert len(css_bytes) > 20_000
            assert css_bytes.startswith(b"/*! tailwindcss v4.3.5")
    finally:
        _terminate(process)
        if process.stdout is not None:
            process.stdout.close()


@pytest.fixture(scope="module")
def distributions(tmp_path_factory):
    if not INTEGRATION_ENABLED:
        pytest.skip("set LAZY_LANZY_INTEGRATION=1")
    root = tmp_path_factory.mktemp("packages")
    _ok(_run(["uv", "build", "--out-dir", str(root)], cwd=Path(__file__).parents[1]), "build")
    return root


@pytest.mark.integration
@pytest.mark.parametrize(
    "kind", ["clean", "signin", "standard", "blank", "django-portfolio", "django-rest-api"]
)
def test_installed_starters(tmp_path, kind, distributions):
    suffix = "*.tar.gz" if kind in ("clean", "blank", "django-portfolio") else "*.whl"
    package = next(distributions.glob(suffix))
    tools = tmp_path / "tools"
    _ok(_run(["uv", "venv", str(tools)], cwd=tmp_path), "venv")
    bin_dir = tools / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    _ok(
        _run(["uv", "pip", "install", "--python", str(python), str(package)], cwd=tmp_path),
        "install",
    )
    cli = str(bin_dir / ("lazy-lanzy.exe" if os.name == "nt" else "lazy-lanzy"))
    args = [] if kind == "clean" else ["--template", kind]
    if kind == "signin":
        args = ["--component", "authentication", "--no-dashboard"]
    if kind in ("standard", "blank"):
        args = [
            "--component",
            "public-landing,role-defaults" if kind == "standard" else "dashboard,personal-layouts",
            "--preset",
            kind,
        ]
    _ok(_run([cli, "init", "studio", "--yes", *args], cwd=tmp_path), kind)
    root = tmp_path / "studio"

    def run(*cmd):
        _ok(_run(list(cmd), cwd=root), " ".join(cmd))

    if kind in ("standard", "blank"):
        run(cli, "add", "crud", "projects")
        example = _ok(
            _run(
                [
                    str(python),
                    "-c",
                    "import lazy_lanzy, pathlib; print(pathlib.Path(lazy_lanzy.__file__).parent / 'examples/tickets.json')",
                ],
                cwd=root,
            ),
            "installed schema",
        ).strip()
        run(cli, "add", "crud", "tickets", "--schema", example)
    run(cli, "docs")
    run(cli, "check", "--strict")
    run(cli, "inspect", "--json")
    run(cli, "features", "--json")
    run(cli, "ai", "context", "--json")
    run(cli, "ai", "validate", "--json")
    run(cli, "docs", "--dry-run")
    run("uv", "sync")
    manage = ["uv", "run", "python", "manage.py"]
    run(*manage, "check")
    run(*manage, "makemigrations", "--check", "--dry-run")
    run(*manage, "migrate", "--noinput")
    if kind == "django-portfolio":
        for _ in range(2):
            run(*manage, "seed_portfolio")
    run("uv", "run", "ruff", "check", ".")
    run("uv", "run", "pytest", "-q")
