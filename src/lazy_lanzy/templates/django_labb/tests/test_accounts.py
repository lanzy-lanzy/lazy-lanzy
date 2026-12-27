"""Exercise the generated project through its public Django routes."""

import re
import secrets
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


@pytest.fixture
def credentials():
    password = secrets.token_urlsafe(24)
    return {
        "username": "alex",
        "email": "alex@example.com",
        "password1": password,
        "password2": password,
    }


@pytest.mark.parametrize("route", ["home", "analytics", "settings", "components"])
def test_private_views(client, route):
    path = reverse(f"core:{route}")
    response = client.get(path, {"q": "Retail"}, HTTP_X_UP_TARGET="#dashboard-main")
    assert response.status_code == 302
    redirect = urlsplit(response.url)
    assert redirect.path == reverse("accounts:login")
    assert parse_qs(redirect.query)["next"] == [path + "?q=Retail"]
    assert "no-store" in response.headers["Cache-Control"]
    assert client.get("/health/").json()["status"] == "ok"


def test_registration_login_and_logout(client, credentials, django_user_model):
    response = client.post(reverse("accounts:register"), {**credentials, "role": "Manager"})
    assert response.url == reverse("core:home")
    user = django_user_model.objects.get(username="alex")
    assert user.groups.get().name == "Dashboard Viewer"
    assert user.email == credentials["email"] and not user.is_staff
    assert user.check_password(credentials["password1"])
    assert client.session[SESSION_KEY] == str(user.pk)
    home = client.get(response.url)
    assert "Signed in as" in home.content.decode()
    assert "no-store" in home.headers["Cache-Control"]
    logout = reverse("accounts:logout")
    assert client.get(logout).status_code == 405
    assert client.post(logout).url == reverse("accounts:login")
    assert SESSION_KEY not in client.session
    login = {"username": "alex", "password": credentials["password1"]}
    destination = reverse("core:analytics") + "?q=Retail"
    response = client.post(reverse("accounts:login"), {**login, "next": destination})
    assert response.url == destination
    client.logout()
    response = client.post(reverse("accounts:login"), {**login, "next": "https://example.net/"})
    assert response.url == reverse("core:home")


def test_validation(client, credentials, django_user_model):
    url = reverse("accounts:register")
    for changes in (
        {"password2": "different"},
        {"email": ""},
        {"password1": "1", "password2": "1"},
    ):
        assert client.post(url, {**credentials, **changes}).context["form"].errors
    assert not django_user_model.objects.exists()
    client.post(url, credentials)
    client.logout()
    duplicate = client.post(url, {**credentials, "username": "other", "email": "ALEX@example.com"})
    assert "email" in duplicate.context["form"].errors
    assert "username" in client.post(url, credentials).context["form"].errors
    failed = client.post(reverse("accounts:login"), {"username": "alex", "password": "bad"})
    assert failed.context["form"].non_field_errors()
    assert SESSION_KEY not in client.session


def test_reset_link(client, credentials):
    client.post(reverse("accounts:register"), credentials)
    client.logout()
    url = reverse("accounts:password_reset")
    sent = reverse("accounts:password_reset_done")
    assert client.post(url, {"email": "absent@example.com"}).url == sent
    assert not mail.outbox
    assert client.post(url, {"email": credentials["email"]}).url == sent
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [credentials["email"]]
    link = re.search(r"https?://\S+", mail.outbox[0].body).group()
    assert "Link unavailable" in client.get("/reset/invalid/token/").content.decode()
    response = client.get(link, follow=True)
    assert response.context["validlink"]
    password = secrets.token_urlsafe(24)
    result = client.post(
        response.request["PATH_INFO"], {"new_password1": password, "new_password2": password}
    )
    assert result.url == reverse("accounts:password_reset_complete")
    assert not client.get(link, follow=True).context["validlink"]
    assert not client.login(username="alex", password=credentials["password1"])
    assert client.login(username="alex", password=password)


def test_csrf_required(credentials):
    client = Client(enforce_csrf_checks=True)
    for route in ("login", "register", "password_reset", "logout"):
        assert client.post(reverse(f"accounts:{route}"), credentials).status_code == 403
    client.get(reverse("accounts:register"))
    response = client.post(
        reverse("accounts:register"),
        {**credentials, "csrfmiddlewaretoken": client.cookies["csrftoken"].value},
    )
    assert response.status_code == 302
    assert client.post(reverse("accounts:logout")).status_code == 403
    assert SESSION_KEY in client.session
