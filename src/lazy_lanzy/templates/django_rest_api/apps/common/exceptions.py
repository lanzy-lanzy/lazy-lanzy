"""Standardized JSON error envelope for Django REST Framework."""

from __future__ import annotations

from typing import Any

from rest_framework.response import Response
from rest_framework.views import exception_handler


def envelope_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap DRF error responses in a consistent `{"error": {...}}` envelope."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        message = str(data["detail"])
        details: Any = None
    elif isinstance(data, list):
        message = "; ".join(str(item) for item in data)
        details = data
    else:
        message = "Request validation failed."
        details = data

    code = getattr(exc, "default_code", "error")
    payload: dict[str, Any] = {
        "error": {
            "code": str(code),
            "message": message,
            "status": response.status_code,
        }
    }
    if details is not None:
        payload["error"]["details"] = details

    response.data = payload
    return response
