"""Build reproducible catalog data without loading Django or evaluating a template."""

import html
import json
import re
from pathlib import Path

from .ui_commands import VARIANTS
from .workspace import REGISTRY

PATTERNS = {
    "shell": "layouts/dashboard",
    "overview": "core/home",
    "analytics": "core/analytics",
    "record_list": "core/table",
    "confirmation": "core/confirm",
    "widget": "core/widget",
    "widget_editor": "core/editor",
    "settings": "core/settings",
    "account": "accounts/form",
    "onboarding": "core/report",
}
TAG = re.compile(r"<c-((?:ui|components|dashboard)\.[\w-]+)\b([^>]*)>", re.S)


def component_paths(root):
    base = root / "templates/cotton"
    return {
        f"{file.parent.name}.{file.stem}": file.relative_to(root).as_posix()
        for file in sorted(base.glob("*/*.html"))
        if file.parent.name in {"ui", "components", "dashboard"}
    }


def component_spec(root, tag, path):
    source = (root / path).read_text(encoding="utf8")
    variables = set(re.findall(r"(?:{{|{%\s*(?:if|elif))\s*(\w+)", source))
    variables.update(re.findall(r'\s:\w+="(\w+)"', source))
    if tag == "components.dashboard_sidebar":
        variables = {"groups"}
    if tag == "components.icon":
        variables = {"name"}
    if tag == "dashboard.metric_card":
        variables = {
            "title",
            "value",
            "format",
            "variant",
            "currency",
            "precision",
            "percentage",
            "caption",
            "state",
            "icon",
            "change",
            "direction",
            "comparison",
        }
    if tag == "ui.button":
        variables.add("loading")
    return {
        "path": path,
        "props": sorted(
            variables - {"slot", "True", "False", "None", "request", "user", "landing_url"}
        ),
        "default_slot": "slot" in variables,
        "variants": sorted(VARIANTS.get(tag.removeprefix("ui."), ())),
    }


def catalogs(root: Path):
    paths = component_paths(root)
    components = {tag: component_spec(root, tag, path) for tag, path in paths.items()}
    reference = (root / "design/COMPONENTS.md").read_text(encoding="utf8")
    samples = re.findall(r"^```html\n(.*?)\n```", reference, re.M | re.S)
    library = (root / "templates/core/library.html").read_text(encoding="utf8")
    copied = [html.unescape(s) for s in re.findall(r"<pre><code>(.*?)</code></pre>", library, re.S)]
    if not samples or samples != copied:
        raise ValueError("Example mismatch")
    for sample in samples:
        tags = TAG.findall(sample)
        if not tags:
            raise ValueError("Missing example component")
        for tag, attrs in tags:
            spec = components[tag]
            for prop, value in re.findall(r'(\w+)="([^"]*)"', attrs):
                if prop not in spec["props"] or prop == "variant" and value not in spec["variants"]:
                    raise ValueError("Unsupported example")
        components[tags[0][0]].setdefault("examples", []).append(sample)
    patterns = {}
    for key, stem in PATTERNS.items():
        rel = f"templates/{stem}.html"
        source = (root / rel).read_text(encoding="utf8")
        tags = sorted({tag for tag, _ in TAG.findall(source)})
        patterns[key] = {"path": rel, "components": tags}
    tokens = json.loads((root / "design/tokens.json").read_text(encoding="utf8"))
    prefs = (root / "static/js/theme-init.js").read_text(encoding="utf8")
    choices = {
        key: json.loads(array)
        for key, array in re.findall(r'^\s*(\w+): \["ll_\w+", [^,]+, (\[[^\]]+\])\]', prefs, re.M)
    }
    colors = re.search(r"const colors = (\[.*?\]);", prefs)
    if not colors:
        raise ValueError("Missing colors")
    themes = {key: choices[key] for key in ("dashboardStyle", "mode", "dashboardLayout", "density")}
    themes["colors"] = json.loads(colors[1])
    motion = {
        "preferences": choices["motion"],
        "tokens": {k: v for k, v in tokens["base"].items() if k.startswith(("motion-", "ease-"))},
    }
    return {
        "components": {"version": 1, "components": components},
        "patterns": {
            "version": 1,
            "patterns": patterns,
            **({"workspace": REGISTRY} if (root / "static/js/workspace.js").is_file() else {}),
        },
        "themes": {"version": 1, **themes},
        "motion": {"version": 1, **motion},
    }


if __name__ == "__main__":
    # Maintainers regenerate the packaged references, never a user's workspace.
    root = Path(__file__).parent / "templates/django_labb"
    for key, data in catalogs(root).items():
        (root / f"design/{key}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf8",
            newline="\n",
        )
