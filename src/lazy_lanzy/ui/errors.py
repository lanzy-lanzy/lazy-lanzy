"""Structured, actionable CLI error rendering."""

from __future__ import annotations

import re
import traceback
from typing import NoReturn

import typer
from rich.markup import escape

from lazy_lanzy.errors import LazyLanzyError
from lazy_lanzy.ui.console import UIContext

_SECRET_RE = re.compile(
    r"(?i)\b(secret|password|passwd|token|api[_-]?key|auth|credential)\s*([=:])\s*\S+"
)


def redact_secrets(text: str) -> str:
    """Redact potential secret values from diagnostic output."""
    return _SECRET_RE.sub(r"\1\2[REDACTED]", text)


def print_error(
    ui: UIContext,
    exc: LazyLanzyError | BaseException,
    *,
    command_hint: str | None = None,
) -> None:
    """Render an error concisely to stderr, with optional debug traceback."""
    g = ui.glyphs
    if isinstance(exc, LazyLanzyError):
        message = redact_secrets(exc.message)
        hint = redact_secrets(exc.hint) if exc.hint else None
    else:
        message = redact_secrets(str(exc) or exc.__class__.__name__)
        hint = None

    ui.stderr.print()
    if ui.plain:
        ui.stderr.print(f"{g.err} Error: {message}")
        if hint:
            ui.stderr.print(f"  Hint: {hint}")
        if command_hint:
            ui.stderr.print(f"  {command_hint}")
    else:
        ui.stderr.print(
            f"  [error.bold]{g.err}[/error.bold]  [error.bold]Error:[/error.bold] {escape(message)}"
        )
        if hint:
            ui.stderr.print(f"     [muted]Hint: {escape(hint)}[/muted]")
        if command_hint:
            ui.stderr.print(f"     [command]{escape(command_hint)}[/command]")

    if ui.debug:
        tb = redact_secrets("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        ui.stderr.print()
        if ui.plain:
            ui.stderr.print("Debug traceback:")
            ui.stderr.print(tb.rstrip())
        else:
            ui.stderr.print("  [muted]Debug traceback:[/muted]")
            ui.stderr.print(f"[muted]{escape(tb.rstrip())}[/muted]")


def print_abort(
    ui: UIContext, message: str = "Aborted. No incomplete project was committed."
) -> NoReturn:
    """Render a graceful Ctrl+C / abort notice and exit with code 130."""
    g = ui.glyphs
    ui.stderr.print()
    if ui.plain:
        ui.stderr.print(f"{g.warn} {message}")
    else:
        ui.stderr.print(f"  [warning]{g.warn}[/warning]  [warning]{escape(message)}[/warning]")
    raise typer.Exit(code=130)
