"""Versioned, data-only CRUD input. No project imports or executable expressions."""

import keyword
import re
from datetime import date
from pathlib import Path

from .errors import UsageError
from .widget_schema import keys, loads

TEXT = ("string", "text", "choice")
RESERVED = set(
    """
id pk objects created_at updated_at save save_base asave delete adelete clean clean_fields check
full_clean validate_unique validate_constraints unique_error_message date_error_message
refresh_from_db arefresh_from_db get_deferred_fields from_db prepare_database_save aget_constraints avalidate_unique serializable_value
property table_config table_cells record_details models meta get_constraints get_absolute_url
""".split()
)
EXTRAS = {
    "string": "max_length",
    "choice": "choices",
    "decimal": "max_digits decimal_places",
    "text": "",
    "integer": "",
    "boolean": "",
    "date": "",
}


def require(ok, path, hint):
    if not ok:
        raise ValueError(f"{path} - {hint}")


def string(value, length):
    return (
        isinstance(value, str)
        and 0 < len(value) <= length
        and value.strip() == value
        and value.isprintable()
    )


def validate_field(name, spec):
    path = f"fields.{name}"
    require(
        re.fullmatch("[a-z][a-z0-9]*(?:_[a-z0-9]+)*", name)
        and len(name) <= 48
        and not keyword.iskeyword(name)
        and name not in RESERVED
        and not name.startswith(("get_", "aget_", "set_")),
        path,
        "choose an unused lowercase Django field name",
    )
    kind = spec.get("type") if isinstance(spec, dict) else None
    require(isinstance(kind, str) and kind in EXTRAS, path + ".type", "use " + ", ".join(EXTRAS))
    keys(spec, "type label default required " + EXTRAS[kind], path)
    require(type(spec.get("required", True)) is bool, path + ".required", "use true or false")
    if "label" in spec:
        require(string(spec["label"], 100), path + ".label", "use 1 to 100 printable characters")
    if kind == "string":
        size = spec.get("max_length", 150)
        require(type(size) is int and 1 <= size <= 4000, path + ".max_length", "use 1 to 4000")
    if kind == "decimal":
        digits, places = spec.get("max_digits"), spec.get("decimal_places")
        require(
            type(digits) is type(places) is int and 0 <= places < digits <= 18,
            path + ".max_digits",
            "provide 0 <= decimal_places < max_digits <= 18",
        )
    if kind == "choice":
        options = spec.get("choices")
        require(
            isinstance(options, list)
            and 1 <= len(options) <= 100
            and all(string(v, 100) for v in options)
            and len(set(options)) == len(options),
            path + ".choices",
            "use 1 to 100 unique nonblank strings",
        )
    if "default" not in spec:
        return
    value = spec["default"]
    if kind == "decimal":
        whole, _, frac = str(value).lstrip("-").partition(".")
        valid = (
            type(value) in (str, int)
            and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", str(value))
            and len(whole) <= digits - places
            and len(frac) <= places
        )
    elif kind == "date":
        try:
            valid = date.fromisoformat(str(value)).isoformat() == value
        except ValueError:
            valid = False
    elif kind == "boolean":
        valid = type(value) is bool
    elif kind == "integer":
        valid = type(value) is int and -(2**31) <= value < 2**31
    elif kind == "choice":
        valid = value in options
    else:
        valid = string(value, size if kind == "string" else 4000)
    require(
        valid,
        path + ".default",
        f"use a valid {kind} within the declared limits (quote decimals and ISO dates)",
    )


def validate(data):
    keys(data, "version model fields active_field display table export_fields", "schema")
    require(type(data.get("version")) is int and data["version"] == 1, "version", "use 1")
    fields = data.get("fields")
    require(isinstance(fields, dict) and 1 <= len(fields) <= 40, "fields", "declare 1 to 40 fields")
    for name, spec in fields.items():
        validate_field(name, spec)
    display = data.get("display")
    require(
        isinstance(display, str)
        and display in fields
        and fields[display]["type"] in TEXT
        and fields[display].get("required", True),
        "display",
        "choose a required string, choice or text field",
    )
    if "active_field" in data:
        active = data["active_field"]
        require(
            isinstance(active, str)
            and fields.get(active, {}).get("type") == "boolean"
            and fields[active].get("required", True),
            "active_field",
            "choose a non-null boolean",
        )
    table = data.setdefault("table", {})
    keys(table, "columns search filters sort", "table")
    for key, default in (
        ("columns", [display]),
        ("search", [display]),
        ("sort", [display]),
        ("filters", []),
        ("export_fields", []),
    ):
        path = key if key == "export_fields" else "table." + key
        values = (data if key == "export_fields" else table).setdefault(key, default)
        require(
            isinstance(values, list)
            and all(isinstance(v, str) and v in fields for v in values)
            and len(values) == len(set(values)),
            path,
            "list unique declared fields without lookups",
        )
        for field in values:
            if key == "search":
                require(
                    fields[field]["type"] in TEXT, path + "." + field, "search text fields only"
                )
            if key == "filters":
                require(
                    fields[field]["type"] in ("boolean", "choice", "date"),
                    path + "." + field,
                    "use a boolean, date or choice filter",
                )
    params = set()
    for field in table["filters"]:
        names = {field + "_from", field + "_to"} if fields[field]["type"] == "date" else {field}
        require(
            not params.intersection(names),
            "table.filters." + field,
            "avoid overlapping date range parameter names",
        )
        params.update(names)
    require(table["columns"], "table.columns", "include at least one field")
    return data


def load_schema(path: Path, model):
    try:
        data = validate(loads(path.read_text(encoding="utf-8-sig")))
        if "model" in data:
            name = data["model"]
            require(
                isinstance(name, str)
                and re.fullmatch("[A-Z][a-zA-Z0-9]{0,31}", name)
                and not keyword.iskeyword(name)
                and name not in {"Meta", "TimeStampedModel"},
                "model",
                "use a singular class name such as Ticket",
            )
            require(not model or name == model, "model", "match --model or remove that option")
        return data
    except (OSError, ValueError, RecursionError) as exc:
        raise UsageError(f"{path} - {exc}") from exc


STANDARD = validate(
    {
        "version": 1,
        "display": "name",
        "active_field": "active",
        "fields": {
            "name": {"type": "string", "max_length": 150},
            "description": {"type": "text", "required": False},
            "active": {"type": "boolean", "default": True},
        },
        "table": {
            "columns": ["name", "active"],
            "sort": ["name", "active"],
            "search": ["name", "description"],
        },
        "export_fields": ["name", "active", "description"],
    }
)


def field_code(spec):
    kind = spec["type"]
    cls = {
        "string": "Char",
        "text": "Text",
        "date": "Date",
        "choice": "Char",
        "boolean": "Boolean",
        "integer": "Integer",
        "decimal": "Decimal",
    }[kind]
    args = {}
    if "label" in spec:
        args["verbose_name"] = spec["label"]
    if kind == "choice":
        args.update(
            max_length=max(map(len, spec["choices"])), choices=[(v, v) for v in spec["choices"]]
        )
    if kind == "string":
        args["max_length"] = spec.get("max_length", 150)
    if kind == "decimal":
        args.update(max_digits=spec["max_digits"], decimal_places=spec["decimal_places"])
    if not spec.get("required", True):
        args["blank"] = True
        if kind not in TEXT:
            args["null"] = True
    if "default" in spec:
        args["default"] = spec["default"]
    params = ", ".join(f"{k}={v!r}" for k, v in args.items())
    return f"models.{cls}Field({params})"


def fixture(spec):
    return spec.get(
        "default",
        {
            "string": "Example"[: spec.get("max_length", 150)],
            "choice": spec.get("choices", [""])[0],
            "text": "Details",
            "integer": 1,
            "decimal": "1",
            "boolean": True,
            "date": "2026-03-01",
        }[spec["type"]],
    )


def context_for(schema):
    standard = schema is STANDARD
    data = schema or STANDARD
    fields = data["fields"]
    config = {
        "VERSION": 1,
        "STANDARD": standard,
        "DISPLAY": data["display"],
        "ACTIVE_FIELD": data.get("active_field"),
        **{k.upper(): tuple(v) for k, v in data["table"].items()},
        "EXPORT_FIELDS": tuple(data["export_fields"]),
    }
    if standard:
        config.update(
            COLUMNS=("name", "active", "updated_at"),
            SORT=("name", "active", "updated_at"),
            EXPORT_FIELDS=("name", "active", "updated_at", "description"),
        )
    return dict(
        configured=bool(schema),
        custom=bool(schema and not standard),
        display=data["display"],
        field_defs=[(name, field_code(spec)) for name, spec in fields.items()],
        field_names=repr(tuple(fields)),
        sample=repr({n: fixture(s) for n, s in fields.items()}),
        dates=repr(tuple(n for n, s in fields.items() if s["type"] == "date")),
        table=config,
        config_source="".join(
            f"{k} = {v!r}" + ("  # noqa: E501" if len(repr(v)) > 75 else "") + "\n"
            for k, v in config.items()
        ),
    )
