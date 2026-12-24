"""Shared abstract model bases.

No concrete models are defined in the starter, so no database tables are
created for this app. Inherit from :class:`TimeStampedModel` in your own apps
when you add models, then run ``makemigrations`` and ``migrate``.
"""

from __future__ import annotations

from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model that tracks when a record was created and updated."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
