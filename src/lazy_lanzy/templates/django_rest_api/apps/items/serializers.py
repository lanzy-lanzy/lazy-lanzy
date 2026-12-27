"""DRF serializers for Item."""

from __future__ import annotations

from rest_framework import serializers

from apps.items.models import Item


class ItemSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Item
        fields = (
            "id",
            "name",
            "description",
            "status",
            "owner",
            "owner_username",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "owner", "owner_username", "created_at", "updated_at")
