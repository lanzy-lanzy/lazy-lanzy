"""Root index and health check endpoints for [[ project_title ]]."""

from __future__ import annotations

from django.db import connection
from django.http import HttpRequest, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET


@require_GET
def index(request: HttpRequest) -> JsonResponse:
    return JsonResponse(
        {
            "name": "[[ project_title ]]",
            "template": "django-rest-api",
            "endpoints": {
                "health": request.build_absolute_uri(reverse("core:health")),
                "docs_swagger": request.build_absolute_uri(reverse("api:swagger-ui")),
                "docs_redoc": request.build_absolute_uri(reverse("api:redoc")),
                "openapi_schema": request.build_absolute_uri(reverse("api:schema")),
                "items": request.build_absolute_uri("/api/v1/items/"),
            },
        }
    )


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False
    status_code = 200 if db_ok else 503
    return JsonResponse(
        {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "error"},
        status=status_code,
    )
