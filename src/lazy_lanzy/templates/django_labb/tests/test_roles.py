"""Test URL authorization independently of navigation visibility."""

import pytest
from django.contrib.auth.models import Group, Permission
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db


@pytest.fixture
def create(django_user_model):
    def member(name, role=None, **flags):
        user = django_user_model.objects.create_user(username=name, **flags)
        if role:
            user.groups.add(Group.objects.get(name=f"Dashboard {role}"))
        return user

    return member


@pytest.mark.parametrize(
    ("role", "analytics", "directory"),
    [(None, False, False), ("Viewer", False, False), ("Analyst", True, False),
     ("Manager", True, True)],
)
def test_access(client, create, role, analytics, directory):
    user = create("actor", role)
    target = create("member", "Viewer")
    users = reverse("core:users")
    update = reverse("core:update_user", args=[target.pk])
    assert client.get(users).status_code == client.post(update).status_code == 302
    client.force_login(user)
    html = client.get(reverse("core:home")).content.decode()
    assert "Django Admin" not in html
    for route, allowed in (("analytics", analytics), ("users", directory)):
        path = reverse(f"core:{route}")
        assert (f'href="{path}"' in html) == allowed
        assert (path in html) == allowed
        response = client.get(path, HTTP_X_UP_TARGET="#dashboard-main")
        assert response.status_code == (200 if allowed else 403)
    if not directory:
        assert client.post(update, {"action": "deactivate"}).status_code == 403
        target.refresh_from_db()
        assert target.is_active


def test_grants_and_revocation(client, create):
    actor = create("staff", is_staff=True)
    client.force_login(actor)
    html = client.get(reverse("core:home")).content.decode()
    assert "Django Admin" not in html.split("</aside>", 1)[0]
    assert reverse("admin:index") not in html.split("account-dropdown", 1)[1]
    assert client.get(reverse("admin:index")).status_code == 403
    assert client.get(reverse("core:users")).status_code == 403
    permission = Permission.objects.get(codename="view_dashboard_analytics")
    actor.user_permissions.add(permission)
    assert client.get(reverse("core:analytics")).status_code == 200
    actor.user_permissions.remove(permission)
    assert client.get(reverse("core:analytics")).status_code == 403


def test_management(client, create):
    actor = create("manager", "Manager")
    member = create("member", "Viewer")
    client.force_login(actor)
    update = reverse("core:update_user", args=[member.pk])
    assert client.get(update).status_code == 405
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(actor)
    assert strict.post(update, {"action": "deactivate"}).status_code == 403
    assert client.post(update, {"action": "role", "role": "Manager"}).status_code == 403
    assert client.post(update, {"action": "role", "role": "Staff"}).status_code == 403
    assert client.post(update, {"action": "role", "role": "Analyst"}).status_code == 302
    assert member.has_perm("auth.view_dashboard_analytics")
    assert member.groups.count() == 1
    for action, active in (("deactivate", False), ("activate", True)):
        assert client.post(update, {"action": action, "is_staff": "on"}).status_code == 302
        member.refresh_from_db()
        assert member.is_active == active and not member.is_staff
    result = client.get(reverse("core:users"), {"q": "member"})
    assert result.context["page"].paginator.count == 1
    saved = client.post(update + "?q=member&page=1", {"action": "role", "role": "Viewer"})
    assert saved.url == reverse("core:users") + "?q=member&page=1"
    client.force_login(member)
    assert client.get(reverse("core:analytics")).status_code == 403


def test_protected_targets(client, create):
    manager = create("manager", "Manager")
    staff = create("staff", is_staff=True)
    admin = create("admin", is_superuser=True)
    custom = create("custom")
    custom.groups.add(Group.objects.create(name="Billing"))
    direct = create("direct")
    direct.user_permissions.add(Permission.objects.get(codename="change_user"))
    peer = create("peer", "Manager")
    client.force_login(manager)
    for target in (manager, staff, admin, custom, direct, peer):
        url = reverse("core:update_user", args=[target.pk])
        assert client.post(url, {"action": "deactivate"}).status_code == 403
        assert client.post(url, {"action": "role", "role": "Viewer"}).status_code == 403
    client.force_login(admin)
    user = create("ordinary")
    url = reverse("core:update_user", args=[user.pk])
    assert client.post(url, {"action": "role", "role": "Manager"}).status_code == 302
    assert user.has_perm("auth.manage_dashboard_users") and not user.is_staff


def test_account_batch(client, create):
    manager = create("boss", "Manager")
    ordinary = create("ordinary", "Viewer")
    create("peer", "Manager")
    create("staff", is_staff=True)
    client.force_login(manager)
    path = reverse("core:users")
    tokens = client.post(path, {"action": "select"}).json()["tokens"]
    assert list(tokens) == [str(ordinary.pk)]
    data = {"pick": list(tokens.values()), "action": "deactivate"}
    assert client.post(path, {**data, "action": "delete"}).status_code == 403
    assert client.post(path, {**data, "action": "export"}).status_code == 403
    preview = client.post(path, data)
    ordinary.is_staff = True
    ordinary.save()
    client.post(path, {"action": "deactivate", "confirm": preview.context["token"]})
    ordinary.refresh_from_db()
    assert ordinary.is_active
