"""Optional end-to-end test: install, check, test, build CSS, and serve a project.

Requires Node/npm and network access for the generated project's dependencies,
so it only runs when ``LAZY_LANZY_INTEGRATION=1``.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest

from lazy_lanzy.config import InitOptions, validate_project_name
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
def test_generated_project_install_tests_css_and_server(tmp_path: Path) -> None:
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
        )
    )
    root = result.destination
    assert result.lock.status == "skipped"
    assert not (root / "uv.lock").exists()

    initial = check_project(root, load_manifest(root), strict=True)
    assert initial.ok is True, [item.to_dict() for item in initial.errors + initial.warnings]

    # Real dependency resolution happens here, not during init without --lock.
    _ok(_run([uv, "sync"], cwd=root), "uv sync")
    assert (root / "uv.lock").is_file()
    assert (root / ".venv").is_dir()

    check_run = _ok(_run([uv, "run", "python", "manage.py", "check"], cwd=root), "manage.py check")
    assert "System check identified no issues" in check_run
    _ok(_run([uv, "run", "python", "manage.py", "migrate", "--noinput"], cwd=root), "migrate")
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
    process = subprocess.Popen(
        [str(venv_python), "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"],
        cwd=root,
        env=_env_with({"PYTHONUNBUFFERED": "1"}),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=creationflags,
    )
    try:
        deadline = time.time() + 40
        while True:
            if process.poll() is not None:
                output = (
                    process.stdout.read().decode("utf-8", errors="replace")
                    if process.stdout
                    else ""
                )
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
            for expected in ("Integration Site", "Django starter ready", "output.css"):
                assert expected in html
            assert "{{" not in html and "{%" not in html

        with urllib.request.urlopen(f"{base_url}/static/css/output.css", timeout=5) as response:
            assert response.status == 200
            css_bytes = response.read()
            assert len(css_bytes) > 20_000
            assert css_bytes.startswith(b"/*! tailwindcss v4.3.5")
    finally:
        _terminate(process)
        if process.stdout is not None:
            process.stdout.close()
