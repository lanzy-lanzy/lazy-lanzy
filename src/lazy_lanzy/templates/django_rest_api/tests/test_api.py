"""API contract, JWT auth, permission, and OpenAPI schema tests."""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

User = get_user_model()


@pytest.mark.django_db
def test_health_index_and_openapi_schema() -> None:
    client = APIClient()

    health = client.get("/health/")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    index = client.get("/")
    assert index.status_code == 200
    assert index.json()["template"] == "django-rest-api"

    schema = client.get("/api/schema/")
    assert schema.status_code == 200
    assert b"openapi:" in schema.content

    assert client.get("/api/docs/").status_code == 200
    assert client.get("/api/redoc/").status_code == 200


@pytest.mark.django_db
def test_jwt_register_login_me_and_items_crud() -> None:
    client = APIClient()

    reg = client.post(
        "/api/v1/auth/register/",
        {"username": "alice", "email": "alice@example.com", "password": "StrongPassword123!"},
        format="json",
    )
    assert reg.status_code == 201

    tok = client.post(
        "/api/v1/auth/token/",
        {"username": "alice", "password": "StrongPassword123!"},
        format="json",
    )
    assert tok.status_code == 200
    access = tok.json()["access"]

    # Unauthenticated write is rejected with standardized error envelope
    denied = client.post("/api/v1/items/", {"name": "Blocked"}, format="json")
    assert denied.status_code == 401
    assert "error" in denied.json()

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.json()["username"] == "alice"

    created = client.post(
        "/api/v1/items/",
        {"name": "Launch API", "description": "Ship v1 endpoints", "status": "active"},
        format="json",
    )
    assert created.status_code == 201
    item_id = created.json()["id"]

    filtered = client.get("/api/v1/items/?status=active&search=Launch")
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 1

    # Another user cannot mutate Alice's item
    bob = User.objects.create_user(username="bob", password="StrongPassword123!")
    bob_client = APIClient()
    bob_client.force_authenticate(user=bob)
    forbidden = bob_client.patch(
        f"/api/v1/items/{item_id}/", {"name": "Hijacked"}, format="json"
    )
    assert forbidden.status_code == 404
    assert bob_client.get(f"/api/v1/items/{item_id}/").status_code == 404
    assert bob_client.get("/api/v1/items/?search=Launch").json()["count"] == 0
    assert APIClient().get("/api/v1/items/").status_code == 401
    assert "error" in forbidden.json()

    # Owner can update and delete
    updated = client.patch(f"/api/v1/items/{item_id}/", {"status": "archived"}, format="json")
    assert updated.status_code == 200
    assert updated.json()["status"] == "archived"

    deleted = client.delete(f"/api/v1/items/{item_id}/")
    assert deleted.status_code == 204


@pytest.fixture(autouse=True)
def enable_signup(settings):
    settings.PUBLIC_SIGNUP = True


def test_signup_disabled(client, settings):
    settings.PUBLIC_SIGNUP = False
    assert client.post('/api/v1/auth/register/').status_code == 404
