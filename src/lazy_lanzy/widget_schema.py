"""Portable page contract. This module also ships in generated dashboards."""

import json
import re

VERSION = 1
CATALOG = {
    "heading": ("Section heading", "none"),
    "text": ("Plain text", "none"),
    "stat-card": ("Visible record count", "count"),
    "stat-group": ("Summary metrics", "summary"),
    "bar-chart": ("Creation trend or module distribution", "count-by-date"),
    "data-table": ("Module comparison or searchable records", "records"),
    "recent-records": ("Recently updated records", "recent"),
    "quick-actions": ("Authorized module shortcuts", "links"),
}
SLUG = r"[a-z][a-z0-9-]{0,63}"
LAYOUT = {"type": "grid", "columns": 12, "gap": 16}
BP = ("mobile", "tablet", "desktop")


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key {key}")
        obj[key] = value
    return obj


def loads(text):
    return json.loads(text, object_pairs_hook=unique)


def require(ok, path):
    if not ok:
        raise ValueError(f"Invalid {path}")


def keys(obj, allowed, path):
    require(isinstance(obj, dict), path)
    for key in obj.keys() - set(allowed.split()):
        raise ValueError(f"Unknown property {path}.{key}")


def number(value, low, high):
    return type(value) is int and low <= value <= high


def title(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 120


def spans(value):
    if isinstance(value, dict):
        require(set(value) == set(BP), "span breakpoints")
        return tuple(value[key] for key in BP)
    return (12, value, value)


def validate(page, modules):
    keys(page, "version title layout widgets", "page")
    require(type(page.get("version")) is int and page["version"] == VERSION, "page.version")
    require(title(page.get("title")), "page.title")
    layout = page.get("layout")
    keys(layout, "type columns gap", "layout")
    require(layout.get("type") == "grid" and layout.get("columns") == 12, "layout")
    require(number(layout.get("gap"), 0, 48), "layout.gap")
    widgets = page.get("widgets")
    require(isinstance(widgets, list) and len(widgets) <= 64, "widgets (maximum 64)")
    seen = set()
    for i, widget in enumerate(widgets):
        path = f"widgets[{i}]"
        keys(widget, "id type title span source text", path)
        wid = widget.get("id")
        require(
            isinstance(wid, str) and re.fullmatch(SLUG, wid) and wid not in seen,
            f"{path}.id (unique lowercase slug)",
        )
        seen.add(wid)
        kind = widget.get("type")
        require(isinstance(kind, str) and kind in CATALOG, f"{wid}.type")
        require(title(widget.get("title")), f"{wid}.title")
        require(all(number(n, 1, 12) for n in spans(widget.get("span"))), f"{wid}.span")
        if "text" in widget:
            require(
                kind == "text" and isinstance(widget["text"], str) and len(widget["text"]) <= 4000,
                f"{wid}.text",
            )
        source = widget.get("source", {})
        keys(source, "module limit operation", wid + ".source")
        default = CATALOG[kind][1]
        if default == "none":
            require("source" not in widget, wid + ".source")
            continue
        if "module" in source:
            mod = source["module"]
            require(isinstance(mod, str) and mod in modules, wid + ".source.module")
        if "limit" in source:
            require(
                kind in ("data-table", "recent-records") and number(source["limit"], 1, 50),
                wid + ".source.limit",
            )
        operations = [default]
        if kind == "bar-chart":
            operations.append("distribution")
        require(source.get("operation", default) in operations, wid + ".source.operation")
    return page


def preset(name, blank=False):
    analytics = name == "analytics"
    page = {
        "version": VERSION,
        "title": "Analytics" if analytics else "Workspace overview",
        "layout": LAYOUT.copy(),
        "widgets": [],
    }
    if blank:
        return page
    if name == "overview":
        page["widgets"] = [
            {"id": "summary", "type": "stat-group", "title": "Summary", "span": 12},
            {"id": "recent", "type": "recent-records", "title": "Recently updated", "span": 8},
            {"id": "modules", "type": "data-table", "title": "Your modules", "span": 4},
        ]
        return page
    for wid, kind, label, span in (
        ("summary", "stat-group", "Summary", 12),
        ("creation", "bar-chart", "Record creation", 8),
        ("distribution", "bar-chart", "Module distribution", 4),
        ("modules", "data-table", "Available modules", 12),
        ("recent", "recent-records", "Recently updated", 12),
    ):
        if analytics and wid == "recent":
            continue
        item = {"id": wid, "type": kind, "title": label, "span": span}
        if wid == "distribution":
            item["source"] = {"operation": "distribution"}
        page["widgets"].append(item)
    return page


def schema():
    """Editor assistance. validate() also checks cross-references and uniqueness."""
    span = {"type": "integer", "minimum": 1, "maximum": 12}
    label = {"type": "string", "minLength": 1, "maxLength": 120}

    def obj(props, required=()):
        return {
            "type": "object",
            "properties": props,
            "additionalProperties": False,
            "required": list(required),
        }

    source = obj(
        {
            "module": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            "operation": {"enum": sorted({v[1] for v in CATALOG.values()} | {"distribution"})},
        }
    )
    widget = obj(
        {
            "id": {"type": "string", "pattern": "^" + SLUG + "$"},
            "type": {"enum": list(CATALOG)},
            "title": label,
            "source": source,
            "span": {"oneOf": [span, obj(dict.fromkeys(BP, span), BP)]},
            "text": {"type": "string", "maxLength": 4000},
        },
        ("id", "type", "title", "span"),
    )
    layout = obj(
        {
            "type": {"const": "grid"},
            "columns": {"const": 12},
            "gap": {"type": "integer", "minimum": 0, "maximum": 48},
        },
        LAYOUT,
    )
    props = {
        "version": {"const": VERSION},
        "title": label,
        "layout": layout,
        "widgets": {"type": "array", "maxItems": 64, "items": widget},
    }
    return obj(props, props)
