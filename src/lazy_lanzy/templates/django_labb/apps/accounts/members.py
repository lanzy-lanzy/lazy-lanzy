"""Permission-checked directory and narrowly scoped membership updates."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.access import visible
from apps.core.navigation import dashboard_page, modal_or_redirect
from apps.core.tables import Table

from .roles import MANAGE, member_access, role_group


@never_cache
@login_required
@permission_required(MANAGE, raise_exception=True)
@require_http_methods(["GET", "POST"])
def users(request):
    table = Table(request, get_user_model(), users=True)
    if request.method == "POST":
        return table.submit()
    return dashboard_page(request, "accounts/users.html", **table.context())


@never_cache
@login_required
@permission_required(MANAGE, raise_exception=True)
@require_POST
@transaction.atomic
def update_user(request, pk):
    model = get_user_model()
    actor = get_object_or_404(model.objects.select_for_update(), pk=request.user.pk)
    if not actor.has_perm(MANAGE):
        raise PermissionDenied
    request.user = actor
    member = get_object_or_404(visible(actor, model).select_for_update(), pk=pk)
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
    filters = urlencode(
        {
            k: request.GET[k]
            for k in ("q", "page", "start", "end", "sort", "size", "status")
            if request.GET.get(k)
        }
    )
    url = reverse("core:users")
    return modal_or_redirect(request, f"{url}?{filters}" if filters else url)
