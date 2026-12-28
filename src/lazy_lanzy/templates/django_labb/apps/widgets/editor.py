"""Edit shared dashboards using the same page contract as the CLI."""

import json
import os
import stat
from hashlib import sha256
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from apps.accounts.roles import ANALYTICS
from apps.core.navigation import dashboard_page

from .contract import CATALOG, loads, validate
from .renderer import compose, page_path


def destination(name):
    if name in ("overview", "analytics"):
        return reverse("core:home" if name == "overview" else "core:analytics")
    return reverse("core:widget_page", args=[name])


def save(name, version, draft):
    path = page_path(name)
    lock = path.with_suffix(".lock")
    try:
        lock.mkdir()
    except FileExistsError:
        return JsonResponse({"error": "Another save is in progress. Try again."}, status=409)
    temporary = None
    try:
        current = page_path(name).read_bytes()
        if sha256(current).hexdigest() != version:
            return JsonResponse(
                {"error": "This page changed. Reload before saving your edits."}, status=409
            )
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = path.parent / stream.name
            stream.write((json.dumps(draft, indent=2, ensure_ascii=False) + "\n").encode())
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(temporary, path)
        return JsonResponse({"url": destination(name)})
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
        lock.rmdir()


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@csrf_protect
def edit_page(request, name):
    user = request.user
    if settings.DASHBOARD_LAYOUTS == "fixed":
        raise PermissionDenied
    if not user.is_superuser or (name == "analytics" and not user.has_perm(ANALYTICS)):
        raise PermissionDenied
    path = page_path(name)
    writable = os.environ.get("DJANGO_WIDGET_READ_ONLY", "").lower() not in {"1", "true", "yes"}
    writable = writable and os.access(path.parent, os.W_OK) and os.access(path, os.W_OK)
    if request.method == "GET":
        current = path.read_bytes()
        return dashboard_page(
            request,
            "core/editor.html",
            initial=validate(loads(current), settings.CRUD_MODULES),
            revision=sha256(current).hexdigest(),
            catalog=CATALOG,
            modules=list(settings.CRUD_MODULES),
            back=destination(name),
            writable=writable,
        )
    try:
        payload = loads(request.body.decode("utf8"))
        if not isinstance(payload, dict) or payload.get("action") not in ("preview", "save"):
            raise ValueError("Choose preview or save.")
        draft = validate(payload.get("page"), settings.CRUD_MODULES)
        if payload["action"] == "preview":
            context = compose(request, name, page=draft)
            html = render_to_string("core/report.html", dict(context, preview=True), request)
            return JsonResponse({"html": html})
        if not writable:
            return JsonResponse({"error": "Page storage is read-only."}, status=403)
        return save(name, payload.get("revision"), draft)
    except (ValueError, RecursionError, UnicodeError):
        return JsonResponse({"error": "Invalid page. Check titles, sources and sizes."}, status=400)
    except OSError:
        return JsonResponse({"error": "Cannot save. Check page storage permissions."}, status=503)
