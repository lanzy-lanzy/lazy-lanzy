"""Shared list state, permission-scoped data and signed selection snapshots."""

import csv
import hashlib
import json
from datetime import date
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import MANAGE, member_access

from .access import allows, visible
from .navigation import dashboard_page, modal_or_redirect

FILTERS = ("q", "status", "start", "end")
PARAMS = (*FILTERS, "sort", "size", "page")
SIZES = (10, 15, 25, 50, 100)
LIMIT = 5000


def state(request, extra=(), **changes):
    values = {k: request.GET.get(k) for k in (*PARAMS, *extra)}
    values.update(changes)
    return urlencode({k: v for k, v in values.items() if v})


def day(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


def fingerprint(obj, users):
    if users:
        data = [
            obj.username,
            obj.email,
            obj.first_name,
            obj.last_name,
            str(obj.date_joined),
            obj.is_active,
            obj.is_superuser,
            obj.is_staff,
            sorted(p.pk for p in obj.user_permissions.all()),
            sorted(
                (g.pk, g.name, sorted(p.pk for p in g.permissions.all())) for g in obj.groups.all()
            ),
        ]
    else:
        data = [str(getattr(obj, f.attname)) for f in obj._meta.concrete_fields]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


class Table:
    def __init__(self, request, model, *, users=False, fields=()):
        self.request = request
        self.users = users
        self.model = model
        self.key = model._meta.app_label
        self.fields = fields
        self.base = reverse("core:users" if users else f"{self.key}:list")
        self.config = getattr(model, "table_config", None)
        self.custom = bool(self.config and not self.config.STANDARD)
        self.controls = []
        self.conditions = {}
        if self.custom:
            self.configure_filters()
        self.extra = [item[0] for item in self.controls]
        self.filter_count = (
            len(self.conditions)
            if self.custom
            else int(request.GET.get("status") in ("active", "inactive"))
            + sum(day(request.GET.get(key)) is not None for key in ("start", "end"))
        )
        self.params = state(request, self.extra)
        self.back = self.base + ("?" + self.params if self.params else "")
        self.scope = urlencode({k: request.GET.get(k, "") for k in (*FILTERS, *self.extra)})
        self.salt = f"{request.session.session_key}:{request.user.pk}:{self.key}:{self.scope}"
        self.salt += ":" + request.GET.get("widget", "")
        self.storage = hashlib.sha256(self.salt.encode()).hexdigest()
        self.active = "is_active" if users else "active"
        self.name = "username" if users else "name"
        self.date = "date_joined" if users else "updated_at"
        self.query = request.GET.get("q", "").strip()
        self.status = request.GET.get("status", "")
        self.search = ("name", "description")
        self.sortable = (self.name, self.active, self.date)
        if self.config:
            self.numeric = {
                key
                for key in self.config.COLUMNS
                if model._meta.get_field(key).get_internal_type()
                in {
                    "DecimalField",
                    "IntegerField",
                    "FloatField",
                    "PositiveIntegerField",
                    "BigIntegerField",
                }
            }
            self.active = self.config.ACTIVE_FIELD
            self.name = self.config.DISPLAY
            self.search = self.config.SEARCH
            self.sortable = self.config.SORT
        fallback = self.sortable[0] if self.sortable else "pk"
        self.sort = request.GET.get("sort", fallback)
        if self.sort.removeprefix("-") not in self.sortable:
            self.sort = fallback
        self.size = next((s for s in SIZES if str(s) == request.GET.get("size")), 15)
        if request.GET.get("widget") and request.GET.get("size", "").isdecimal():
            size = request.GET["size"]
            if len(size) <= 2 and 1 <= int(size) <= 50:
                self.size = int(size)
        self.actions = {}
        for action in ("change", "delete", "export"):
            self.actions[action] = (
                action == "change" and request.user.has_perm(MANAGE)
                if users
                else allows(request.user, self.key, action)
            )

        self.can_add = not users and allows(request.user, self.key, "add")
        self.can_edit = self.actions["change"]
        if not self.active:
            self.actions["change"] = False
        if not fields:
            self.actions["export"] = False

    def label(self, key):
        label = str(self.model._meta.get_field(key).verbose_name)
        return label[:1].upper() + label[1:]

    def configure_filters(self):
        for name in self.config.FILTERS:
            field = self.model._meta.get_field(name)
            label = self.label(name)
            key = "filter_" + name
            if field.get_internal_type() == "DateField":
                for suffix, lookup in (("from", "gte"), ("to", "lte")):
                    param = f"{key}_{suffix}"
                    value = self.request.GET.get(param, "")
                    self.controls.append((param, f"{label} {suffix}", value, ()))
                    if parsed := day(value):
                        self.conditions[f"{name}__{lookup}"] = parsed
            else:
                value = self.request.GET.get(key, "")
                choices = field.choices or (("1", "Yes"), ("0", "No"))
                self.controls.append((key, label, value, choices))
                if value in dict(choices):
                    self.conditions[name] = value if field.choices else value == "1"

    def queryset(self):
        if self.users:
            qs = visible(self.request.user, self.model).prefetch_related(
                "groups__permissions__content_type", "user_permissions"
            )
            if self.query:
                qs = qs.filter(Q(username__icontains=self.query) | Q(email__icontains=self.query))
        else:
            qs = visible(self.request.user, self.model)
            if self.query and self.search:
                search = Q()
                for key in self.search:
                    search |= Q(**{f"{key}__icontains": self.query})
                qs = qs.filter(search)
            if self.custom:
                return qs.filter(**self.conditions).order_by(self.sort, "pk")
        if self.status in ("active", "inactive"):
            qs = qs.filter(**{self.active: self.status == "active"})
        for key, op in (("start", "gte"), ("end", "lte")):
            value = day(self.request.GET.get(key))
            if value:
                qs = qs.filter(**{f"{self.date}__date__{op}": value})
        return qs.order_by(self.sort, "pk")

    def eligible(self, obj):
        if not self.users:
            return True
        role, choices = member_access(self.request.user, obj)
        return bool(choices) and role != "Manager"

    def token(self, obj):
        return signing.dumps([obj.pk, fingerprint(obj, self.users)], salt=self.salt)

    def context(self):
        page = Paginator(self.queryset(), self.size).get_page(self.request.GET.get("page"))
        rows = []
        for obj in page:
            role, choices = member_access(self.request.user, obj) if self.users else ("", ())
            eligible = not self.users or (choices and role != "Manager")
            token = self.token(obj) if eligible else ""
            if self.custom:
                obj.table_cells = [(k, self.label(k), getattr(obj, k)) for k in self.config.COLUMNS]
            rows.append((obj, role, choices, token))
        headings = [
            (self.name, "Member" if self.users else "Name"),
            (self.active, "Status"),
            (self.date, "Joined" if self.users else "Updated"),
        ]
        sort_options = headings
        if self.custom:
            headings = [(key, self.label(key)) for key in self.config.COLUMNS]
            sort_options = [(key, self.label(key)) for key in self.sortable]
        columns = [
            (
                k,
                label,
                state(self.request, self.extra, sort="-" + k if self.sort == k else k, page=1)
                if k in self.sortable
                else "",
            )
            for k, label in headings
        ]
        pages = [
            (n, state(self.request, self.extra, page=n) if isinstance(n, int) else "")
            for n in page.paginator.get_elided_page_range(page.number, on_each_side=1)
        ]
        return dict(
            table=self,
            rows=rows,
            page=page,
            pages=pages,
            columns=columns,
            sort_options=sort_options,
            sizes=SIZES,
            query=self.query,
            status=self.status,
            params=self.params,
        )

    def selection(self):
        tokens = {}
        protected = 0
        for i, obj in enumerate(self.queryset().iterator(chunk_size=250)):
            if i >= LIMIT:
                return JsonResponse(
                    {"error": "Over 5,000 matches. Narrow your filters."}, status=400
                )
            if self.eligible(obj):
                tokens[str(obj.pk)] = self.token(obj)
            else:
                protected += 1
        return JsonResponse({"tokens": tokens, "protected": protected})

    def conflict(self):
        messages.error(self.request, "Selection changed or expired. Nothing applied. Review again.")
        return redirect(self.back)

    @transaction.atomic
    def submit(self):
        post = self.request.POST
        action = post.get("action")
        actor = (
            get_user_model()
            .objects.select_for_update()
            .filter(pk=self.request.user.pk, is_active=True)
            .first()
        )
        if not actor or not (actor.has_perm(MANAGE) if self.users else allows(actor, self.key)):
            raise PermissionDenied
        self.request.user = actor
        if action == "select":
            if not any(self.actions.values()):
                raise PermissionDenied
            return self.selection()
        grant = "change" if action in ("activate", "deactivate") else action
        if not self.actions.get(grant) or action == "change":
            raise PermissionDenied
        if not self.users and not allows(actor, self.key, grant):
            raise PermissionDenied
        if action == "export" and post.get("range") in ("page", "filtered"):
            rows = self.queryset()
            if post["range"] == "page":
                rows = Paginator(rows, self.size).get_page(self.request.GET.get("page"))
            return self.export(rows)
        try:
            if post.get("confirm"):
                confirmed, expected = signing.loads(
                    post["confirm"], salt=self.salt + ":confirm", max_age=600
                )
                if confirmed != action:
                    raise PermissionDenied
            else:
                tokens = (
                    json.loads(post["selection"]) if post.get("selection") else post.getlist("pick")
                )
                if not isinstance(tokens, list) or not 0 < len(tokens) <= LIMIT:
                    return self.conflict()
                expected = [signing.loads(value, salt=self.salt, max_age=1800) for value in tokens]
        except (signing.BadSignature, TypeError, ValueError, AttributeError):
            return self.conflict()
        versions = dict(expected)
        if not versions or len(versions) != len(expected):
            return self.conflict()
        rows = list(self.queryset().filter(pk__in=versions).select_for_update())
        if len(rows) != len(versions) or any(
            not self.eligible(obj) or fingerprint(obj, self.users) != versions[obj.pk]
            for obj in rows
        ):
            return dashboard_page(
                self.request,
                "core/confirm.html",
                table=self,
                stale=True,
                originals=[obj for obj in rows if self.eligible(obj)],
            )
        if action == "export":
            return self.export(rows)
        if not post.get("confirm"):
            token = signing.dumps([action, expected], salt=self.salt + ":confirm", compress=True)
            return dashboard_page(
                self.request,
                "core/confirm.html",
                table=self,
                action=action,
                count=len(rows),
                originals=rows,
                token=token,
            )
        if action == "delete":
            visible(actor, self.model).filter(pk__in=versions).delete()
        else:
            changes = {self.active: action == "activate"}
            if not self.users:
                changes["updated_at"] = timezone.now()
            visible(actor, self.model).filter(pk__in=versions).update(**changes)
        messages.success(self.request, f"{action.title()} completed for {len(rows)} records.")
        return modal_or_redirect(self.request, self.back)

    def export(self, rows):
        columns = self.request.POST.getlist("fields")
        if not columns or not set(columns).issubset(self.fields):
            raise PermissionDenied
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{self.key}.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(columns)
        for obj in rows:
            values = []
            for name in columns:
                raw = getattr(obj, name)
                value = "" if raw is None else str(raw)
                if value.lstrip().startswith(("=", "+", "-", "@")):
                    value = "'" + value
                values.append(value)
            writer.writerow(values)
        return response
