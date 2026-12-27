[% if dashboard %]"""Dashboard pages and shared layout contracts."""

import pytest
from django.contrib.auth.models import Group
from django.template.loader import render_to_string
from django.urls import reverse


@pytest.fixture(autouse=True)
def signed_in(client, django_user_model, db):
    user = django_user_model.objects.create_user(username="tester")
    user.groups.add(Group.objects.get(name="Dashboard Analyst"))
    client.force_login(user)


@pytest.mark.parametrize("name", ["home", "analytics", "settings", "components"])
def test_home_page_renders(client, name):
    url = reverse(f"core:{name}")
    response = client.get(url)
    assert response.status_code == 200
    html = response.content.decode()
    assert 'id="dashboard-main"' in html
    assert 'data-dashboard-style="[[ dashboard_theme ]]"' in html
    for asset in ("css/output.css", "css/dashboard.css", "vendor/alpine.min.js", "js/dashboard.js"):
        assert f"/static/{asset}" in html
    active = [item["url"] for group in response.context["navigation"]
              for item in group["items"] if item["active"]]
    assert active == ([] if name == "components" else [url])
    assert html.count('aria-current="page"') == len(active)
    assert 'class="dash-rail-toggle"' in html
    sidebar = html.split('<aside id="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert 'class="dash-sidebar-footer"' in sidebar
    for label in ("Health", "Components", "Django Admin"):
        assert label not in sidebar
    assert client.post(url).status_code == 405


def test_shared_namespace(client, monkeypatch):
    from apps.core import navigation

    links = [
        {"label": "Overview", "url_name": "core:home", "namespace": "core"},
        {"label": "More", "url_name": "core:settings", "namespace": "core",
         "view_names": ["core:analytics"]},
    ]
    monkeypatch.setattr(navigation, "SIDEBAR_NAVIGATION", [{"label": "Main", "items": links}])
    result = client.get(reverse("core:analytics"))
    assert result.context["section"] == "More"
    assert result.content.count(b'aria-current="page"') == 1


def test_public_layout():
    html = render_to_string("layouts/public.html")
    assert "navbar" in html and "<footer" in html
    assert 'id="sidebar"' not in html


def test_empty_overview(client):
    response = client.get(reverse("core:home"))
    assert response.context["total"] == 0
    assert response.context["rows"] == []
    assert response.context["page_title"]


def test_protected_widget_page(client, tmp_path, settings):
    import json

    from django.test import Client

    from apps.widgets.contract import preset

    settings.BASE_DIR = tmp_path
    folder = tmp_path / "config/pages"
    folder.mkdir(parents=True)
    (folder / "reports.json").write_text(json.dumps(preset("reports", True)))
    path = reverse("core:widget_page", args=["reports"])
    assert Client().get(path).status_code == 302
    assert client.get(path).status_code == 200
    assert client.get(reverse("core:widget_page", args=["analytics"])).status_code == 404
    assert client.post(path).status_code == 405


def test_component_gallery(client):
    assert reverse("core:components") == "/components/"
    html = client.get("/components/").content.decode()
    for content in ("Development only", "<dialog", "Validate", "Table pages", "Loading"):
        assert content in html


def test_filter(client, monkeypatch):
    from apps.widgets import renderer
    from apps.widgets.contract import preset

    monkeypatch.setattr(renderer, "definition", preset)
    filtered = client.get(reverse("core:analytics"), {"q": "retail"}).content.decode()
    assert "No matches" in filtered
    assert 'value="retail"' in filtered
    response = client.get(reverse("core:analytics"), {"q": "missing"})
    assert "No matches" in response.content.decode()
[% else %]"""Tests for the starter home page."""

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
[% endif %]
