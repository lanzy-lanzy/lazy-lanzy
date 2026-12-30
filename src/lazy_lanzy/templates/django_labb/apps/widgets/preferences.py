"""Per-page personal overrides and role defaults, independent of grants."""

import uuid

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from apps.accounts.models import DashboardLayout
from apps.accounts.roles import ANALYTICS, ROLES
from apps.core.access import allows
from apps.core.navigation import dashboard_page

from . import renderer
from .contract import CATALOG, loads, validate
from .editor import destination

ORDER = ("Manager", "Analyst", "Viewer")


def permitted(user):
    return {
        k: v for k, v in settings.CRUD_MODULES.items() if allows(user, k, "view")
    }


def resolve(user, name):
    shared = renderer.definition(name)
    if settings.DASHBOARD_LAYOUTS not in ("personal", "roles"):
        return shared, "Shared", None
    roles = user.groups.filter(name__in=["Dashboard " + r for r in ORDER])
    rows = DashboardLayout.objects.filter(page=name).filter(
        Q(owner=user, scope=f"user-{user.pk}") | Q(owner=None, scope__in=roles.values("name"))
    )
    layouts = {row.scope: row for row in rows}
    personal = f"user-{user.pk}"
    scopes = [personal] if settings.DASHBOARD_LAYOUTS == "personal" else []
    for key in [*scopes, *("Dashboard " + r for r in ORDER)]:
        if key in layouts:
            row = layouts[key]
            return row.layout, "Personal" if key == personal else key, row
    return shared, "Shared", None


def visible_page(page, modules):
    allowed = [w for w in page["widgets"] if w.get("source", {}).get("module") in (None, *modules)]
    return dict(page, widgets=allowed)


def compose(request, name):
    page, source, _ = resolve(request.user, name)
    return dict(
        renderer.compose(request, name, page),
        layout_source=source,
        role_names=ORDER if settings.DASHBOARD_LAYOUTS in ("personal", "roles") else (),
        personal_enabled=settings.DASHBOARD_LAYOUTS == "personal",
        shared_editor=settings.DASHBOARD_LAYOUTS != "fixed",
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@csrf_protect
def preferences(request, name, scope):
    user = request.user
    if name == "analytics" and not user.has_perm(ANALYTICS):
        raise PermissionDenied
    if settings.DASHBOARD_LAYOUTS not in ("personal", "roles"):
        raise PermissionDenied
    if scope == "personal":
        if settings.DASHBOARD_LAYOUTS != "personal":
            raise PermissionDenied
        page, source, row = resolve(user, name)
        if source != "Personal":
            row = None
        key, owner, title = f"user-{user.pk}", user, "My layout"
    elif scope in ROLES:
        if not user.is_superuser:
            raise PermissionDenied
        key, owner, title = "Dashboard " + scope, None, scope + " default"
        page = renderer.definition(name)
        row = DashboardLayout.objects.filter(page=name, scope=key, owner=None).first()
        if row:
            page = row.layout
    else:
        raise Http404
    modules = permitted(user)
    if request.method == "GET":
        return dashboard_page(
            request,
            "core/editor.html",
            initial=visible_page(page, modules),
            revision=str(row.revision) if row else "new",
            catalog=CATALOG,
            modules=list(modules),
            back=destination(name),
            writable=True,
            scope_title=title,
            personal=owner is not None,
            can_reset=row is not None,
        )
    try:
        payload = loads(request.body.decode())
        if not isinstance(payload, dict) or payload.get("action") not in (
            "preview",
            "save",
            "reset",
        ):
            raise ValueError
        action = payload["action"]
        if action != "reset":
            draft = validate(payload.get("page"), modules)
            if action == "preview":
                context = renderer.compose(request, name, draft)
                html = render_to_string("core/report.html", dict(context, preview=True), request)
                return JsonResponse({"html": html})
        revision = payload.get("revision")
        match = DashboardLayout.objects.filter(scope=key, owner=owner, page=name)
        with transaction.atomic():
            if action == "save" and revision == "new":
                match.create(scope=key, owner=owner, page=name, layout=draft)
            else:
                if not row or revision != str(row.revision):
                    raise IntegrityError
                match = match.filter(revision=row.revision)
                if action == "reset":
                    changed = match.delete()[0]
                else:
                    changed = match.update(layout=draft, revision=uuid.uuid4())
                if not changed:
                    raise IntegrityError
        return JsonResponse({"url": destination(name)})
    except IntegrityError:
        return JsonResponse({"error": "Layout changed. Reload before saving."}, status=409)
    except (ValueError, RecursionError):
        return JsonResponse({"error": "Invalid layout or unavailable module."}, status=400)
