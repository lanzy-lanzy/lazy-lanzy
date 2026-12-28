"""Build a dashboard plan in memory, before project generation begins."""

import re
from copy import deepcopy
from pathlib import Path

from .config import DashboardSetup
from .crud import model_name
from .errors import UsageError
from .pages import build_widget
from .schema import EXTRAS, TEXT, load_schema, validate_field
from .schema import validate as validate_schema
from .ui.prompts import SelectChoice, confirm_action, prompt_text, select_option
from .widget_schema import CATALOG, SLUG, preset, title, validate

LAYOUTS = {
    "personal": ("Personal", "Personal dashboards, role defaults and shared editor"),
    "roles": ("Role defaults", "Superusers manage role and shared layouts"),
    "shared": ("Shared", "Superusers edit one layout for everyone"),
    "fixed": ("Fixed", "Manage layouts in project files only"),
}


def choose(ui, question, options, default=None):
    return select_option(
        ui, question, [SelectChoice(k, *v) for k, v in options.items()], default=default
    )


def _path(text):
    return Path(text.strip().strip('"').strip("'")).expanduser()


def _name(value, modules):
    key = value.strip()
    model_name(key, None)
    if any(k == key for k, _, _ in modules):
        raise UsageError("Choose a new module name.")
    return key


def _number(ui, question, low, high, default):
    def check(value):
        if value.isascii() and value.isdecimal() and len(value) <= 5 and low <= int(value) <= high:
            return int(value)
        raise UsageError(f"Enter a whole number from {low} to {high}.")

    return prompt_text(ui, question, default=str(default), validator=check)


def _fields(ui, label, names, default="none", required=False):
    if not names:
        return []
    lookup = {str(i): name for i, name in enumerate(names, 1)}

    def check(raw):
        if raw.strip().lower() == "all":
            return list(names)
        if raw.strip().lower() == "none" and not required:
            return []
        picked = [lookup.get(s.strip(), s.strip()) for s in raw.split(",")]
        if not all(k in names for k in picked) or len(set(picked)) != len(picked):
            raise UsageError("Enter unique field names or numbers separated by commas.")
        return picked

    help_text = ", ".join(f"{i}. {key}" for i, key in lookup.items())
    return prompt_text(ui, label, validator=check, default=default, help_text=help_text)


def _build_schema(ui):
    fields = {}

    def name(value):
        key = value.strip()
        if key in fields:
            raise UsageError("Choose a unique field name.")
        try:
            validate_field(key, {"type": "string"})
        except ValueError as exc:
            raise UsageError(str(exc)) from exc
        return key

    display = prompt_text(
        ui,
        "Display field",
        validator=name,
        default="name",
        help_text="Required text shown in record links and confirmations.",
    )
    fields[display] = {"type": "string", "max_length": _number(ui, "Maximum length", 1, 4000, 150)}
    while len(fields) < 40 and confirm_action(ui, "Add another field?", default=False):
        key = prompt_text(ui, "Field name", validator=name)
        kind = choose(ui, "Field type", {k: (k.title(),) for k in EXTRAS})
        spec = {"type": kind, "required": bool(confirm_action(ui, "Required?", default=True))}
        if kind == "string":
            spec["max_length"] = _number(ui, "Maximum length", 1, 4000, 150)
        if kind == "decimal":
            digits = _number(ui, "Total digits", 1, 18, 10)
            spec.update(
                max_digits=digits,
                decimal_places=_number(ui, "Decimal places", 0, digits - 1, min(2, digits - 1)),
            )
        if kind == "choice":

            def choices(raw, field=key):
                values = [s.strip() for s in raw.split(",")]
                try:
                    validate_field(field, {"type": "choice", "choices": values})
                except ValueError as exc:
                    raise UsageError(str(exc)) from exc
                return values

            spec["choices"] = prompt_text(ui, "Choices separated by commas", validator=choices)
        if kind == "boolean" and spec["required"]:
            spec["default"] = bool(confirm_action(ui, "Checked by default?", default=False))
        fields[key] = spec
    data = {"version": 1, "display": display, "fields": fields}
    active = {k: (k,) for k, v in fields.items() if v["type"] == "boolean" and v["required"]}
    if active:
        selected = choose(ui, "Enable bulk activation?", {"-": ("Disabled",), **active})
        if selected != "-":
            data["active_field"] = selected
    ui.stdout.print("Select fields by number or name, separated by commas. Use all or none.")
    searchable = [k for k, v in fields.items() if v["type"] in TEXT]
    filters = [k for k, v in fields.items() if v["type"] in ("choice", "date", "boolean")]
    data["table"] = {
        "columns": _fields(ui, "Table columns", list(fields), "all", True),
        "search": _fields(ui, "Search", searchable, "1"),
        "sort": _fields(ui, "Sort keys", list(fields), "1"),
        "filters": _fields(ui, "Filters", filters, "all"),
    }
    data["export_fields"] = _fields(ui, "CSV fields (View and Export required)", list(fields))
    try:
        return validate_schema(data)
    except ValueError as exc:
        raise UsageError(str(exc)) from exc


def _module(ui, modules):
    key = prompt_text(
        ui,
        "Module name",
        validator=lambda s: _name(s, modules),
        help_text="Use a plural name such as projects.",
    )
    kind = choose(
        ui,
        "Module fields",
        {
            "standard": ("Standard", "Name, description and active status"),
            "schema": ("Custom JSON schema", "Load a local file"),
            "build": ("Choose fields here", "Design the form, table and CSV access"),
        },
    )
    schema = _build_schema(ui) if kind == "build" else None
    if kind == "schema":
        schema = prompt_text(ui, "Schema file", validator=lambda raw: load_schema(_path(raw), None))
    model = (schema or {}).get("model") or prompt_text(
        ui,
        "Singular model",
        default=model_name(key, None),
        validator=lambda raw: model_name(key, raw),
    )
    modules.append((key, model, schema))


def _page(ui, pages):
    def slug(value):
        if (
            not re.fullmatch(SLUG, value)
            or value in pages
            or value in ("con", "aux", "prn", "nul")
            or re.fullmatch("(com|lpt)[1-9]", value)
        ):
            raise UsageError("Use a new lowercase page name such as team-reports.")
        return value

    key = prompt_text(ui, "Page name", validator=slug)
    pages[key] = dict(preset(key, True), title=key.replace("-", " ").title())
    return key


def _widget(ui, pages, modules, page=None):
    page = page or choose(ui, "Place widget on", {k: (v["title"],) for k, v in pages.items()})
    items = pages[page]["widgets"]
    if len(items) >= 64:
        ui.stdout.print("This page already has 64 widgets.")
        return
    kind = choose(ui, "Widget type", {k: (v[0], k) for k, v in CATALOG.items()})
    module = None
    if modules and CATALOG[kind][1] != "none":
        source = choose(
            ui,
            "Record source",
            {"*": ("All permitted modules",), **{k: (k,) for k, _, _ in modules}},
        )
        module = None if source == "*" else source

    def checked(value):
        if not title(value):
            raise UsageError("Enter 1 to 120 characters.")
        return value.strip()

    subject = module.replace("_", " ").title() if module else "Records"
    suggested = {
        "stat-card": f"Total {subject.lower()}",
        "stat-group": "Summary",
        "recent-records": f"Recent {subject.lower()}",
        "quick-actions": "Quick actions",
        "data-table": subject if module else "Module comparison",
        "bar-chart": "Activity",
    }.get(kind, CATALOG[kind][0])
    label = prompt_text(ui, "Widget title", default=suggested, validator=checked)

    def body(value):
        if len(value) > 4000:
            raise UsageError("Use up to 4000 characters.")
        return value

    text = prompt_text(ui, "Body", validator=body) if kind == "text" else None
    width = choose(
        ui,
        "Widget width",
        {"12": ("Full",), "8": ("Two thirds",), "6": ("Half",), "4": ("One third",)},
    )
    ids = {w["id"] for w in items}
    wid = next(f"{kind}-{n}" for n in range(1, 66) if f"{kind}-{n}" not in ids)
    widget = build_widget(kind, label, wid, module, int(width), text)
    if kind == "bar-chart":
        widget["source"]["operation"] = choose(
            ui,
            "Chart",
            {"count-by-date": ("Record creation",), "distribution": ("Module distribution",)},
        )
    validate(dict(pages[page], widgets=[*items, widget]), {k for k, _, _ in modules})
    items.append(widget)
    return page, widget


def dashboard_setup(ui, content, initial, landing, layout, interactive, *, require_module=False):
    modules = []
    for value in initial:
        key, sep, path = value.partition("=")
        key = _name(key, modules)
        schema = load_schema(_path(path), None) if sep else None
        modules.append((key, model_name(key, (schema or {}).get("model")), schema))
    if require_module and not modules:
        if not interactive:
            raise UsageError("The crud component needs --module NAME or --module NAME=SCHEMA.json.")
        _module(ui, modules)
    if layout not in LAYOUTS:
        raise UsageError("Choose --layouts personal, roles, shared or fixed.")
    pages = {k: preset(k, content == "blank") for k in ("overview", "analytics")}
    changed = False
    history = []
    while interactive:
        action = choose(
            ui,
            "Dashboard setup",
            {
                "done": (
                    "Continue",
                    f"{len(modules)} module{'s' if len(modules) != 1 else ''}, {len(pages)} pages",
                ),
                "module": ("Add CRUD module", "Standard, custom fields or JSON"),
                "page": ("Add page", "Create a blank page in the sidebar"),
                "widget": ("Add widget", "Choose the page, data source and width"),
                "layouts": ("Layout editing", LAYOUTS[layout][0]),
                "home": ("Homepage", "Public landing page" if landing else "Sign-in required"),
                "review": ("Review choices", "Inspect modules, pages and widgets"),
                **({"undo": ("Undo last change", history[-1][0])} if history else {}),
            },
        )
        if action == "done":
            break
        if action == "undo":
            _, modules, pages, landing, layout, changed = history.pop()
            continue
        if action == "review":
            from .ui.summaries import print_configuration

            rows = [("Layout editing", layout), ("Homepage", "Public" if landing else "Private")]
            for key, model, schema in modules:
                rows.append(
                    (
                        key,
                        model
                        + " · "
                        + (", ".join(schema["fields"]) if schema else "Standard fields"),
                    )
                )
                if schema:
                    rows.append(("CSV", ", ".join(schema["export_fields"]) or "Disabled"))
            for key, page in pages.items():
                rows.append((key, ", ".join(w["title"] for w in page["widgets"]) or "Blank"))
            print_configuration(ui, "Current choices", rows)
            continue
        history.append((action, modules.copy(), deepcopy(pages), landing, layout, changed))
        if action == "module":
            _module(ui, modules)
        if action == "page":
            _page(ui, pages)
            changed = True
        if action == "widget":
            _widget(ui, pages, modules)
            changed = True
        if action == "layouts":
            layout = choose(ui, "Who can customize layouts?", LAYOUTS, layout)
        if action == "home":
            landing = (
                choose(
                    ui,
                    "Homepage",
                    {
                        "private": ("Dashboard", "Sign-in required at /"),
                        "public": ("Public landing", "Protected app under /dashboard/"),
                    },
                    "public" if landing else "private",
                )
                == "public"
            )
    return DashboardSetup(tuple(modules), pages if changed else {}, landing, layout)


def extend_dashboard(ui, root, *, dry_run=False, action=None):
    """Preview a single change against the live project before committing it."""
    from .crud import add_crud, read_registry
    from .inspection import load_manifest
    from .pages import change, locations
    from .schema import STANDARD, context_for
    from .ui.summaries import (
        print_configuration,
        print_crud_summary,
        print_next_steps,
        print_success,
    )
    from .upgrade import read
    from .widget_schema import loads

    names = locations(root)
    registry = read_registry(root)
    modules = [(key, model, None) for key, model in registry.items()]
    if action is None:
        action = choose(
            ui,
            "Add to this dashboard",
            {
                "module": ("CRUD module", "Standard, custom fields or JSON"),
                "page": ("Page", "Start with an empty page"),
                "widget": ("Widget", "Add to an existing page"),
                "cancel": ("Cancel",),
            },
        )
    if action == "cancel":
        return
    if action == "module":
        _module(ui, modules)
        key, model, schema = modules[-1]
        files = add_crud(root, key, model, True, schema=schema)
        table = context_for(schema or STANDARD)["table"]
        if dry_run or ui.verbose:
            print_crud_summary(
                ui, module=key, model=model, table=table, files=files, dry_run=True, root=root
            )
        else:
            rows = [
                ("Module", key),
                ("Model", model),
                ("Fields", ", ".join((schema or STANDARD)["fields"])),
            ]
            for label, setting in (
                ("Table", "COLUMNS"),
                ("Search", "SEARCH"),
                ("Sort", "SORT"),
                ("Filters", "FILTERS"),
                ("CSV", "EXPORT_FIELDS"),
            ):
                rows.append((label, ", ".join(table[setting]) or "None"))
            rows.append(("Status", table["ACTIVE_FIELD"] or "Disabled"))
            rows.append(("Changes", f"{len(files)} files, including 2 migrations"))
            print_configuration(ui, "Review module", rows)
        if dry_run:
            return
        if not confirm_action(ui, "Create this module?", default=False):
            ui.stdout.print("Cancelled. No files were changed.")
            return
        add_crud(root, key, model, False, schema=schema)
        print_success(ui, f"Created {key}.")
        steps = ["uv run python manage.py migrate"]
        manifest = load_manifest(root)
        if manifest.ai_docs:
            steps.append("lazy-lanzy docs")
        steps.append("lazy-lanzy check --strict")
        if manifest.tests_enabled:
            steps.append("uv run pytest")
        print_next_steps(ui, steps)
        return
    item = None
    if action == "page":
        key = _page(ui, dict.fromkeys(names))
    else:
        if not names:
            raise UsageError("Add a page before creating a widget.")
        selected = choose(ui, "Place widget on", {name: (name,) for name in names}, "overview")
        data = validate(loads(read(root, f"config/pages/{selected}.json")), registry)
        result = _widget(ui, {selected: data}, modules, page=selected)
        if not result:
            return
        key, item = result
    rel = change(root, key, item, True)
    ui.stdout.print(f"Preview  {rel}", markup=False)
    if item:
        ui.stdout.print(
            f"{item['title']} · {item['type']} · {item['span']}/12 columns", markup=False
        )
    if dry_run:
        return
    if not confirm_action(ui, "Apply this change?", default=False):
        ui.stdout.print("Cancelled. No files were changed.")
        return
    change(root, key, item)
    print_success(ui, f"Updated {rel}")
