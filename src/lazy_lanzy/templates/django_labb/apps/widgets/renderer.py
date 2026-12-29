"""Compose local JSON pages. Only registered modules and named actions are queried."""

import logging
import re
from copy import copy
from functools import cache
from importlib import import_module
from urllib.parse import parse_qsl

from django.apps import apps
from django.conf import settings
from django.http import Http404, QueryDict
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe

from apps.core.reports import report
from apps.core.tables import Table, visible

from .contract import SLUG, loads, spans, validate

logger = logging.getLogger(__name__)


def page_path(name):
    if not re.fullmatch(SLUG, name):
        raise Http404
    path = settings.BASE_DIR / "config" / "pages" / f"{name}.json"
    if not path.is_file() or path.resolve() != path:
        raise Http404
    return path


def definition(name):
    path = page_path(name)
    return validate(loads(path.read_text(encoding="utf8")), settings.CRUD_MODULES)


def records(request, key, model, prefix, limit):
    """Route writes to the registered CRUD view. Isolate each table's URL and form."""
    local = copy(request)
    local.GET = QueryDict(mutable=True)
    other = request.GET.copy()
    for k in list(other):
        if k.startswith(prefix):
            local.GET[k[len(prefix) :]] = other.pop(k)[-1]
    local.GET["widget"] = prefix
    fields = import_module(f"apps.{key}.views").EXPORT_FIELDS
    table = Table(local, model, fields=fields)
    if limit:
        table.size = min(limit, table.size) if "size" in local.GET else limit
        local.GET["size"] = str(table.size)
    context = table.context()

    def url(params):
        query = other.copy()
        for k, v in parse_qsl(params):
            query[prefix + k] = v
        return query.urlencode()

    context.update(
        sizes=sorted({table.size, *(s for s in context["sizes"] if not limit or s <= limit)}),
        columns=[
            (key, label, url(link) if link else "") for key, label, link in context["columns"]
        ],
        pages=[(n, url(link) if link else "") for n, link in context["pages"]],
        prefix=prefix,
        preserved=list(other.items()),
        clear="?" + other.urlencode(),
        batch_url=table.base + "?" + local.GET.urlencode(),
        request=local,
        singular=model._meta.verbose_name,
        can_add=request.user.has_perm(f"{key}.add_{model._meta.model_name}"),
    )
    return context


def compose(request, name, page=None):
    if page is None:
        page = definition(name)
    analytics = name == "analytics"
    modules = settings.CRUD_MODULES
    allowed = {k: v for k, v in modules.items() if request.user.has_perm(f"{k}.view_{v.lower()}")}

    @cache
    def metrics(key, limit, recent, trend):
        return report(request, analytics, module=key, limit=limit, recent_rows=recent, trend=trend)

    @cache
    def count(key):
        return visible(request.user, apps.get_model(key, allowed[key])).count()

    blocks = []
    failed = False
    summary = {"rows": [], "total": 0, "created": 0, "bars": []}
    groups = {}
    limits = {}
    for widget in page["widgets"]:
        source = widget.get("source", {})
        key = source.get("module")
        if key and key not in allowed:
            continue
        group = groups.setdefault(key, set())
        group.add(widget["type"])
        if widget["type"] == "recent-records":
            limits[key] = max(limits.get(key, 0), source.get("limit", 5))

    def actions(widget, key):
        links = []
        for k, model in allowed.items():
            if key and k != key:
                continue
            links.append((reverse(f"{k}:list"), k.replace("_", " ").title(), False))
            if request.user.has_perm(f"{k}.add_{model.lower()}"):
                links.append((reverse(f"{k}:create"), f"Add {model}", True))
        return {"links": links} if links else None

    def aggregate(widget, key):
        group = groups[key]
        recent = "recent-records" in group
        trend = bool(group & {"stat-group", "bar-chart", "data-table"})
        data = metrics(key, limits.get(key, 5), recent, trend)
        if not key:
            summary.update(data)
        limit = widget.get("source", {}).get("limit", 5)
        return {**data, "recent": data["recent"][:limit]}

    def table(widget, key):
        if not key:
            return aggregate(widget, key)
        model = apps.get_model(key, allowed[key])
        prefix = f"{name}__{widget['id']}__"
        return records(request, key, model, prefix, widget["source"].get("limit"))

    def metric(widget, key):
        group = groups[key]
        if not analytics and (
            group & {"stat-group", "bar-chart", "recent-records"}
            or (not key and "data-table" in group)
        ):
            return {"value": aggregate(widget, key)["total"]}
        return {"value": count(key) if key else sum(count(k) for k in allowed)}

    def static(widget, key):
        return {}

    # Trusted providers only. JSON cannot specify Python or template paths.
    providers = {
        "heading": static,
        "text": static,
        "quick-actions": actions,
        "data-table": table,
        "stat-card": metric,
        "stat-group": aggregate,
        "bar-chart": aggregate,
        "recent-records": aggregate,
    }
    for widget in page["widgets"]:
        key = widget.get("source", {}).get("module")
        if key and key not in allowed:
            continue
        kind = widget["type"]
        wid = widget["id"]
        try:
            ctx = providers[kind](widget, key)
            if ctx is None:
                continue
            ctx.update(widget=widget, kind=kind, title=widget["title"], overview=name == "overview")
            html = render_to_string("core/widget.html", ctx, request=request)
        except Exception:
            failed = True
            logger.exception("Widget failed on %s/%s", name, wid)
            html = mark_safe('<p role="status">This widget is temporarily unavailable.</p>')
        blocks.append((wid, *spans(widget["span"]), html))
    return dict(
        **summary,
        analysis_empty=(
            analytics and not failed and "module_count" in summary and not summary["total"]
            and {b[0] for b in blocks} == {"summary", "creation", "distribution", "modules"}
            and all(w["type"] in ("stat-group", "data-table", "bar-chart")
                    and not w.get("source", {}).get("module") for w in page["widgets"])
        ),
        onboarding=(
            name == "overview" and not failed and "module_count" in summary
            and not summary["total"]
            and {"summary", "recent", "modules"} == {b[0] for b in blocks}
            and all(w["type"] in ("stat-group", "data-table", "recent-records")
                    and not w.get("source", {}).get("module") for w in page["widgets"])
        ),
        widgets=blocks,
        page_title=page["title"],
        gap=page["layout"]["gap"],
        blank=not page["widgets"],
        page_name=name,
    )
