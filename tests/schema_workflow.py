"""Run inside the generated dashboard alongside its per-module tests."""

import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_ticket_workflow(admin_client, admin_user, monkeypatch):
    from apps.core.reports import report
    from apps.tickets.models import Ticket

    client = admin_client
    path = reverse("tickets:list")
    create = reverse("tickets:create")
    assert client.post(create, {"subject": "Alpha", "priority": "invalid"}).context["form"].errors
    assert client.post(create, {"subject": "Alpha", "priority": "high"}).status_code == 302
    item = Ticket.objects.get()
    assert item.due_date is None
    query = "?q=Alpha&sort=-subject&filter_priority=high&filter_due_date_from=2026-02-01"
    change = reverse("tickets:edit", args=[item.pk])
    data = {"subject": "Alpha", "priority": "high", "due_date": "2026-03-01", "notes": "<private>"}
    result = client.post(change + query + "&from_list=1", data)
    assert result.url == path + query
    Ticket.objects.create(subject="Other", notes="Alpha", priority="high", due_date="2026-03-01")
    Ticket.objects.create(subject="Alpha early", priority="high", due_date="2026-01-01")
    Ticket.objects.create(subject="Alpha low", priority="low", due_date="2026-03-01")
    result = client.get(path + query)
    assert [r.pk for r, *_ in result.context["rows"]] == [item.pk]
    assert client.get(path + query + "&filter_due_date_to=2026-02-28").context["rows"] == []
    assert b"&lt;private&gt;" in client.get(reverse("tickets:detail", args=[item.pk])).content
    assert (
        client.post(
            path, {"action": "export", "range": "filtered", "fields": "due_date"}
        ).status_code
        == 403
    )
    summary = report(result.wsgi_request)
    assert summary["total"] == summary["created"] == 4
    assert summary["status_modules"] == summary["module_count"] - 1
    from apps.widgets import renderer
    from apps.widgets.contract import preset

    page = preset("overview", True)
    page["widgets"].append(
        dict(
            id="desk",
            type="data-table",
            title="Desk",
            span=12,
            source=dict(module="tickets", operation="records"),
        )
    )
    monkeypatch.setattr(renderer, "definition", lambda name: page)
    html = client.get(reverse("core:home"), {"overview__desk__filter_priority": "low"}).content
    assert b"Alpha low" in html and b"Alpha early" not in html
    Ticket.objects.bulk_create(Ticket(subject=f"More {n}") for n in range(20))
    picks = list(client.post(path, {"action": "select"}).json()["tokens"].values())
    assert len(picks) == 24
    review = client.post(path, {"action": "delete", "pick": picks})
    confirm = {"action": "delete", "confirm": review.context["token"]}
    Ticket.objects.filter(pk=item.pk).update(subject="Changed")
    Ticket.objects.create(subject="Late")
    assert client.post(path, confirm).context["stale"]
    assert Ticket.objects.count() == 25
    admin_user.is_superuser = False
    admin_user.save()
    assert client.post(path, confirm).status_code == 403
    assert Ticket.objects.count() == 25
