"""Dashboard access uses Django permissions. Group names only define presets."""

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied

ANALYTICS = "auth.view_dashboard_analytics"
MANAGE = "auth.manage_dashboard_users"
ROLES = {"Viewer": set(), "Analyst": {ANALYTICS}, "Manager": {ANALYTICS, MANAGE}}


def role_group(role):
    if role not in ROLES:
        raise PermissionDenied
    group = Group.objects.filter(name=f"Dashboard {role}").first()
    if group is None:
        raise PermissionDenied
    grants = group.permissions.values_list("content_type__app_label", "codename")
    if {f"{app}.{code}" for app, code in grants} != ROLES[role]:
        # Never enroll users into a preset with unexpected privileges.
        raise PermissionDenied
    return group


def member_access(actor, member):
    groups = list(member.groups.all())
    role = groups[0].name.removeprefix("Dashboard ") if len(groups) == 1 else ""
    if role not in ROLES or groups[0].name != f"Dashboard {role}":
        role = "Custom" if groups else "Unassigned"
    if member.is_superuser:
        role = "Superuser"
    elif member.is_staff:
        role = "Staff"
    if actor.pk == member.pk or member.is_staff or member.is_superuser:
        return role, ()
    if role == "Custom" or member.user_permissions.all():
        return "Custom", ()
    if role in ROLES:
        grants = {
            f"{p.content_type.app_label}.{p.codename}" for p in groups[0].permissions.all()
        }
        if grants != ROLES[role]:
            return "Custom", ()
    if actor.is_superuser:
        return role, tuple(ROLES)
    return role, () if role == "Manager" else ("Viewer", "Analyst")
