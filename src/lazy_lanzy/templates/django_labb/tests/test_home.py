"""Tests for the starter home page."""

from __future__ import annotations

import pytest
from django.test import Client


@pytest.mark.django_db
def test_home_page_renders(client: Client, home_url: str) -> None:
    response = client.get(home_url)

    assert response.status_code == 200
    assert "[[ project_title ]]" in response.content.decode()
    assert "Django starter ready" in response.content.decode()


@pytest.mark.django_db
def test_home_page_uses_labb_dependencies(client: Client) -> None:
    response = client.get("/")
    html = response.content.decode()

    # <c-lb.m.dependencies /> resolves to the compiled labb stylesheet.
    assert "/static/css/output.css" in html
    # labb components render their daisyUI classes.
    assert "navbar" in html
    assert "btn" in html


def test_home_page_only_accepts_get(client: Client) -> None:
    response = client.post("/")

    assert response.status_code == 405
