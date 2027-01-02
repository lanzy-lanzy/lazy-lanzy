"""Install optional dashboard controls without executing application code."""

import difflib
import json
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


PREVIOUS = {
    "editor.html": "fc0467d684cbf1f8037275417a14fb5b9a15ed7f6cc549439b227faed490912c",
    "icons.html": "963aa3aab6b30998dcb4804401f600152336b9e1029cac361eac87de6eb80733",
    "theme.css": "fdc4355162ba14599a1498ba2d5435675d5cc593de6de0e554c82f71c7669905",
    "theme.js": "5b8121cf6bd2c9d44c4d98293d7bea96d4be6eb0006331b44fae6789721f6ef5",
}
BACKUP = ".lazy-lanzy/theme-rollback.json"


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
            elif sha256(body).hexdigest() in (
                BASELINE[name],
                PREVIOUS[name],
                "a5a41d2eca53c6140cdaebfc35ea796845df452268c01eb4897a65be69bb90c3"
                if name == "theme.js"
                else "",
            ):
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


def update_history(editor, rollback=False):
    """Stage only verified managed assets. Never restore arbitrary paths or bytes."""
    plan = editor.plan
    if plan.conflicts or not (rollback or editor.outdated):
        return
    if rollback and (editor.state != "enabled" or editor.modified or editor.outdated):
        plan.conflicts.extend(editor.modified or editor.outdated or [BACKUP])
        return
    raw = read(plan.root, BACKUP)
    plan.originals[BACKUP] = raw
    try:
        if raw is not None:
            previous = json.loads(raw)
            if (
                not isinstance(previous, dict)
                or not previous
                or not previous.keys() <= ASSETS.keys()
            ):
                raise ValueError
            for rel, text in previous.items():
                if not isinstance(text, str) or sha256(
                    text.replace("\r\n", "\n").encode()
                ).hexdigest() not in (BASELINE[ASSETS[rel]], PREVIOUS[ASSETS[rel]]):
                    raise ValueError
                if rollback:
                    plan.updates[rel] = text.encode()
        elif rollback:
            raise ValueError
    except (ValueError, RecursionError):
        plan.conflicts.append(BACKUP)
        return
    if not rollback:
        history = {rel: plan.originals[rel].decode() for rel in editor.outdated}
        plan.updates[BACKUP] = json.dumps(history, sort_keys=True).encode()


def editor_diff(plan):
    return "\n".join(
        line
        for rel, body in plan.updates.items()
        if rel != BACKUP
        for line in difflib.unified_diff(
            (plan.originals[rel] or b"").decode(errors="replace").splitlines(),
            body.decode(errors="replace").splitlines(),
            rel,
            rel + " (proposed)",
            lineterm="",
        )
    )
