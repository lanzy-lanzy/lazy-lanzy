"""Versioned API router and OpenAPI 3 documentation routes."""

from __future__ import annotations

from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.routers import DefaultRouter

from apps.items.views import ItemViewSet

app_name = "api"

v1_router = DefaultRouter()
v1_router.register("items", ItemViewSet, basename="item")

urlpatterns = [
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api:schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="api:schema"), name="redoc"),
    path("v1/auth/", include("apps.accounts.urls")),
    path("v1/", include(v1_router.urls)),
]
