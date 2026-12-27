"""Server-rendered views for the [[ project_title ]] portfolio."""

from __future__ import annotations

from django.contrib import messages
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from apps.portfolio.forms import ContactForm
from apps.portfolio.models import (
    Article,
    Experience,
    Project,
    SiteProfile,
    Testimonial,
)

CAPABILITIES = (
    {
        "title": "Interface & Design Systems",
        "eyebrow": "Craft",
        "summary": "Accessible component libraries, responsive grids, and crisp typography.",
        "skills": ("Tailwind CSS", "daisyUI", "Alpine.js", "Unpoly", "WCAG AA"),
    },
    {
        "title": "Server-Rendered Web Apps",
        "eyebrow": "Architecture",
        "summary": "Fast, resilient Django applications with clean domain boundaries.",
        "skills": ("Django 5", "Python", "PostgreSQL", "SQLite", "HTML5"),
    },
    {
        "title": "APIs & Integrations",
        "eyebrow": "Systems",
        "summary": "Versioned REST endpoints, background workflows, and reliable webhooks.",
        "skills": ("REST", "OpenAPI", "Auth & RBAC", "Pytest", "CI/CD"),
    },
)


def _profile() -> SiteProfile:
    profile = SiteProfile.objects.first()
    if profile is not None:
        return profile
    return SiteProfile()


def _is_unpoly_modal(request: HttpRequest) -> bool:
    return request.headers.get("X-Up-Mode", "").lower() in {"modal", "drawer", "popup"}


@require_GET
def home(request: HttpRequest) -> HttpResponse:
    category = (request.GET.get("category") or "").strip().lower()
    valid_categories = {key for key, _ in Project.CATEGORY_CHOICES}
    projects_qs = Project.objects.filter(featured=True)
    if category in valid_categories:
        projects_qs = projects_qs.filter(category=category)
    else:
        category = ""

    return render(
        request,
        "portfolio/home.html",
        {
            "profile": _profile(),
            "projects": list(projects_qs[:6]),
            "categories": Project.CATEGORY_CHOICES,
            "active_category": category,
            "capabilities": CAPABILITIES,
            "experiences": list(Experience.objects.all()[:5]),
            "articles": list(Article.objects.filter(published=True)[:3]),
            "testimonials": list(Testimonial.objects.filter(featured=True)[:3]),
        },
    )


@require_GET
def projects(request: HttpRequest) -> HttpResponse:
    category = (request.GET.get("category") or "").strip().lower()
    valid_categories = {key for key, _ in Project.CATEGORY_CHOICES}
    qs = Project.objects.all()
    if category in valid_categories:
        qs = qs.filter(category=category)
    else:
        category = ""
    return render(
        request,
        "portfolio/projects.html",
        {
            "profile": _profile(),
            "projects": list(qs),
            "categories": Project.CATEGORY_CHOICES,
            "active_category": category,
        },
    )


@require_GET
def project_detail(request: HttpRequest, slug: str) -> HttpResponse:
    project = get_object_or_404(Project, slug=slug)
    related = list(Project.objects.exclude(pk=project.pk)[:2])
    return render(
        request,
        "portfolio/project_detail.html",
        {
            "profile": _profile(),
            "project": project,
            "related_projects": related,
            "in_modal": _is_unpoly_modal(request),
        },
    )


@require_GET
def writing(request: HttpRequest) -> HttpResponse:
    articles = list(Article.objects.filter(published=True))
    return render(
        request,
        "portfolio/writing.html",
        {
            "profile": _profile(),
            "articles": articles,
        },
    )


@require_GET
def article_detail(request: HttpRequest, slug: str) -> HttpResponse:
    article = get_object_or_404(Article, slug=slug, published=True)
    return render(
        request,
        "portfolio/article_detail.html",
        {
            "profile": _profile(),
            "article": article,
        },
    )


@require_http_methods(["GET", "POST"])
def contact(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thanks for reaching out — your message has been received.")
            return redirect("portfolio:contact")
        status_code = 422 if request.headers.get("X-Up-Target") else 200
        return render(
            request,
            "portfolio/contact.html",
            {"profile": _profile(), "form": form},
            status=status_code,
        )
    return render(
        request,
        "portfolio/contact.html",
        {"profile": _profile(), "form": ContactForm()},
    )


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse(
        {"status": "ok", "project": "[[ project_name ]]", "template": "django-portfolio"}
    )


@require_GET
def robots_txt(request: HttpRequest) -> HttpResponse:
    sitemap_url = request.build_absolute_uri(reverse("portfolio:sitemap"))
    body = f"User-agent: *\nAllow: /\nSitemap: {sitemap_url}\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


@require_GET
def sitemap_xml(request: HttpRequest) -> HttpResponse:
    urls = [
        request.build_absolute_uri(reverse("portfolio:home")),
        request.build_absolute_uri(reverse("portfolio:projects")),
        request.build_absolute_uri(reverse("portfolio:writing")),
        request.build_absolute_uri(reverse("portfolio:contact")),
    ]
    for project in Project.objects.only("slug"):
        urls.append(
            request.build_absolute_uri(reverse("portfolio:project_detail", args=[project.slug]))
        )
    for article in Article.objects.filter(published=True).only("slug"):
        urls.append(
            request.build_absolute_uri(reverse("portfolio:article_detail", args=[article.slug]))
        )
    items = "".join(f"<url><loc>{url}</loc></url>" for url in urls)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{items}</urlset>"
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")
