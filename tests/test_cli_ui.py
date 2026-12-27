"""Comprehensive tests for the v0.6.3 CLI presentation layer and compatibility."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lazy_lanzy import __version__, cli
from lazy_lanzy.errors import UsageError
from lazy_lanzy.ui import (
    GO_BACK,
    SelectChoice,
    TaskTracker,
    confirm_action,
    make_ui,
    print_configuration,
    print_error,
    print_welcome,
    redact_secrets,
    select_option,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _runner(extra_env: dict[str, str] | None = None) -> CliRunner:
    env = {"NO_COLOR": "1", "TERM": "dumb"}
    if extra_env:
        env.update(extra_env)
    return CliRunner(env=env)


def test_welcome_screen_and_plain_mode() -> None:
    runner = _runner()
    res = runner.invoke(cli.app, [])
    assert res.exit_code == 0, res.output
    assert f"v{__version__}" in res.output
    assert "Build Django applications faster." in res.output
    for cmd in (
        "lazy-lanzy init my-app",
        "lazy-lanzy templates",
        "lazy-lanzy add crud",
        "lazy-lanzy check",
        "lazy-lanzy docs",
        "lazy-lanzy upgrade",
    ):
        assert cmd in res.output

    plain = runner.invoke(cli.app, ["--plain"])
    assert plain.exit_code == 0, plain.output
    assert "◆" not in plain.output
    assert "Lazy-Lanzy" in plain.output
    assert "lazy-lanzy init my-app" in plain.output


@pytest.mark.parametrize("width", [40, 60, 80, 100, 120, 160])
def test_responsive_widths_welcome_and_configuration(width: int) -> None:
    buf = io.StringIO()
    err = io.StringIO()
    ui = make_ui(no_color=True, width=width, stdout_file=buf, stderr_file=err, force_unicode=True)
    print_welcome(ui)
    print_configuration(
        ui,
        "Project configuration",
        [
            ("Project", "my-application"),
            ("Template", "django-labb"),
            ("Dashboard", "Minimalist"),
        ],
        location="/workspace/projects/my-application",
    )
    out = buf.getvalue()
    assert "Lazy-Lanzy" in out
    assert "Project configuration" in out
    assert "my-application" in out
    assert _ANSI_RE.search(out) is None


def test_unicode_and_ascii_fallback() -> None:
    uni_buf = io.StringIO()
    uni_ui = make_ui(no_color=True, stdout_file=uni_buf, force_unicode=True)
    assert uni_ui.glyphs.brand == "◆"
    assert uni_ui.glyphs.ok == "✓"
    assert uni_ui.glyphs.err == "✗"

    asc_buf = io.StringIO()
    asc_ui = make_ui(no_color=True, stdout_file=asc_buf, force_unicode=False)
    assert asc_ui.glyphs.brand == "*"
    assert asc_ui.glyphs.ok == "[OK]"
    assert asc_ui.glyphs.err == "[ERROR]"
    assert asc_ui.glyphs.warn == "[WARN]"
    assert asc_ui.glyphs.sel == ">"


def test_global_output_flags_and_incompatibility(tmp_path: Path) -> None:
    runner = _runner()
    conflict = runner.invoke(cli.app, ["--quiet", "--verbose", "templates"])
    assert conflict.exit_code == 2
    assert "Cannot combine --quiet and --verbose" in conflict.output

    created = runner.invoke(
        cli.app, ["init", "quiet-app", "--yes", "--quiet", "--output-dir", str(tmp_path)]
    )
    assert created.exit_code == 0, created.output
    assert "Success: generated Quiet App" in created.output
    # Quiet mode suppresses verbose configuration dump
    assert "Project configuration" not in created.output

    root = tmp_path / "quiet-app"
    verbose_check = runner.invoke(cli.app, ["check", "--verbose", "--path", str(root)])
    assert verbose_check.exit_code == 0, verbose_check.output
    assert "Project health" in verbose_check.output
    assert "Project configuration" in verbose_check.output
    assert "PASS" in verbose_check.output

    plain_check = runner.invoke(cli.app, ["check", "--plain", "--path", str(root)])
    assert plain_check.exit_code == 0, plain_check.output
    assert "✓" not in plain_check.output
    assert "[OK]" in plain_check.output

    json_check = runner.invoke(cli.app, ["--verbose", "check", "--json", "--path", str(root)])
    assert json_check.exit_code == 0, json_check.output
    # JSON output must remain valid JSON even if global flags are passed
    payload = json.loads(json_check.output)
    assert payload["passed"] is True


def test_debug_mode_and_secret_redaction() -> None:
    assert redact_secrets("password=supersecret123") == "password=[REDACTED]"
    assert redact_secrets("API_KEY: tok_live_abc") == "API_KEY:[REDACTED]"

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    ui = make_ui(debug=True, no_color=True, stdout_file=out_buf, stderr_file=err_buf)
    try:
        raise UsageError(
            "Connection failed with token=abc123secret",
            hint="Check password=mysecretpass in .env",
        )
    except UsageError as exc:
        print_error(ui, exc)

    rendered = err_buf.getvalue()
    assert out_buf.getvalue() == ""
    assert "abc123secret" not in rendered
    assert "mysecretpass" not in rendered
    assert "[REDACTED]" in rendered
    assert "Debug traceback:" in rendered


def test_arrow_key_select_confirm_and_go_back() -> None:
    buf = io.StringIO()
    ui = make_ui(no_color=True, stdout_file=buf, force_unicode=True)
    choices = [
        SelectChoice("minimalist", "Minimalist", "Clean surfaces."),
        SelectChoice("glass", "Glass", "Translucent panels."),
        SelectChoice("neumorphic", "Neumorphic", "Soft raised surfaces.", badge="experimental"),
    ]
    keys = iter(["down", "down", "up", "enter"])
    selected = select_option(
        ui,
        "Choose a dashboard style",
        choices,
        default="minimalist",
        key_reader=lambda: next(keys),
    )
    assert selected == "glass"

    back_keys = iter(["esc"])
    back = select_option(
        ui,
        "Choose a dashboard style",
        choices,
        default="minimalist",
        allow_back=True,
        key_reader=lambda: next(back_keys),
    )
    assert back is GO_BACK

    abort_keys = iter(["ctrl_c"])
    with pytest.raises(KeyboardInterrupt):
        select_option(ui, "Choose a dashboard style", choices, key_reader=lambda: next(abort_keys))

    confirm_keys = iter(["down", "enter"])
    assert (
        confirm_action(ui, "Continue?", default=True, key_reader=lambda: next(confirm_keys))
        is False
    )


def test_task_tracker_real_timing_and_failure() -> None:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    ui = make_ui(no_color=True, stdout_file=out_buf, stderr_file=err_buf, force_unicode=True)
    tracker = TaskTracker(ui, "Creating demo")
    tracker.start()
    with tracker.step("Validating configuration"):
        pass
    elapsed = tracker.done()
    assert elapsed >= 0.0
    assert "✓  Validating configuration" in out_buf.getvalue()
    assert "Completed in " in out_buf.getvalue()

    with pytest.raises(RuntimeError, match="boom"):
        with tracker.step("Writing files"):
            raise RuntimeError("boom")
    assert "✗  Writing files" in err_buf.getvalue()


def test_crud_output_shows_actual_permissions(tmp_path: Path) -> None:
    runner = _runner()
    init_res = runner.invoke(
        cli.app, ["init", "shop", "--dashboard", "--yes", "--output-dir", str(tmp_path)]
    )
    assert init_res.exit_code == 0, init_res.output
    root = tmp_path / "shop"

    crud_res = runner.invoke(cli.app, ["add", "crud", "products", "--path", str(root)])
    assert crud_res.exit_code == 0, crud_res.output
    for perm in (
        "products.view_product",
        "products.add_product",
        "products.change_product",
        "products.delete_product",
        "products.export_product",
    ):
        assert perm in crud_res.output
    assert "/products/" in crud_res.output


def test_v061_project_remains_valid_without_forced_upgrade(tmp_path: Path) -> None:
    """CLI-only v0.6.3 release must not invalidate v0.6.1 projects or block add crud."""
    from test_upgrade import legacy

    root = legacy(tmp_path, docs=True, version="0.6.1")
    runner = _runner()

    check_res = runner.invoke(cli.app, ["check", "--path", str(root)])
    assert check_res.exit_code == 0, check_res.output
    assert "Template version" not in check_res.output
    assert "Generator version" not in check_res.output

    # Adding a new CRUD module on a v0.6.1 project continues working without forcing upgrade
    crud_res = runner.invoke(cli.app, ["add", "crud", "events", "--path", str(root)])
    assert crud_res.exit_code == 0, crud_res.output
    assert "events.view_event" in crud_res.output

    # Docs refresh works cleanly and preserves user notes
    docs_res = runner.invoke(cli.app, ["docs", "--path", str(root)])
    assert docs_res.exit_code == 0, docs_res.output
    strict_res = runner.invoke(cli.app, ["check", "--strict", "--path", str(root)])
    assert strict_res.exit_code == 0, strict_res.output
