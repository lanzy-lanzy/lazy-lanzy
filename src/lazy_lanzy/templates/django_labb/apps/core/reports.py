"""Current records only. Removed rows and prior edits have no event history."""

from datetime import date, timedelta

from django.apps import apps
from django.conf import settings
from django.db.models import Count, Max, Q
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone

from apps.core.access import allows

from .navigation import module_icon
from .tables import day, visible


def report(request, analytics=False, *, module=None, limit=5, recent_rows=True, trend=True):
    today = timezone.localdate()
    filters = request.GET if analytics else {}
    end = min(day(filters.get("end")) or today, today)
    first = date.fromordinal(max(1, end.toordinal() - 365))
    default = date.fromordinal(max(1, end.toordinal() - 29))
    start = max(first, min(day(filters.get("start")) or default, end))
    interval = (end - start).days + 1
    width = (interval + 9) // 10
    bars = [{"day": start + timedelta(days=i), "count": 0} for i in range(0, interval, width)]
    query = request.GET.get("q", "").strip() if analytics else ""
    rows, recent = [], []
    for key, name in settings.CRUD_MODULES.items():
        if module and key != module:
            continue
        if not allows(request.user, key, "view"):
            continue
        label = key.replace("_", " ").title()
        if query.casefold() not in label.casefold():
            continue
        model = apps.get_model(key, name)
        fields = {f.name for f in model._meta.fields}
        qs = visible(request.user, model)
        stats = {"total": Count("pk")}
        active = getattr(getattr(model, "table_config", None), "ACTIVE_FIELD", "active")
        if active and active in fields:
            stats["active"] = Count("pk", filter=Q(**{active: True}))
        if "updated_at" in fields:
            stats["latest"] = Max("updated_at")
            if recent_rows:
                for obj in qs.order_by("-updated_at", "-pk")[:limit]:
                    recent.append(
                        (obj.updated_at, label, str(obj), reverse(f"{key}:detail", args=[obj.pk]))
                    )
        row = qs.aggregate(**stats)
        row.update(label=label, url=reverse(f"{key}:list"), icon=module_icon(key, len(rows)))
        if allows(request.user, key, "add"):
            row["create"] = reverse(f"{key}:create")
            row["singular"] = model._meta.verbose_name
        if "active" in row:
            row["inactive"] = row["total"] - row["active"]
        if trend and "created_at" in fields:
            row["created"] = 0
            daily = (
                qs.annotate(day=TruncDate("created_at"))
                .filter(day__range=(start, end))
                .values("day")
                .annotate(n=Count("pk"))
                .order_by()
            )
            for item in daily:
                bars[(item["day"] - start).days // width]["count"] += item["n"]
                row["created"] += item["n"]
        rows.append(row)
    peak = max(b["count"] for b in bars) or 1
    for bar in bars:
        bar["height"] = round(bar["count"] * 100 / peak)
    total = sum(r["total"] for r in rows)
    created = sum(r.get("created", 0) for r in rows)
    for row in rows:
        row["share"] = round(100 * row["total"] / (total or 1))
    return dict(
        rows=rows,
        module_count=len(rows),
        intervals=sum(bool(bar["count"]) for bar in bars),
        populated=sum(bool(r["total"]) for r in rows),
        total=total,
        created=created,
        bars=bars,
        query=query,
        width=width,
        recent=sorted(recent, reverse=True)[:limit],
        start=start,
        end=end,
        status_modules=sum("active" in r for r in rows),
        active=sum(r.get("active", 0) for r in rows),
    )
