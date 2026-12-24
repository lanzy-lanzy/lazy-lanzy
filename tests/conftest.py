"""Shared fixtures for the Lazy-Lanzy test suite."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from lazy_lanzy.config import InitOptions, validate_project_name
from lazy_lanzy.generator import GenerationResult, generate_project


@pytest.fixture
def make_options(tmp_path: Path) -> Callable[..., InitOptions]:
    """Return a factory building InitOptions rooted at pytest's tmp_path."""

    def _make(
        name: str = "demo-site",
        *,
        ai_docs: bool = True,
        tests_enabled: bool = True,
        python_version: str = "3.12",
        database: str = "sqlite",
        output_dir: Path | None = None,
        force: bool = False,
        lock: bool = False,
        template_id: str = "django-labb",
    ) -> InitOptions:
        return InitOptions(
            project=validate_project_name(name),
            template_id=template_id,
            python_version=python_version,
            database=database,
            ai_docs=ai_docs,
            tests_enabled=tests_enabled,
            output_dir=Path(output_dir) if output_dir is not None else tmp_path,
            force=force,
            lock=lock,
        )

    return _make


@pytest.fixture
def generated(tmp_path: Path, make_options: Callable[..., InitOptions]) -> GenerationResult:
    """Generate the default full django-labb project into tmp_path."""
    return generate_project(make_options(output_dir=tmp_path))


@pytest.fixture
def generated_project(generated: GenerationResult) -> Path:
    """Return the project directory produced by the ``generated`` fixture."""
    return generated.destination


@pytest.fixture
def project_copy(tmp_path: Path, generated_project: Path) -> Path:
    """Return an independent mutable copy of a generated project."""
    dest = tmp_path / "copy"
    shutil.copytree(generated_project, dest)
    return dest
