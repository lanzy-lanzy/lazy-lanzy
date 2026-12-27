"""Permission-checked directory and narrowly scoped membership updates."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.core.navigation import dashboard_page

from .roles import MANAGE, member_access, role_group


@never_cache
@login_required
@permission_required(MANAGE, raise_exception=True)
@require_GET
def users(request):
    query = request.GET.get("q", "").strip()
    members = get_user_model().objects.order_by("username").prefetch_related(
        "groups__permissions__content_type", "user_permissions"
    )
    if query:
        members = members.filter(Q(username__icontains=query) | Q(email__icontains=query))
    page = Paginator(members, 20).get_page(request.GET.get("page"))
    rows = [(member, *member_access(request.user, member)) for member in page]
    return dashboard_page(request, "accounts/users.html", rows=rows, page=page, query=query)


@never_cache
@login_required
@permission_required(MANAGE, raise_exception=True)
@require_POST
@transaction.atomic
def update_user(request, pk):
    member = get_object_or_404(get_user_model().objects.select_for_update(), pk=pk)
    _, choices = member_access(request.user, member)
    if not choices:
        raise PermissionDenied
    action = request.POST.get("action")
    if action == "role":
        role = request.POST.get("role")
        if role not in choices:
            raise PermissionDenied
        member.groups.set([role_group(role)])
        messages.success(request, f"{member.username} now has the {role} role.")
    elif action in ("activate", "deactivate"):
        member.is_active = action == "activate"
        member.save(update_fields=["is_active"])
        messages.success(request, f"Account {member.username} {action}d.")
    else:
        raise PermissionDenied
    filters = urlencode({k: request.GET[k] for k in ("q", "page") if request.GET.get(k)})
    url = reverse("core:users")
    return redirect(f"{url}?{filters}" if filters else url)
