"""Exception types used across Lazy-Lanzy.

Every expected failure raises a :class:`LazyLanzyError` with a human-readable
message and an optional actionable hint. The CLI turns these into friendly
output and a stable exit code instead of a traceback.
"""

from __future__ import annotations


class LazyLanzyError(Exception):
    """Base class for expected, user-facing failures."""

    exit_code = 1

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class UsageError(LazyLanzyError):
    """Invalid arguments, options, or interactive answers."""

    exit_code = 2


class UnknownTemplateError(UsageError):
    """A template identifier that is not present in the registry."""


class PlannedTemplateError(UsageError):
    """A roadmap template that is registered but not implemented yet."""


class GenerationError(LazyLanzyError):
    """The scaffold could not be rendered or committed."""


class CollisionError(GenerationError):
    """Files at the destination would be overwritten without permission."""


class ManifestError(LazyLanzyError):
    """The project manifest is missing, unreadable, or invalid."""


class DocsError(LazyLanzyError):
    """Documentation generation could not be completed."""
