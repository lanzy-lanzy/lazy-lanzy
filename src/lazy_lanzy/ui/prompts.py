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
    if ui.plain or not ui.interactive_stdout or os.environ.get("TERM") == "dumb":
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
        ch = os.read(fd, 1).decode("ascii", errors="ignore")
        if not ch:
            return ""
        if ch == "\x03":
            return "ctrl_c"
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x1b":
            # Peek for arrow key escape sequence
            import select

            ready, _, _ = select.select([sys.stdin], [], [], 0.05)
            if ready:
                seq = os.read(fd, 2).decode("ascii", errors="ignore")
                if seq == "[" and select.select([fd], [], [], 0.05)[0]:
                    seq += os.read(fd, 1).decode("ascii", errors="ignore")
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


def _show_choices(ui, choices, default_index):
    """Print the list once. Navigation updates only the single answer line."""
    from rich.text import Text

    for index, choice in enumerate(choices):
        line = Text(f"  {index + 1}. ", style="accent.bold")
        line.append(choice.label, style="heading")
        if choice.badge:
            line.append(f" ({choice.badge})", style="muted")
        if index == default_index:
            line.append(" (default)", style="muted")
        if choice.description:
            line.append("  " + choice.description, style="muted")
        ui.stdout.print(line, soft_wrap=False)


def _choose_with_keys(ui, choices, selected, read_key, allow_back):
    from rich.text import Text

    # A carriage return works on legacy Windows consoles too. Keep the last
    # cell free to avoid a terminal auto-wrap when the selection is long.
    stream = ui.stdout.file
    width = 0
    try:
        while True:
            if ui.interactive_stdout:
                line = Text(f"  > {selected + 1}. {choices[selected].label}")
                limit = max(1, ui.stdout.width - 1)
                line.truncate(limit, overflow="ellipsis" if ui.unicode else "crop")
                width = min(limit, max(width, line.cell_len))
                stream.write("\r" + line.plain + " " * (width - line.cell_len))
                stream.flush()
            key = read_key()
            if key == "ctrl_c":
                raise KeyboardInterrupt
            if key == "enter":
                return choices[selected].value
            if allow_back and key in ("esc", "left"):
                return GO_BACK
            if key in ("up", "k"):
                selected = (selected - 1) % len(choices)
            elif key in ("down", "j"):
                selected = (selected + 1) % len(choices)
            elif len(key) == 1 and key in "123456789" and int(key) <= len(choices):
                selected = int(key) - 1
    finally:
        if width:
            stream.write("\r" + " " * width + "\r")
            stream.flush()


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
    ui.stdout.print()
    ui.stdout.print(question, style="heading", markup=False)
    if help_text:
        ui.stdout.print(help_text, style="muted", markup=False, soft_wrap=False)
    _show_choices(ui, choices, default_index)
    if use_raw:
        hint = "  Up/Down or number   Enter select   Ctrl+C cancel"
        if allow_back:
            hint += "   Esc back"
        ui.stdout.print(hint, style="muted", soft_wrap=False)
        answer = _choose_with_keys(ui, choices, default_index, key_reader or _read_key, allow_back)
        if answer is not GO_BACK:
            print_step_answer(ui, question, next(c.label for c in choices if c.value == answer))
        return answer

    def validate(raw):
        from lazy_lanzy.errors import UsageError

        key = raw.strip().lower()
        if allow_back and key == "back":
            return GO_BACK
        if key.isascii() and key.isdecimal() and len(key) <= 5 and 1 <= int(key) <= len(choices):
            key = choices[int(key) - 1].value
        for item in choices:
            if key in (item.label.lower(), item.value.lower()):
                return fallback_validator(item.value) if fallback_validator else item.value
        if fallback_validator:
            return fallback_validator(raw)
        raise UsageError("Enter a listed number or name.")

    return prompt_text(ui, "Choice", default=choices[default_index].value, validator=validate)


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


def select_many(ui, question, choices, *, validate, key_reader=None):
    """Choose multiple compatible entries without repainting a wrapped menu."""
    from rich.text import Text

    from lazy_lanzy.errors import UsageError

    ui.stdout.print(question, style="heading", markup=False)
    _show_choices(ui, choices, -1)
    if key_reader is None and not _can_read_raw_key(ui):

        def checked(value):
            keys = []
            for part in value.split(","):
                part = part.strip().lower()
                if (
                    part.isascii()
                    and part.isdigit()
                    and len(part) <= 4
                    and 1 <= int(part) <= len(choices)
                ):
                    part = choices[int(part) - 1].value
                keys.append(part)
            return validate(keys)

        return prompt_text(
            ui, "Numbers or names, separated by commas", default="1", validator=checked
        )
    ui.stdout.print(
        "  Up/Down move   Space or number toggle   Enter confirm   Esc cancel",
        style="muted",
        soft_wrap=False,
    )
    read_key = key_reader or _read_key
    cursor = 0
    picked = set()
    stream = ui.stdout.file
    width = 0

    def clear():
        if width:
            stream.write("\r" + " " * width + "\r")
            stream.flush()

    try:
        while True:
            if ui.interactive_stdout:
                numbers = ",".join(str(i + 1) for i in sorted(picked)) or "-"
                mark = "x" if cursor in picked else " "
                line = Text(
                    f"  [{mark}] {cursor + 1}. {choices[cursor].label}   Selected {numbers}"
                    if ui.stdout.width >= 56
                    else f"[{mark}] {cursor + 1}  Picked {numbers}  {choices[cursor].label}"
                )
                limit = max(1, ui.stdout.width - 1)
                line.truncate(limit, overflow="ellipsis" if ui.unicode else "crop")
                width = min(limit, max(width, line.cell_len))
                stream.write("\r" + line.plain + " " * (width - line.cell_len))
                stream.flush()
            key = read_key()
            if key in ("esc", "ctrl_c"):
                raise KeyboardInterrupt
            if key in ("up", "k"):
                cursor = (cursor - 1) % len(choices)
            elif key in ("down", "j"):
                cursor = (cursor + 1) % len(choices)
            elif key == " ":
                picked.symmetric_difference_update({cursor})
            elif len(key) == 1 and key in "123456789" and int(key) <= len(choices):
                cursor = int(key) - 1
                picked.symmetric_difference_update({cursor})
            elif key == "enter":
                try:
                    result = validate([choices[i].value for i in sorted(picked or {cursor})])
                except UsageError as exc:
                    clear()
                    ui.stderr.print(exc.message, markup=False, style="error", soft_wrap=False)
                    continue
                clear()
                width = 0
                print_step_answer(
                    ui, question, ", ".join(choices[i].label for i in sorted(picked or {cursor}))
                )
                return result
    finally:
        clear()
