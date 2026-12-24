"""Tests for the process health endpoint."""

from __future__ import annotations

from django.test import Client


def test_health_returns_ok(client: Client) -> None:
    response = client.get("/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "[[ project_name ]]"}


def test_health_only_accepts_get(client: Client) -> None:
    response = client.post("/health/")

    assert response.status_code == 405
