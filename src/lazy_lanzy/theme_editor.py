"""Install optional dashboard controls without executing application code."""

from importlib.resources import files

from .errors import GenerationError
from .upgrade import Upgrade, read

ASSETS = {
    "static/css/custom-theme.css": "theme.css",
    "static/js/custom-theme.js": "theme.js",
    "templates/core/custom-theme.html": "editor.html",
    "templates/core/custom-icons.html": "icons.html",
}
HOOKS = {
    "templates/layouts/dashboard.html": (
        "{% block body %}",
        """{% load static %}
<link rel="stylesheet" href="{% static 'css/custom-theme.css' %}">
<script defer src="{% static 'js/custom-theme.js' %}"></script>
{% include "core/custom-icons.html" %}""",
    ),
    "templates/core/settings.html": (
        '<div class="appearance-editor"><c-components.theme_switcher /></div>',
        '{% include "core/custom-theme.html" %}',
    ),
}


def plan_customizer(root, enable):
    plan = Upgrade(root)
    for rel, (anchor, hook) in HOOKS.items():
        original = read(root, rel)
        if original is None:
            raise GenerationError(f"Missing dashboard template: {rel}")
        text = original.decode("utf8")
        newline = "\r\n" if "\r\n" in text else "\n"
        block = newline + hook.replace("\n", newline)
        if text.count(anchor) != 1 or (
            "custom-theme." in text and (text.count(block) != 1 or anchor + block not in text)
        ):
            raise GenerationError(f"Review the customized template before continuing: {rel}")
        updated = text.replace(anchor + block, anchor)
        if enable:
            updated = updated.replace(anchor, anchor + block)
        plan.originals[rel] = original
        if updated != text:
            plan.updates[rel] = updated.encode("utf8")
    if enable:
        for rel, name in ASSETS.items():
            body = files("lazy_lanzy").joinpath("customizer", name).read_text(encoding="utf8")
            plan.compare(rel, None, body, ())
        if plan.conflicts:
            raise GenerationError("Preserving existing files. Review " + ", ".join(plan.conflicts))
    return plan
