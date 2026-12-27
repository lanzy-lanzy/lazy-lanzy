"""Views for the starter home page and health endpoint."""

from __future__ import annotations

[% if dashboard %]from django.contrib.auth.decorators import login_required, permission_required
[% endif %]from django.http import HttpRequest, HttpResponse, JsonResponse
[% if not dashboard %]from django.shortcuts import render
[% else %]from django.views.decorators.cache import never_cache
[% endif %]from django.views.decorators.http import require_GET
[% if dashboard %]
from apps.accounts.roles import ANALYTICS

from . import reports
from .navigation import dashboard_page
[% endif %]

[% if dashboard %]@never_cache
@login_required
[% endif %]@require_GET
def home(request: HttpRequest) -> HttpResponse:
    """Render the labb-powered starter home page."""
[% if dashboard %]    return dashboard_page(request, "core/home.html", **reports.report(request))


@never_cache
@login_required
@permission_required(ANALYTICS, raise_exception=True)
@require_GET
def analytics(request: HttpRequest) -> HttpResponse:
    return dashboard_page(request, "core/analytics.html", **reports.report(request, True))


@never_cache
@login_required
@require_GET
def settings_view(request: HttpRequest) -> HttpResponse:
    return dashboard_page(request, "core/settings.html")


@never_cache
@login_required
@require_GET
def components(request: HttpRequest) -> HttpResponse:
    # Keep the development gallery independent of protected reports.
    rows = [
        {"name": "Online", "orders": 12, "revenue": "$360"},
        {"name": "Retail", "orders": 8, "revenue": "$240"},
        {"name": "Wholesale", "orders": 4, "revenue": "$600"},
        {"name": "Partners", "orders": 2, "revenue": "$150"},
    ]
    return dashboard_page(request, "core/components.html", rows=rows)
[% else %]    return render(request, "core/home.html")
[% endif %]

@require_GET
def health(request: HttpRequest) -> JsonResponse:
    """Report that the application process is running."""
    return JsonResponse({"status": "ok", "service": "[[ project_name ]]"})
