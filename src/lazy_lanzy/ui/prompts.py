"""Interactive prompts with arrow-key navigation and safe text fallbacks."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

import typer
from rich.markup import escape

from lazy_lanzy.errors import LazyLanzyError
from lazy_lanzy.ui.console import UIContext

T = TypeVar("T")


class _GoBackType:
    """Sentinel returned when a user chooses to go back to the previous step."""


GO_BACK = _GoBackType()


@dataclass(frozen=True)
class SelectChoice:
    """One selectable option in an interactive prompt."""

    value: str
    label: str
    description: str = ""
    badge: str = ""


def _can_read_raw_key(ui: UIContext) -> bool:
    """Return True only when stdin/stdout are real interactive terminals."""
    if ui.plain or not ui.interactive_stdout:
        return False
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty() and sys.stdin.fileno() >= 0)
    except (AttributeError, OSError, ValueError):
        return False


def _read_key() -> str:
    """Read a single logical keystroke: 'up', 'down', 'left', 'enter', 'esc', 'ctrl_c', or char."""
    if os.name == "nt":
        import msvcrt

        ch = msvcrt.getwch()
        if ch == "\x03":
            return "ctrl_c"
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x1b":
            return "esc"
        if ch in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            if code == "H":
                return "up"
            if code == "P":
                return "down"
            if code == "K":
                return "left"
            return ""
        return ch.lower()

    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x03":
            return "ctrl_c"
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x1b":
            # Peek for arrow key escape sequence
            import select

            ready, _, _ = select.select([sys.stdin], [], [], 0.05)
            if ready:
                seq = sys.stdin.read(2)
                if seq == "[A":
                    return "up"
                if seq == "[B":
                    return "down"
                if seq == "[D":
                    return "left"
            return "esc"
        return ch.lower()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def print_step_answer(ui: UIContext, label: str, value: str) -> None:
    """Display a completed setup step in the sequential init flow."""
    if ui.quiet:
        return
    g = ui.glyphs
    if ui.plain:
        ui.stdout.print(f"{g.ok} {label}: {value}")
        return
    if ui.is_narrow:
        ui.stdout.print(f"  [success]{g.ok}[/success]  [heading]{escape(label)}[/heading]")
        ui.stdout.print(f"     {escape(value)}")
    else:
        pad = " " * max(2, 20 - len(label))
        ui.stdout.print(
            f"  [success]{g.ok}[/success]  [muted]{escape(label)}[/muted]{pad}{escape(value)}"
        )


def prompt_text(
    ui: UIContext,
    label: str,
    *,
    default: str | None = None,
    validator: Callable[[str], T] | None = None,
    help_text: str | None = None,
) -> T | str:
    """Prompt for a text value with inline validation and recovery."""
    if help_text and not ui.quiet:
        if ui.plain:
            ui.stdout.print(f"  {help_text}")
        else:
            ui.stdout.print(f"     [muted]{escape(help_text)}[/muted]")

    while True:
        raw = (
            str(typer.prompt(label, default=default))
            if default is not None
            else str(typer.prompt(label))
        )
        if validator is None:
            stripped = raw.strip()
            return stripped or (default if default is not None else "")
        try:
            return validator(raw)
        except LazyLanzyError as exc:
            g = ui.glyphs
            if ui.plain:
                ui.stderr.print(f"{g.err} Invalid value: {exc.message}")
                if exc.hint:
                    ui.stderr.print(f"  {exc.hint}")
            else:
                ui.stderr.print(
                    f"  [error]{g.err}[/error]  [error.bold]Invalid value:[/error.bold] "
                    f"{escape(exc.message)}"
                )
                if exc.hint:
                    ui.stderr.print(f"     [muted]{escape(exc.hint)}[/muted]")


def _render_select_block(
    ui: UIContext,
    choices: Sequence[SelectChoice],
    selected: int,
    *,
    default_index: int,
    allow_back: bool,
    show_descriptions: bool,
) -> int:
    """Render selectable choices and return the number of lines printed."""
    g = ui.glyphs
    lines = 0
    for idx, choice in enumerate(choices):
        is_sel = idx == selected
        marker = f"[accent.bold]{g.sel}[/accent.bold]" if is_sel else " "
        badge = f" [muted]({escape(choice.badge)})[/muted]" if choice.badge else ""
        default_tag = (
            " [muted](default)[/muted]" if idx == default_index and not choice.badge else ""
        )
        if is_sel:
            ui.stdout.print(
                f"     {marker} [accent.bold]{escape(choice.label)}[/accent.bold]{badge}{default_tag}"
            )
        else:
            ui.stdout.print(f"     {marker} {escape(choice.label)}{badge}{default_tag}")
        lines += 1
        if show_descriptions and choice.description:
            ui.stdout.print(f"       [muted]{escape(choice.description)}[/muted]")
            lines += 1
            if idx < len(choices) - 1:
                ui.stdout.print()
                lines += 1
    ui.stdout.print()
    lines += 1
    hint = "↑ ↓ Navigate    Enter Select    Ctrl+C Cancel"
    if allow_back:
        hint = "↑ ↓ Navigate    Enter Select    Esc Back    Ctrl+C Cancel"
    if not ui.unicode:
        hint = hint.replace("↑ ↓", "Up/Down")
    ui.stdout.print(f"  [muted]{hint}[/muted]")
    lines += 1
    return lines


def _erase_lines(count: int) -> None:
    if count <= 0:
        return
    sys.stdout.write(f"\x1b[{count}A\x1b[J")
    sys.stdout.flush()


def select_option(
    ui: UIContext,
    question: str,
    choices: Sequence[SelectChoice],
    *,
    default: str | None = None,
    help_text: str | None = None,
    allow_back: bool = False,
    key_reader: Callable[[], str] | None = None,
    fallback_validator: Callable[[str], T] | None = None,
) -> str | T | _GoBackType:
    """Present an interactive arrow-key selector, falling back to text prompt when non-raw."""
    if not choices:
        raise ValueError("select_option requires at least one choice")

    default_index = 0
    if default is not None:
        for idx, item in enumerate(choices):
            if item.value == default:
                default_index = idx
                break

    use_raw = key_reader is not None or _can_read_raw_key(ui)
    if not use_raw:
        # Clean text fallback for piped stdin, CliRunner, or plain mode.
        default_val = choices[default_index].value
        if fallback_validator is not None:
            return prompt_text(
                ui,
                question,
                default=default_val,
                validator=fallback_validator,
                help_text=help_text,
            )
        valid_map = {item.value.lower(): item.value for item in choices}

        def _validate_choice(raw: str) -> str:
            key = raw.strip().lower()
            if key in valid_map:
                return valid_map[key]
            # Also accept 1-based index
            if key.isdigit() and 1 <= int(key) <= len(choices):
                return choices[int(key) - 1].value
            allowed = ", ".join(item.value for item in choices)
            from lazy_lanzy.errors import UsageError

            raise UsageError(
                f"Unsupported choice: {raw!r}.",
                hint=f"Choose one of: {allowed}.",
            )

        return prompt_text(
            ui,
            question,
            default=default_val,
            validator=_validate_choice,
            help_text=help_text,
        )

    g = ui.glyphs
    ui.stdout.print()
    ui.stdout.print(f"  [brand]{g.brand}[/brand]  [heading]{escape(question)}[/heading]")
    if help_text:
        ui.stdout.print(f"     [muted]{escape(help_text)}[/muted]")
    ui.stdout.print()

    selected = default_index
    show_descriptions = any(item.description for item in choices)
    read_fn = key_reader if key_reader is not None else _read_key
    rendered = _render_select_block(
        ui,
        choices,
        selected,
        default_index=default_index,
        allow_back=allow_back,
        show_descriptions=show_descriptions,
    )

    while True:
        key = read_fn()
        if key == "ctrl_c":
            raise KeyboardInterrupt
        if key == "enter":
            if key_reader is None:
                _erase_lines(rendered)
            return choices[selected].value
        if allow_back and key in ("esc", "left"):
            if key_reader is None:
                _erase_lines(rendered)
            return GO_BACK
        if key in ("up", "k"):
            selected = (selected - 1) % len(choices)
        elif key in ("down", "j"):
            selected = (selected + 1) % len(choices)
        else:
            continue
        if key_reader is None:
            _erase_lines(rendered)
        rendered = _render_select_block(
            ui,
            choices,
            selected,
            default_index=default_index,
            allow_back=allow_back,
            show_descriptions=show_descriptions,
        )


def confirm_action(
    ui: UIContext,
    question: str,
    *,
    default: bool = False,
    help_text: str | None = None,
    allow_back: bool = False,
    key_reader: Callable[[], str] | None = None,
) -> bool | _GoBackType:
    """Ask a Yes/No question using arrow-key selector on TTYs or typer.confirm otherwise."""
    use_raw = key_reader is not None or _can_read_raw_key(ui)
    if not use_raw:
        if help_text and not ui.quiet:
            if ui.plain:
                ui.stdout.print(f"  {help_text}")
            else:
                ui.stdout.print(f"     [muted]{escape(help_text)}[/muted]")
        return bool(typer.confirm(question, default=default))

    choices = [
        SelectChoice("yes", "Yes"),
        SelectChoice("no", "No"),
    ]
    result = select_option(
        ui,
        question,
        choices,
        default="yes" if default else "no",
        help_text=help_text,
        allow_back=allow_back,
        key_reader=key_reader,
    )
    if isinstance(result, _GoBackType):
        return result
    return result == "yes"
