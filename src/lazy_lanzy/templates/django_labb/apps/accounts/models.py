"""Dashboard preferences. Data access always comes from current permissions."""

import uuid

from django.conf import settings
from django.db import models


class DashboardLayout(models.Model):
    page = models.SlugField(max_length=64)
    scope = models.CharField(max_length=96)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.CASCADE)
    layout = models.JSONField()
    revision = models.UUIDField(default=uuid.uuid4, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("scope", "page"), name="unique_dashboard_layout")
        ]

    def __str__(self):
        return f"{self.scope} / {self.page}"
