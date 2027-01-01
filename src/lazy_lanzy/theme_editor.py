"""Install optional dashboard controls without executing application code."""

from dataclasses import dataclass, field
from hashlib import sha256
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


# LF-normalized hashes of the four published, unmodified v0.7.10 files.
BASELINE = {
    "editor.html": "641d0735e85694a642ecc8bea82d539eb89b3139c7981d3795e23a6d42b9f117",
    "icons.html": "847d4cf7e8f357ac64705c4da0816cbef4fb6a4fa3f2eb0dc879203c4e31e8e5",
    "theme.css": "12c5c03fc0e186995442231a6b54f7baf978b396721485113567b7731e06ab92",
    "theme.js": "1f9cb0c9394c5af69b2acb0e163a0d8f404bdf4296cc1eab7980c4956dfdef8e",
}


@dataclass
class Editor:
    plan: Upgrade
    state: str = "absent"
    issues: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    outdated: list[str] = field(default_factory=list)

    def summary(self):
        return dict(
            state=self.state, issues=self.issues, modified=self.modified, outdated=self.outdated
        )


def inspect_editor(root, enable=None):
    """Read one snapshot for diagnostics, preview and transactional installation."""
    plan = Upgrade(root.resolve())
    result = Editor(plan)
    hooks = []
    missing = []
    for rel in (*HOOKS, *ASSETS):
        try:
            original = read(plan.root, rel)
        except (GenerationError, OSError, RuntimeError):
            plan.conflicts.append(rel)
            continue
        plan.originals[rel] = original
        body = original.replace(b"\r\n", b"\n") if original is not None else None
        if rel in ASSETS:
            name = ASSETS[rel]
            target = (
                files("lazy_lanzy").joinpath("customizer", name).read_text(encoding="utf8").encode()
            )
            if body == target:
                continue
            if body is None:
                missing.append(rel)
            elif sha256(body).hexdigest() == BASELINE[name]:
                result.outdated.append(rel)
            else:
                result.modified.append(rel)
                if enable:
                    plan.conflicts.append(rel)
                continue
            if enable:
                plan.updates[rel] = (
                    target.replace(b"\n", b"\r\n") if original and b"\r\n" in original else target
                )
            continue
        anchor, hook = HOOKS[rel]
        if original is None:
            plan.conflicts.append(rel)
            continue
        newline = "\r\n" if b"\r\n" in original else "\n"
        block = (newline + hook.replace("\n", newline)).encode()
        marker = anchor.encode()
        installed = original.count(marker + block) == 1
        rest = original.replace(marker + block, marker)
        if any(token in rest for token in (b"custom-theme.", b"custom-icons.html")):
            plan.conflicts.append(rel)
            continue
        if marker not in original or original.count(marker) != 1:
            if enable:
                plan.conflicts.append(rel)
        if installed:
            hooks.append(rel)
        if enable is not None and installed != enable:
            plan.updates[rel] = rest.replace(marker, marker + block) if enable else rest
    if plan.conflicts:
        result.state = "conflicting"
        result.issues.extend(f"{rel}: review conflicting editor file" for rel in plan.conflicts)
    elif hooks:
        result.state = "enabled"
        result.issues.extend(f"{rel}: missing editor hook" for rel in HOOKS if rel not in hooks)
        result.issues.extend(f"{rel}: missing editor asset" for rel in missing)
        if result.issues:
            result.state = "incomplete"
    elif len(missing) < len(ASSETS):
        result.state = "disabled"
    return result


def plan_customizer(root, enable):
    editor = inspect_editor(root, enable)
    if editor.plan.conflicts:
        raise GenerationError(
            "Preserving existing files. Review " + ", ".join(editor.plan.conflicts)
        )
    return editor.plan
