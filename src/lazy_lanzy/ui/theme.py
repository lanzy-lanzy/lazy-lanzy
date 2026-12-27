"""Centralized semantic color tokens and Unicode/ASCII status glyphs."""

from __future__ import annotations

from dataclasses import dataclass

from rich.theme import Theme

# Semantic color tokens (hex values degrade automatically in Rich for
# 256-color and standard ANSI terminals, and are stripped under NO_COLOR).
COLOR_BRAND = "#818CF8"  # Indigo
COLOR_ACCENT = "#22D3EE"  # Cyan
COLOR_SUCCESS = "#22C55E"  # Green
COLOR_WARNING = "#F59E0B"  # Amber
COLOR_ERROR = "#EF4444"  # Red
COLOR_INFO = "#60A5FA"  # Blue
COLOR_MUTED = "bright_black"
COLOR_PRIMARY = "default"


def build_theme() -> Theme:
    """Return the Rich semantic theme for Lazy-Lanzy."""
    return Theme(
        {
            "brand": f"bold {COLOR_BRAND}",
            "accent": COLOR_ACCENT,
            "accent.bold": f"bold {COLOR_ACCENT}",
            "success": COLOR_SUCCESS,
            "success.bold": f"bold {COLOR_SUCCESS}",
            "warning": COLOR_WARNING,
            "warning.bold": f"bold {COLOR_WARNING}",
            "error": COLOR_ERROR,
            "error.bold": f"bold {COLOR_ERROR}",
            "info": COLOR_INFO,
            "muted": COLOR_MUTED,
            "primary": COLOR_PRIMARY,
            "heading": "bold",
            "command": COLOR_ACCENT,
            "path": "dim",
            "diff.add": COLOR_SUCCESS,
            "diff.del": COLOR_ERROR,
            "diff.hunk": COLOR_ACCENT,
            "diff.header": "bold",
        }
    )


@dataclass(frozen=True)
class Glyphs:
    """Restrained status indicators with ASCII-safe fallbacks."""

    brand: str
    ok: str
    err: str
    warn: str
    sel: str
    arrow: str
    info: str
    work: str
    rule: str


UNICODE_GLYPHS = Glyphs(
    brand="◆",
    ok="✓",
    err="✗",
    warn="!",
    sel="›",
    arrow="→",
    info="•",
    work="…",
    rule="─",
)

ASCII_GLYPHS = Glyphs(
    brand="*",
    ok="[OK]",
    err="[ERROR]",
    warn="[WARN]",
    sel=">",
    arrow="->",
    info="[INFO]",
    work="...",
    rule="-",
)
