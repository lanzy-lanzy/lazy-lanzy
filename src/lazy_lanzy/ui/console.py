"""Isolated, terminal-aware console and UI context for Lazy-Lanzy."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import TextIO

from rich.console import Console

from lazy_lanzy.errors import UsageError
from lazy_lanzy.ui.theme import ASCII_GLYPHS, UNICODE_GLYPHS, Glyphs, build_theme


def _is_ci() -> bool:
    return any(
        os.environ.get(var, "").strip().lower() not in {"", "0", "false"}
        for var in ("CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "JENKINS_URL")
    )


def _no_color_env() -> bool:
    if "NO_COLOR" in os.environ and os.environ["NO_COLOR"] != "":
        return True
    term = os.environ.get("TERM", "").strip().lower()
    return term == "dumb"


def _stream_is_tty(stream: TextIO | None) -> bool:
    try:
        return bool(stream is not None and stream.isatty())
    except (AttributeError, ValueError):
        return False


def _supports_unicode(stream: TextIO | None) -> bool:
    encoding = getattr(stream, "encoding", None) or sys.getdefaultencoding() or "ascii"
    try:
        "◆✓✗›→•…─".encode(encoding)
    except (LookupError, UnicodeEncodeError):
        return False
    return True


@dataclass(frozen=True)
class UIContext:
    """Immutable per-command UI configuration and Rich consoles."""

    stdout: Console
    stderr: Console
    quiet: bool = False
    verbose: bool = False
    debug: bool = False
    no_color: bool = False
    plain: bool = False
    interactive_stdout: bool = False
    unicode: bool = True

    @property
    def glyphs(self) -> Glyphs:
        if self.plain or not self.unicode:
            return ASCII_GLYPHS
        return UNICODE_GLYPHS

    @property
    def live(self) -> bool:
        """True when live spinner updates are safe and desirable."""
        return self.interactive_stdout and not self.plain and not self.quiet and not _is_ci()

    @property
    def width(self) -> int:
        return max(20, self.stdout.width)

    @property
    def is_narrow(self) -> bool:
        return self.width < 68

    @property
    def is_compact(self) -> bool:
        return self.width < 52

    @property
    def show_branding(self) -> bool:
        return not self.plain and not self.quiet

    def with_overrides(
        self,
        *,
        quiet: bool = False,
        verbose: bool = False,
        debug: bool = False,
        no_color: bool = False,
        plain: bool = False,
    ) -> UIContext:
        """Return a new UIContext merging subcommand flags with root flags."""
        if not any((quiet, verbose, debug, no_color, plain)):
            return self
        return make_ui(
            quiet=self.quiet or quiet,
            verbose=self.verbose or verbose,
            debug=self.debug or debug,
            no_color=self.no_color or no_color,
            plain=self.plain or plain,
            width=self.stdout.width if self.stdout._width is not None else None,
        )


def make_ui(
    *,
    quiet: bool = False,
    verbose: bool = False,
    debug: bool = False,
    no_color: bool = False,
    plain: bool = False,
    width: int | None = None,
    stdout_file: TextIO | None = None,
    stderr_file: TextIO | None = None,
    force_unicode: bool | None = None,
) -> UIContext:
    """Build a fresh, isolated UIContext with no global mutable state."""
    if quiet and verbose:
        raise UsageError(
            "Cannot combine --quiet and --verbose.",
            hint="Use either --quiet for minimal output or --verbose for detailed diagnostics.",
        )

    out_stream = stdout_file if stdout_file is not None else sys.stdout
    err_stream = stderr_file if stderr_file is not None else sys.stderr
    disable_color = no_color or plain or _no_color_env()
    interactive_out = _stream_is_tty(out_stream) and not _is_ci()
    unicode_ok = (
        force_unicode
        if force_unicode is not None
        else (not plain and _supports_unicode(out_stream))
    )

    theme = build_theme()
    stdout = Console(
        file=out_stream,
        theme=theme,
        no_color=disable_color,
        highlight=False,
        soft_wrap=True,
        width=width,
        legacy_windows=False if disable_color else None,
    )
    stderr = Console(
        file=err_stream,
        stderr=stderr_file is None,
        theme=theme,
        no_color=disable_color,
        highlight=False,
        soft_wrap=True,
        width=width,
        legacy_windows=False if disable_color else None,
    )
    return UIContext(
        stdout=stdout,
        stderr=stderr,
        quiet=quiet,
        verbose=verbose,
        debug=debug,
        no_color=disable_color,
        plain=plain,
        interactive_stdout=interactive_out,
        unicode=unicode_ok,
    )
