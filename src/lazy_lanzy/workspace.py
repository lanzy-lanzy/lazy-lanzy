"""Shared page intent for generated shells, documentation and static inspection."""

import re

PAGES = {
    "dashboard": "adaptive",
    "analytics": "wide",
    "report": "extra-wide",
    "list": "wide",
    "form": "standard",
    "settings": "standard",
    "detail": "standard",
    "auth": "narrow",
}
WIDTHS = {"adaptive": None, "standard": 1120, "wide": 1480, "extra-wide": 1600, "fluid": None}
REGISTRY = {
    "pages": PAGES,
    "widths": WIDTHS,
    "custom": {"min": 880, "max": 1600, "step": 40},
    "inner": {"form": 720, "auth": 440},
    "precedence": ["personal", "page", "page type", "project"],
    "examples": {k: "{% block page_type %}" + k + "{% endblock %}" for k in PAGES if k != "auth"},
}


def project_default(root):
    shell = root / "templates/layouts/dashboard.html"
    if shell.is_file():
        match = re.search(r'data-workspace-default="([a-z-]+)"', shell.read_text(encoding="utf8"))
        if match:
            return match[1]
    return None
