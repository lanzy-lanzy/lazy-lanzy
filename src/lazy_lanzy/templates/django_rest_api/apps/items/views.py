"""Reference ViewSet for /api/v1/items/ with filtering, search, and owner permissions."""

from __future__ import annotations

from rest_framework import permissions, viewsets

from apps.items.models import Item
from apps.items.permissions import IsOwnerOrReadOnly
from apps.items.serializers import ItemSerializer


class ItemViewSet(viewsets.ModelViewSet):
    queryset = Item.objects.select_related("owner").all()
    serializer_class = ItemSerializer
    permission_classes = (permissions.IsAuthenticated, IsOwnerOrReadOnly)
    filterset_fields = ("status",)
    search_fields = ("name", "description")
    ordering_fields = ("created_at", "updated_at", "name")
    ordering = ("-created_at",)

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated or not user.is_active:
            return self.queryset.none()
        return self.queryset.filter(owner=user)

    def perform_create(self, serializer: ItemSerializer) -> None:
        serializer.save(owner=self.request.user)
