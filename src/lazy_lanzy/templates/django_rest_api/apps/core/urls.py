"""URL routes for core endpoints."""

from __future__ import annotations

from django.urls import path

from apps.core import views

app_name = "core"

urlpatterns = [
    path("", views.index, name="index"),
    path("health/", views.health, name="health"),
]
