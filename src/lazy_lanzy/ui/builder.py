"""Stateful capability selection. Rendering never modifies a project."""

from contextlib import nullcontext

from rich.live import Live
from rich.text import Text

from ..components import BASES, CATALOG, PRESETS, parse, preset_keys
from ..errors import UsageError
from .prompts import GO_BACK, SelectChoice, _can_read_raw_key, _read_key, prompt_text, select_option


def choose_features(ui, starter, initial, validate, disabled, *, reader=None):
    keys = [
        k
        for group in ("Core", "Dashboard", "Data", "Developer tools")
        for k, item in CATALOG.items()
        if k not in BASES and starter in item.starters and item.group == group and k not in disabled
    ]
    picked = list(initial)
    history = []
    raw = reader is not None or _can_read_raw_key(ui)
    query = ""
    searching = False
    cursor = 0
    notice = ""
    details = False

    def locked_reason(k, plan):
        if k not in plan.resolved or k in picked:
            return None
        if (
            k in ("role-defaults", "personal-layouts", "widget-editor")
            and not set(picked).intersection(("role-defaults", "personal-layouts", "widget-editor"))
            and k not in plan.requested
        ):
            return None
        return plan.reasons.get(k, "Required by startup flags")

    def render():
        nonlocal cursor
        plan = validate([starter, *picked])
        visible = [k for k in keys if query in (k + " " + CATALOG[k].label).lower()]
        cursor %= max(1, len(visible))
        focus = visible[cursor] if visible else None
        lines = Text(no_wrap=raw, overflow="ellipsis" if raw else "fold")
        lines.append(f"Features · {len(picked)} selected  /{query}\n", style="heading")
        group = ""
        size = max(3, ui.stdout.height - 12)
        start = max(0, min(cursor - size // 2, len(visible) - size)) if raw else 0
        for k in visible[start : start + size] if raw else visible:
            item = CATALOG[k]
            if group != item.group:
                group = item.group
                lines.append(group + "\n", style="muted")
            locked = locked_reason(k, plan)
            mark = "x" if k in picked else "=" if locked else "+" if k in plan.resolved else " "
            num = keys.index(k) + 1
            label = f"{'>' if k == focus and raw else ' '} {num:2}. [{mark}] {item.label}"
            if locked:
                label += " (required)"
            if not raw:
                label += f"  {k}"
            lines.append(label + "\n", style="accent.bold" if k == focus else "")
        if not visible:
            lines.append("No matches. Clear search with /.\n")
        if focus and (details or focus in plan.automatic or locked_reason(focus, plan)):
            info = locked_reason(focus, plan) or "Requires " + (
                ", ".join(CATALOG[focus].requires) or starter
            )
            lines.append(info + "\n")
        if notice:
            lines.append(notice + "\n", style="error")
        lines.append(
            "Space/1-9 toggle · / search\n? details · u undo · Left back\nEnter accept · Esc cancel"
            if raw
            else "Enter accepts. Toggle numbers or IDs, /search, undo, back or cancel."
        )
        return lines, visible, plan

    def change(values, plan):
        nonlocal picked, notice
        updated = picked.copy()
        for k in values:
            if k not in keys:
                raise UsageError(f"{k} is unavailable. Check the starter and disabled flags.")
            if k in updated:
                updated.remove(k)
            elif locked_reason(k, plan):
                raise UsageError(
                    f"{k}: {locked_reason(k, plan)}. Remove the dependent selection first."
                )
            else:
                updated.append(k)
        validate([starter, *updated])
        history.append(picked)
        picked = updated

    display = Live(console=ui.stdout, auto_refresh=False, transient=True) if raw else nullcontext()
    with display as live:
        redraw = True
        while True:
            lines, visible, plan = render()
            if raw:
                live.update(lines, refresh=True)
                key = (reader or _read_key)()
            else:
                if redraw:
                    ui.stdout.print(lines)
                elif notice:
                    ui.stderr.print(notice, markup=False)
                key = prompt_text(ui, "Features", default="done").lower()
                redraw = False
            notice = ""
            if key in ("ctrl_c", "esc", "cancel"):
                raise KeyboardInterrupt
            if searching:
                if key == "enter":
                    searching = False
                elif key in ("\x08", "\x7f"):
                    query = query[:-1]
                elif len(key) == 1 and key.isprintable() and len(query) < 48:
                    query += key
                cursor = 0
                continue
            if key in ("left", "back"):
                return GO_BACK, picked
            if key in ("enter", "done"):
                return plan, picked
            if key.startswith("/"):
                query = key[1:]
                searching = raw
                cursor = 0
                redraw = True
            elif key in ("u", "undo"):
                if history:
                    picked = history.pop()
                notice = "Selected: " + (", ".join(picked) or "none")
            elif key == "?":
                details = not details
                redraw = True
            elif key in ("up", "down"):
                cursor += 1 if key == "down" else -1
            else:
                try:
                    if key == " " and visible:
                        values = [visible[cursor]]
                    elif not raw or (len(key) == 1 and key in "123456789"):
                        parts = [v.strip() for v in key.split(",")]
                        values = parse(
                            [
                                keys[int(v) - 1]
                                if v.isascii()
                                and v.isdigit()
                                and len(v) < 4
                                and 0 < int(v) <= len(keys)
                                else v
                                for v in parts
                            ]
                        )
                    else:
                        continue
                    change(values, plan)
                    if not raw:
                        notice = "Selected: " + (", ".join(picked) or "none")
                except UsageError as exc:
                    notice = exc.message


def pick(ui, validate, disabled, defaults):
    starter = "django-labb"
    saved = {}
    previous = {}
    while True:
        starter = select_option(
            ui,
            "Template",
            [SelectChoice(k, CATALOG[k].label) for k in BASES],
            default=starter,
            fallback_validator=_starter,
        )
        while True:
            presets = [
                SelectChoice(
                    k,
                    "Advanced workspace" if k == "advanced" else k.title(),
                    {
                        "minimal": "Starter only",
                        "standard": "Sign-in on labb, docs and tests",
                        "advanced": "Full dashboard with personal layouts",
                        "custom": "Choose individual features",
                    }[k],
                )
                for k in PRESETS
                if k != "advanced" or (starter == "django-labb" and "dashboard" not in disabled)
            ]
            name = select_option(
                ui,
                "Feature preset",
                presets,
                default=previous.get(starter, "minimal"),
                allow_back=True,
            )
            if name is GO_BACK:
                break
            previous[starter] = name
            initial = preset_keys(name, starter)
            for k in ("docs", "tests", "install"):
                if defaults[k] is None:
                    initial.append(k)
            try:
                validate([starter, *initial])
            except UsageError as exc:
                ui.stderr.print(exc.message, markup=False)
                break
            plan, picked = choose_features(
                ui, starter, saved.get((starter, name), initial), validate, disabled
            )
            saved[starter, name] = picked
            if plan is not GO_BACK:
                return plan


def _starter(value):
    keys = parse([value])
    if len(keys) != 1 or keys[0] not in BASES:
        raise UsageError("Choose one starter before selecting features.")
    return keys[0]
