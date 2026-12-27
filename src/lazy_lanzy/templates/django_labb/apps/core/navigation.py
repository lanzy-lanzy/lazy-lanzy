"""Navigation metadata shared by the dashboard views."""

from django.conf import settings
from django.shortcuts import render
from django.urls import reverse

from apps.accounts.roles import ANALYTICS, MANAGE

SIDEBAR_NAVIGATION = [
    {
        "label": "Main",
        "items": [
            {"label": "Overview", "icon": "home", "url_name": "core:home"},
            {
                "label": "Analytics",
                "icon": "chart",
                "url_name": "core:analytics",
                "permission": ANALYTICS,
            },
            {"label": "Settings", "icon": "settings", "url_name": "core:settings"},
        ],
    },
    {
        "label": "System",
        "items": [
            {"label": "Users", "icon": "people", "url_name": "core:users", "permission": MANAGE},
            {"label": "Health", "icon": "pulse", "url_name": "core:health", "full_page": True},
            {
                "label": "Django Admin",
                "icon": "lock",
                "url_name": "admin:index",
                "staff": True,
                "full_page": True,
            },
        ],
    },
]


SIDEBAR_NAVIGATION.insert(
    1,
    {
        "label": "Workspace",
        "items": [
            {
                "label": key.replace("_", " ").title(),
                "icon": "grid",
                "url_name": f"{key}:list",
                "namespace": key,
                "permission": f"{key}.view_{model.lower()}",
            }
            for key, model in settings.CRUD_MODULES.items()
        ],
    },
)

if getattr(settings, "DASHBOARD_SHOWCASE", False):
    SIDEBAR_NAVIGATION[0]["items"].append(
        {"label": "Components", "icon": "grid", "url_name": "core:components"}
    )


def dashboard_page(request, template, **context):
    navigation = []
    section = "Dashboard"
    for group in SIDEBAR_NAVIGATION:
        items = []
        for item in group["items"]:
            if item.get("staff") and not request.user.is_staff:
                continue
            if "permission" in item and not request.user.has_perm(item["permission"]):
                continue
            match = request.resolver_match
            active = item["url_name"] == match.view_name or item.get("namespace") == match.namespace
            if active:
                section = item["label"]
            items.append({**item, "url": reverse(item["url_name"]), "active": active})
        if items:
            navigation.append({**group, "items": items})
    return render(request, template, {"navigation": navigation, "section": section, **context})
