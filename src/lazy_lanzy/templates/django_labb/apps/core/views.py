"""Views for the starter home page and health endpoint."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


@require_GET
def home(request: HttpRequest) -> HttpResponse:
    """Render the labb-powered starter home page."""
    return render(request, "core/home.html")


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    """Report that the application process is running."""
    return JsonResponse({"status": "ok", "service": "[[ project_name ]]"})
