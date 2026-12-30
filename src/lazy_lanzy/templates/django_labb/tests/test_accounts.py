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


@pytest.fixture(autouse=True)
def enable_signup(monkeypatch):
    from django.conf import settings

    monkeypatch.setattr(settings, "PUBLIC_SIGNUP", True)


def test_public_signup_disabled(client, settings):
    settings.PUBLIC_SIGNUP = False
    url = reverse('accounts:register')
    assert client.post(url).status_code == client.get(url).status_code == 404
    assert url not in client.get(reverse('accounts:login')).content.decode()


def test_login_limits_and_redaction(client, caplog):
    from django.core.cache import cache

    cache.clear()
    try:
        login = reverse("accounts:login")
        for attempt in range(11):
            response = client.post(
                login, {"username": "private-login", "password": "private-password"},
                HTTP_X_FORWARDED_FOR=f"192.0.2.{attempt}",
            )
            assert response.status_code == (200 if attempt < 10 else 429)
        assert response["Retry-After"] == "300"
        assert "login_failed" in caplog.text and "login_throttled" in caplog.text
        assert "private-password" not in caplog.text and "private-login" not in caplog.text
    finally:
        cache.clear()


def test_admin_self_protection(client, django_user_model):
    user = django_user_model.objects.create_superuser(username="single")
    client.force_login(user)
    for action in ("delete", "change"):
        path = reverse(f"admin:auth_user_{action}", args=[user.pk])
        assert client.post(path, {"post": "yes"}).status_code == 403
    assert client.post(reverse("admin:auth_user_changelist"), {
        "action": "delete_selected", "_selected_action": user.pk, "post": "yes"
    }).status_code == 403
    user.refresh_from_db()
    assert user.is_active and user.is_staff and user.is_superuser


def test_proxy_header_requires_known_peer(client, settings):
    settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    settings.TRUSTED_PROXY_IPS = ["192.0.2.1"]
    for address, secure in (("192.0.2.1", True), ("192.0.2.2", False)):
        result = client.get("/health/", REMOTE_ADDR=address, HTTP_X_FORWARDED_PROTO="https")
        assert result.wsgi_request.is_secure() is secure


def test_owner_scope_and_assignment(django_user_model):
    from django import forms
    from django.contrib.auth.models import Permission

    from apps.accounts.models import DashboardLayout
    from apps.core.access import scope_form, visible

    class LayoutForm(forms.ModelForm):
        class Meta:
            model = DashboardLayout
            fields = ("page", "owner")

    user = django_user_model.objects.create_user("ordinary")
    other = django_user_model.objects.create_superuser("privileged")
    user.user_permissions.add(Permission.objects.get(codename="view_dashboardlayout"))
    own = DashboardLayout.objects.create(page="home", scope="mine", owner=user, layout={})
    DashboardLayout.objects.create(page="home", scope="other", owner=other, layout={})
    assert list(visible(user, DashboardLayout)) == [own]
    assert visible(other, DashboardLayout).count() == 2
    for instance in (own, None):
        form = LayoutForm({"page": "home", "owner": other.pk}, instance=instance)
        scope_form(user, form)
        assert form.is_valid() and form.save(commit=False).owner == user
