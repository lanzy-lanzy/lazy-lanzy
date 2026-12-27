"""URL routes for the portfolio application."""

from __future__ import annotations

from django.urls import path

from apps.portfolio import views

app_name = "portfolio"

urlpatterns = [
    path("", views.home, name="home"),
    path("projects/", views.projects, name="projects"),
    path("projects/<slug:slug>/", views.project_detail, name="project_detail"),
    path("writing/", views.writing, name="writing"),
    path("writing/<slug:slug>/", views.article_detail, name="article_detail"),
    path("contact/", views.contact, name="contact"),
    path("health/", views.health, name="health"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap"),
]
