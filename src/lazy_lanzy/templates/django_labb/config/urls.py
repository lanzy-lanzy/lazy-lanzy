"""Root URL configuration for [[ project_title ]]."""

from django.conf import settings
from django.contrib import admin
[% if standalone_auth %]from django.contrib.auth.views import LoginView, LogoutView
[% endif %]from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
[% if standalone_auth %]    path("login/", LoginView.as_view(next_page="core:home"), name="login"),
    path("logout/", LogoutView.as_view(next_page="core:home"), name="logout"),
[% endif %][% if dashboard %]    path("", include("apps.accounts.urls")),
[% endif %]    path("", include("apps.core.urls")),
]

[% if dashboard %]prefix = "dashboard/" if settings.PUBLIC_LANDING else ""
for key in settings.CRUD_MODULES:
    urlpatterns.append(path(f"{prefix}{key}/", include(f"apps.{key}.urls")))

[% endif %]if settings.DEBUG and "django_browser_reload" in settings.INSTALLED_APPS:
    urlpatterns += [
        path("__reload__/", include("django_browser_reload.urls")),
    ]
