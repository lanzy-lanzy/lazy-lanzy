"""Task-based progress display with optional live spinner and real timings."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager

from rich.markup import escape

from lazy_lanzy.ui.console import UIContext


class TaskTracker:
    """Track real sequential tasks with honest completion states and timing.

    - Uses a subtle spinner only when `ui.live` is True (interactive TTY,
      not plain, not quiet, not CI).
    - Prints each completed task once (`✓  <label>`).
    - Prints `✗  <label>` if an exception is raised inside a task step.
    - Never adds artificial delays or fake progress percentages.
    """

    def __init__(self, ui: UIContext, title: str | None = None) -> None:
        self.ui = ui
        self.title = title
        self._start = time.perf_counter()

    def start(self) -> None:
        if self.title and not self.ui.quiet:
            g = self.ui.glyphs
            self.ui.stdout.print()
            if self.ui.plain:
                self.ui.stdout.print(f"{g.brand} {self.title}")
            else:
                self.ui.stdout.print(
                    f"  [brand]{g.brand}[/brand]  [heading]{escape(self.title)}[/heading]"
                )
            self.ui.stdout.print()

    @contextmanager
    def step(self, label: str, *, detail: str | None = None) -> Iterator[None]:
        g = self.ui.glyphs
        if self.ui.live:
            spinner = "dots" if self.ui.unicode else "line"
            with self.ui.stdout.status(f"  {escape(label)}", spinner=spinner):
                try:
                    yield
                except BaseException:
                    self._print_failed(label)
                    raise
        else:
            try:
                yield
            except BaseException:
                self._print_failed(label)
                raise

        if not self.ui.quiet:
            suffix = f" [muted]({escape(detail)})[/muted]" if detail else ""
            if self.ui.plain:
                plain_suffix = f" ({detail})" if detail else ""
                self.ui.stdout.print(f"{g.ok} {label}{plain_suffix}")
            else:
                self.ui.stdout.print(f"  [success]{g.ok}[/success]  {escape(label)}{suffix}")

    def _print_failed(self, label: str) -> None:
        g = self.ui.glyphs
        if self.ui.plain:
            self.ui.stderr.print(f"{g.err} {label}")
        else:
            self.ui.stderr.print(f"  [error]{g.err}[/error]  {escape(label)}")

    def done(self, *, show_elapsed: bool = True) -> float:
        elapsed = time.perf_counter() - self._start
        if show_elapsed and not self.ui.quiet:
            self.ui.stdout.print()
            if self.ui.plain:
                self.ui.stdout.print(f"Completed in {elapsed:.2f}s")
            else:
                self.ui.stdout.print(f"     [muted]Completed in {elapsed:.2f}s[/muted]")
        return elapsed
