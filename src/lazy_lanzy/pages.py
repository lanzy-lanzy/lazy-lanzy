"""Static inspection and atomic edits of dashboard pages."""

import json
import re

from . import config
from .crud import read_registry
from .errors import UsageError
from .inspection import load_manifest
from .upgrade import Upgrade, read
from .widget_schema import CATALOG, SLUG, VERSION, loads, preset, validate


def locations(root):
    manifest = load_manifest(root)
    if not manifest.dashboard or not manifest.raw["options"].get("page_version"):
        raise UsageError("Use a widget dashboard. Preview lazy-lanzy upgrade first.")
    options = manifest.raw["options"]
    version = options["page_version"]
    if type(version) is not int or version != VERSION:
        raise UsageError("Unsupported manifest page_version.")
    if options.get("preset") not in ("blank", "standard"):
        raise UsageError("Invalid manifest dashboard preset.")
    return sorted(path.stem for path in (root / "config/pages").glob("*.json"))


def inspect_pages(root):
    modules = read_registry(root)
    required = config.WIDGET_FILES
    if load_manifest(root).template_version in {
        "0.6.6",
        "0.6.7",
        "0.6.8",
        "0.6.9",
        "0.7.0",
        "0.7.1",
        "0.7.2",
        "0.7.3",
        "0.7.4",
        "0.7.5",
        "0.7.6",
        "0.7.7",
        config.TEMPLATE_VERSIONS[config.DEFAULT_TEMPLATE],
    }:
        required |= config.EDITOR_FILES
    if load_manifest(root).template_version in {
        "0.6.8",
        "0.6.9",
        "0.7.0",
        "0.7.1",
        "0.7.2",
        "0.7.3",
        "0.7.4",
        "0.7.5",
        "0.7.6",
        "0.7.7",
        config.TEMPLATE_VERSIONS[config.DEFAULT_TEMPLATE],
    }:
        required |= config.LAYOUT_FILES
    for rel in sorted(required):
        if read(root, rel) is None:
            raise ValueError(f"Missing {rel}")
    for name in locations(root):
        path = f"config/pages/{name}.json"
        try:
            if not re.fullmatch(SLUG, name):
                raise ValueError("expected lowercase page slug")
            validate(loads(read(root, path)), modules)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"{path}: {exc}") from exc


def change(root, page, widget=None, dry_run=False):
    root = root.resolve()
    locations(root)
    if not re.fullmatch(SLUG, page):
        raise UsageError("Use a lowercase page slug such as reports.")
    rel = f"config/pages/{page}.json"
    before = read(root, rel)
    if widget is None:
        if before is not None:
            raise UsageError(f"Page already exists: {rel}")
        data = preset(page, True)
        data["title"] = page.replace("-", " ").title()
    else:
        if before is None:
            raise UsageError(f"Missing {rel}. Use lazy-lanzy add page {page} --blank.")
        data = validate(loads(before), read_registry(root))
        data["widgets"].append(widget)
    validate(data, read_registry(root))
    plan = Upgrade(root)
    plan.originals[rel] = before
    plan.updates[rel] = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()
    if not dry_run:
        lock = (root / rel).with_suffix(".lock")
        try:
            lock.mkdir()
        except FileExistsError as exc:
            raise UsageError("Another save is in progress. Try again.") from exc
        try:
            plan.apply()
        finally:
            lock.rmdir()
    return rel


def build_widget(kind, title, identifier, module, span, text):
    if kind not in CATALOG:
        raise UsageError("Unknown widget. See lazy-lanzy widgets.")
    identifier = identifier or re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")
    item = {"id": identifier, "title": title, "type": kind, "span": span}
    if text is not None:
        item["text"] = text
    if module:
        item["source"] = {"module": module}
    if kind in ("stat-card", "bar-chart"):
        item.setdefault("source", {})["operation"] = CATALOG[kind][1]
    elif kind == "recent-records":
        item.setdefault("source", {})["limit"] = 5
    return item
