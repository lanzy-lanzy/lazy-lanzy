"""One permission and row policy for dashboard modules and their related choices."""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.forms import ModelChoiceField

from apps.accounts.roles import MANAGE


def grants_for(pattern, action):
    return {pattern.format("view"), pattern.format(action)}


def allows(user, key, action="view"):
    name = settings.CRUD_MODULES[key].lower()
    return user.is_active and user.has_perms(grants_for(f"{key}.{{}}_{name}", action))


def owned(model):
    owner = next((f for f in model._meta.fields if f.name == "owner"), None)
    # A scalar schema field named "owner" is ordinary display data.
    if owner is None or not owner.is_relation:
        return False
    if not owner.many_to_one or owner.related_model != get_user_model():
        raise PermissionDenied
    return True


def visible(user, model):
    rows = model._default_manager.all()
    if not user.is_authenticated or not user.is_active:
        return rows.none()
    key = model._meta.app_label
    if model == get_user_model():
        permitted = user.has_perm(MANAGE)
    elif settings.CRUD_MODULES.get(key, "").lower() == model._meta.model_name:
        permitted = allows(user, key)
    else:
        permitted = user.has_perm(f"{key}.view_{model._meta.model_name}")
    if not permitted:
        return rows.none()
    if owned(model) and not user.is_superuser:
        rows = rows.filter(owner=user)
    scope = getattr(settings, "RECORD_SCOPES", {}).get(model._meta.label_lower)
    if scope:
        rows = rows.filter(pk__in=scope(user, rows).values("pk"))
    return rows


def scope_form(user, form):
    if isinstance(form.instance, get_user_model()):
        for name in ("is_staff", "is_superuser", "is_active", "groups", "user_permissions"):
            form.fields.pop(name, None)
    if owned(type(form.instance)):
        form.fields.pop("owner", None)
        form.fields.pop("owner_id", None)
        if form.instance._state.adding:
            form.instance.owner = user
    for field in form.fields.values():
        if isinstance(field, ModelChoiceField):
            rows = visible(user, field.queryset.model)
            field.queryset = field.queryset.filter(pk__in=rows.values("pk"))
