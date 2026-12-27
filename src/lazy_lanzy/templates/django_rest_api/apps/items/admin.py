"""Admin registration for Item."""

from __future__ import annotations

from django.contrib import admin

from apps.items.models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "owner", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "description")
