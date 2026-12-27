"""End-to-end tests for the [[ project_title ]] portfolio."""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.portfolio.models import Article, ContactMessage, Project


@pytest.mark.django_db
def test_seed_portfolio_is_idempotent() -> None:
    call_command("seed_portfolio")
    first_count = Project.objects.count()
    assert first_count == 4
    call_command("seed_portfolio")
    assert Project.objects.count() == first_count


@pytest.mark.django_db
def test_home_projects_and_category_filter(client) -> None:
    call_command("seed_portfolio")
    response = client.get(reverse("portfolio:home"))
    assert response.status_code == 200
    assert b"Meridian Commerce Ops" in response.content

    filtered = client.get(reverse("portfolio:projects") + "?category=design")
    assert filtered.status_code == 200
    assert b"Atelier UI System" in filtered.content
    assert b"Meridian Commerce Ops" not in filtered.content


@pytest.mark.django_db
def test_project_detail_and_unpoly_modal(client) -> None:
    call_command("seed_portfolio")
    project = Project.objects.first()
    assert project is not None
    url = reverse("portfolio:project_detail", args=[project.slug])

    full = client.get(url)
    assert full.status_code == 200
    assert project.title.encode() in full.content

    modal = client.get(url, HTTP_X_UP_MODE="modal")
    assert modal.status_code == 200
    assert project.title.encode() in modal.content


@pytest.mark.django_db
def test_writing_and_article_detail(client) -> None:
    call_command("seed_portfolio")
    res = client.get(reverse("portfolio:writing"))
    assert res.status_code == 200
    article = Article.objects.filter(published=True).first()
    assert article is not None
    detail = client.get(reverse("portfolio:article_detail", args=[article.slug]))
    assert detail.status_code == 200
    assert article.title.encode() in detail.content


@pytest.mark.django_db
def test_contact_form_and_honeypot(client) -> None:
    url = reverse("portfolio:contact")
    assert client.get(url).status_code == 200

    # Valid submission saves ContactMessage
    ok = client.post(
        url,
        {
            "name": "Alex Rivera",
            "email": "alex@example.com",
            "subject": "New project",
            "message": "Looking to collaborate on a Django web platform.",
            "website": "",
        },
        follow=True,
    )
    assert ok.status_code == 200
    assert ContactMessage.objects.filter(email="alex@example.com").count() == 1

    # Honeypot blocks spam
    spam = client.post(
        url,
        {
            "name": "Bot",
            "email": "bot@spam.example",
            "subject": "Spam",
            "message": "Buy cheap links right now please!",
            "website": "https://spam.example",
        },
    )
    assert spam.status_code == 200
    assert ContactMessage.objects.filter(email="bot@spam.example").count() == 0


@pytest.mark.django_db
def test_health_and_seo_routes(client) -> None:
    health = client.get(reverse("portfolio:health"))
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    assert client.get(reverse("portfolio:robots")).status_code == 200
    assert client.get(reverse("portfolio:sitemap")).status_code == 200
