"""Navigation metadata shared by the dashboard views."""

import re

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.accounts.roles import ANALYTICS, MANAGE
from apps.core.access import allows
from apps.widgets.contract import SLUG

# Override individual keys with DASHBOARD_MODULE_ICONS in Django settings.
MODULE_ICONS = ("folder", "layers", "receipt", "bag", "grid", "book", "calendar", "tag")


def module_icon(key, position):
    configured = getattr(settings, "DASHBOARD_MODULE_ICONS", {}).get(key)
    if configured in MODULE_ICONS:
        return configured
    if position < len(MODULE_ICONS):
        return MODULE_ICONS[position]
    return f"module-{position + 1}"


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
        ],
    },
    {
        "label": "System",
        "bottom": True,
        "items": [
            {"label": "Users", "icon": "people", "url_name": "core:users", "permission": MANAGE},
            {"label": "Settings", "icon": "settings", "url_name": "core:settings"},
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


def modal_or_redirect(request, to, *args, **kwargs):
    """Use only after a successful, authorized write."""
    if request.headers.get("X-Up-Mode") == "modal":
        return HttpResponse(status=204, headers={"X-Up-Accept-Layer": "null"})
    return redirect(to, *args, **kwargs)


def match_priority(item, match):
    if item["url_name"] == match.view_name:
        return 3
    if "view_names" in item:
        return 2 if match.view_name in item["view_names"] else 0
    return int(bool(item.get("namespace")) and item["namespace"] == match.namespace)


def dashboard_page(request, template, **context):
    navigation = []
    match = request.resolver_match
    pages = sorted((settings.BASE_DIR / "config/pages").glob("*.json"))
    extras = [
        {
            "label": f.stem.replace("-", " ").title(),
            "icon": "grid",
            "url_name": "core:widget_page",
            "slug": f.stem,
        }
        for f in pages
        if f.stem not in ("overview", "analytics")
        and not f.is_symlink()
        and re.fullmatch(SLUG, f.stem)
    ]
    section = "Components" if match.view_name == "core:components" else "Dashboard"
    active, best = None, 0
    for group in SIDEBAR_NAVIGATION:
        items = []
        for item in [*group["items"], *(extras if group.get("label") == "Workspace" else [])]:
            if item.get("staff") and not request.user.is_staff:
                continue
            if item.get("namespace") in settings.CRUD_MODULES:
                if not allows(request.user, item["namespace"]):
                    continue
            elif "permission" in item and not request.user.has_perm(item["permission"]):
                continue
            slug = item.get("slug")
            url = reverse(item["url_name"], args=[slug] if slug else None)
            link = {**item, "url": url, "active": False}
            key = item.get("namespace")
            if key in settings.CRUD_MODULES:
                link["icon"] = module_icon(key, len(items))
                model = settings.CRUD_MODULES[key]
                if allows(request.user, key, "add"):
                    link["create"] = reverse(f"{key}:create")
                    link["action"] = "Add " + re.sub(r"(?<!^)(?=[A-Z])", " ", model).lower()
            priority = (
                match_priority(item, match) if not slug or slug == match.kwargs.get("name") else 0
            )
            if priority > best:
                active, best = link, priority
            items.append(link)
        if items:
            navigation.append({**group, "items": items})
    if active:
        active["active"] = True
        section = active["label"]
    actions = [i for g in navigation for i in g["items"] if i.get("create")]
    return render(
        request,
        template,
        {
            "navigation": navigation,
            "first_action": actions[0] if actions else None,
            "create_actions": actions,
            "section": section,
            "active_url": active["url"] if active else "",
            "in_modal": request.headers.get("X-Up-Mode") == "modal",
            **context,
        },
    )
