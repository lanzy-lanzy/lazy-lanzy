"""Core routes. Named dashboard links follow the public landing setting."""

[% if dashboard %]from django.conf import settings
[% endif %]from django.urls import path
[% if dashboard %]from django.views.generic import RedirectView, TemplateView

from apps.accounts import members
from apps.widgets.editor import edit_page
from apps.widgets.preferences import preferences
[% endif %]
from . import views

app_name = "core"

[% if dashboard %]prefix = "dashboard/" if settings.PUBLIC_LANDING else ""
urlpatterns = [
    path(prefix + "pages/<slug:name>/layout/<slug:scope>/", preferences, name="preferences"),
    path(prefix + "pages/<slug:name>/edit/", edit_page, name="edit_page"),
    path(prefix + "pages/<slug:name>/", views.widget_page, name="widget_page"),
    path(prefix, views.home, name="home"),
    path(prefix + "analytics/", views.analytics, name="analytics"),
    path(prefix + "users/", members.users, name="users"),
    path(prefix + "users/<int:pk>/", members.update_user, name="update_user"),
    path(prefix + "settings/", views.settings_view, name="settings"),
    path("health/", views.health, name="health"),
]

if settings.PUBLIC_LANDING:
    urlpatterns.append(
        path("", TemplateView.as_view(template_name="core/landing.html"), name="landing")
    )
    for name in ("analytics", "settings", "users"):
        urlpatterns.append(
            path(f"{name}/", RedirectView.as_view(pattern_name=f"core:{name}", query_string=True))
        )

if (
    getattr(settings, "DASHBOARD_SHOWCASE", False)
    and settings.SETTINGS_MODULE == "config.settings.development"
):
    urlpatterns.append(path("components/", views.components, name="components"))
[% else %]urlpatterns = [
    path("", views.home, name="home"),
    path("health/", views.health, name="health"),
]
[% endif %]