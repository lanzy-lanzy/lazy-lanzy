"""Shared pytest configuration for [[ project_title ]].

pytest-django supplies the ``client``, ``rf``, ``settings``, and ``db``
fixtures. Add project-wide fixtures here as the application grows.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def home_url() -> str:
    """Return the URL of the starter home page."""
    return "/"
