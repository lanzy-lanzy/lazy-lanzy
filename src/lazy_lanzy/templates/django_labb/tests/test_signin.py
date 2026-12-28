import pytest
from django.conf import settings
from django.shortcuts import resolve_url
from django.test import Client


@pytest.mark.django_db
def test_session(django_user_model):
    assert resolve_url(settings.LOGIN_URL) == "/login/"
    client = Client(enforce_csrf_checks=True)
    django_user_model.objects.create_user(username="example", password="test-password")
    assert b"Sign in" in client.get("/").content
    assert client.get("/login/").status_code == 200
    data = {"username": "example", "password": "test-password", "next": "https://example.org/"}
    assert client.post("/login/", data).status_code == 403
    data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
    assert client.post("/login/", data).url == "/"
    assert b"Sign out" in client.get("/").content
    assert client.get("/logout/").status_code == 405
    assert client.post("/logout/").status_code == 403
    token = client.cookies["csrftoken"].value
    assert client.post("/logout/", {"csrfmiddlewaretoken": token}).url == "/"
    assert b"Sign in" in client.get("/").content
