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


def test_shell_controls(client, settings, django_user_model):
    response = client.get(reverse("core:home"))
    html = response.content.decode()
    assert 'id="command-dialog"' in html and 'id="command-source"' in html
    assert "Edit dashboard" not in html and "Role defaults" not in html
    assert "lazy-lanzy add crud" not in html and "data-checklist" not in html
    assert 'class="dash-mark"' not in html.split('<main id="dashboard-main"', 1)[1]
    if settings.DASHBOARD_LAYOUTS == "personal":
        assert "Personalize" in html
    actor = django_user_model.objects.create_user("restricted")
    client.force_login(actor)
    source = client.get(reverse("core:home")).content.decode().split(
        'id="command-source">', 1
    )[1].split("</template>", 1)[0]
    assert "Analytics" not in source and "Users" not in source
    assert all(f"{key}/" not in source for key in settings.CRUD_MODULES)


def test_blank_and_unavailable(client, monkeypatch):
    from apps.widgets import renderer
    from apps.widgets.contract import preset

    def unavailable(*args, **kwargs):
        raise RuntimeError("internal provider details")

    monkeypatch.setattr(renderer, "report", unavailable)
    monkeypatch.setattr(renderer, "definition", lambda name: preset(name, True))
    html = client.get(reverse("core:home")).content
    assert b"Welcome to your workspace" in html and b"temporarily unavailable" not in html
    monkeypatch.setattr(renderer, "definition", preset)
    html = client.get(reverse("core:home")).content
    assert b"temporarily unavailable" in html and b"internal provider details" not in html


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


def test_configured_layout_access(client, django_user_model, settings):
    client.force_login(django_user_model.objects.create_superuser("layout-owner"))
    mode = settings.DASHBOARD_LAYOUTS
    scopes = (("personal", mode == "personal"), ("Viewer", mode in ("personal", "roles")))
    for scope, enabled in scopes:
        url = reverse("core:preferences", args=["overview", scope])
        assert client.get(url).status_code == (200 if enabled else 403)
        if not enabled:
            assert client.post(url).status_code == 403
    edit = reverse("core:edit_page", args=["overview"])
    assert client.get(edit).status_code == (403 if mode == "fixed" else 200)


def test_editor_access(client, django_user_model, settings):
    settings.DASHBOARD_LAYOUTS = "personal"
    from django.test import Client

    url = reverse("core:edit_page", args=["overview"])
    assert Client().get(url).status_code == 302
    assert client.get(url).status_code == 403
    assert client.post(url).status_code == 403
    owner = django_user_model.objects.create_superuser("owner")
    secure = Client(enforce_csrf_checks=True)
    secure.force_login(owner)
    assert secure.post(url).status_code == 403
    assert secure.get(url).status_code == 200
    assert secure.get(reverse("core:edit_page", args=["missing"])).status_code == 404


@pytest.mark.parametrize("name", ["overview", "analytics", "reports"])
def test_edit_page(client, django_user_model, tmp_path, settings, monkeypatch, name):
    settings.DASHBOARD_LAYOUTS = "personal"
    import json
    from unittest.mock import patch

    from apps.widgets.contract import preset

    settings.BASE_DIR = tmp_path
    monkeypatch.delenv("DJANGO_WIDGET_READ_ONLY", raising=False)
    folder = tmp_path / "config/pages"
    folder.mkdir(parents=True)
    path = folder / f"{name}.json"
    original = json.dumps(preset(name, True)).encode()
    path.write_bytes(original)
    url = reverse("core:edit_page", args=[name])
    owner = django_user_model.objects.create_superuser("owner")
    client.force_login(owner)
    response = client.get(url)
    draft = response.context["initial"]
    draft["widgets"].append(dict(id="note", type="text", title="Hello", span=6, text="<b>Hi</b>"))
    payload = dict(page=draft, revision=response.context["revision"])

    def post(action):
        return client.post(url, dict(payload, action=action), content_type="application/json")

    html = post("preview").json()["html"]
    assert "Hello" in html and "&lt;b&gt;Hi&lt;/b&gt;" in html
    assert path.read_bytes() == original
    draft["widgets"][0]["span"] = 20
    assert post("save").status_code == 400
    draft["widgets"][0]["span"] = 6
    monkeypatch.setenv("DJANGO_WIDGET_READ_ONLY", "1")
    assert post("save").status_code == 403
    assert post("preview").status_code == 200
    monkeypatch.delenv("DJANGO_WIDGET_READ_ONLY")
    with patch("apps.widgets.editor.os.replace", side_effect=OSError):
        assert post("save").status_code == 503
    assert path.read_bytes() == original and list(folder.iterdir()) == [path]
    result = post("save")
    assert result.status_code == 200
    assert json.loads(path.read_bytes()) == draft
    assert b"Hello" in client.get(result.json()["url"]).content
    draft["title"] = "Stale"
    assert post("save").status_code == 409
    assert json.loads(path.read_bytes())["title"] != "Stale"
    owner.is_superuser = False
    owner.save()
    assert post("save").status_code == 403


def test_layout_precedence(client, django_user_model, settings):
    settings.DASHBOARD_LAYOUTS = "personal"
    from apps.widgets.contract import preset

    personal = reverse("core:preferences", args=["overview", "personal"])
    role = reverse("core:preferences", args=["overview", "Analyst"])
    home = reverse("core:home")
    first = django_user_model.objects.get(username="tester")
    owner = django_user_model.objects.create_superuser("owner")
    other = django_user_model.objects.create_user("other")
    other.groups.add(Group.objects.get(name="Dashboard Analyst"))

    def post(url, action, revision, title):
        page = dict(preset("overview", True), title=title)
        return client.post(url, dict(action=action, page=page, revision=revision),
                           content_type="application/json")

    assert client.get(role).status_code == 403
    client.force_login(owner)
    assert post(role, "save", "new", "Analyst page").status_code == 200
    rev = client.get(role).context["revision"]
    client.force_login(first)
    assert client.get(home).context["page_title"] == "Analyst page"
    assert post(role, "reset", rev, "").status_code == 403
    assert post(personal, "preview", "new", "Private").status_code == 200
    assert client.get(home).context["page_title"] == "Analyst page"
    assert post(personal, "save", "new", "Private").status_code == 200
    mine = client.get(personal).context["revision"]
    assert post(personal, "save", "new", "Stale").status_code == 409
    assert client.get(home).context["page_title"] == "Private"
    client.force_login(other)
    assert client.get(home).context["page_title"] == "Analyst page"
    assert post(personal, "reset", mine, "").status_code == 409
    client.force_login(first)
    assert post(personal, "reset", mine, "").status_code == 200
    assert client.get(home).context["page_title"] == "Analyst page"
    first.groups.clear()
    assert client.get(home).context["layout_source"] == "Shared"
    analytics = reverse("core:preferences", args=["analytics", "personal"])
    assert client.get(analytics).status_code == 403
    client.force_login(owner)
    assert post(role, "reset", rev, "").status_code == 200


def test_layout_revocation(client, django_user_model, settings, monkeypatch):
    settings.DASHBOARD_LAYOUTS = "personal"
    from apps.widgets import renderer
    from apps.widgets.contract import preset

    settings.CRUD_MODULES = {"auth": "User"}
    monkeypatch.setattr(renderer, "definition", preset)
    actor = django_user_model.objects.get(username="tester")
    from django.contrib.auth.models import Permission

    grant = Permission.objects.get(content_type__app_label="auth", codename="view_user")
    actor.user_permissions.add(grant)
    path = reverse("core:preferences", args=["overview", "personal"])
    page = preset("overview", True)
    page["widgets"].append(dict(id="count", type="stat-card", title="Private count",
                                span=12, source={"module": "auth"}))
    payload = dict(action="save", page=page, revision="new")
    assert client.post(path, payload, content_type="application/json").status_code == 200
    assert b"Private count" in client.get(reverse("core:home")).content
    actor.user_permissions.remove(grant)
    assert b"Private count" not in client.get(reverse("core:home")).content
    assert b"Private count" not in client.get(path).content
    assert client.post(path, payload, content_type="application/json").status_code == 400


def test_layout_query_budget(client, django_assert_num_queries, settings):
    settings.DASHBOARD_LAYOUTS = "personal"
    from apps.widgets.preferences import resolve

    actor = client.get(reverse("core:home")).wsgi_request.user
    with django_assert_num_queries(1):
        resolve(actor, "overview")


def test_component_gallery(client):
    assert reverse("core:components") == "/components/"
    html = client.get("/components/").content.decode()
    for content in ("Development only", "<dialog", "Validate", "Table pages", "Loading"):
        assert content in html


def test_component_examples(client):
    html = client.get(reverse("core:components")).content.decode()
    assert html.count("data-copy") >= 20
    assert "&lt;c-ui.overlay" in html and "ui-sheet" in html
    assert 'aria-describedby="title-error"' in html
    assert 'type="file"' in html and 'type="date"' in html
    assert "ui-drawer" in html and "ui-timeline" in html
    assert "Motion" in html and "Reduced" in html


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
