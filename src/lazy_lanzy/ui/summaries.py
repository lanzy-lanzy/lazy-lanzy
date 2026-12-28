"""Reusable structured summaries, reports, diffs, and next-step renderers."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from rich.columns import Columns
from rich.markup import escape
from rich.text import Text

from lazy_lanzy import config
from lazy_lanzy.ui.console import UIContext

if TYPE_CHECKING:
    from lazy_lanzy.docs_generator import DocPlanEntry, DocsPlan
    from lazy_lanzy.inspection import Manifest
    from lazy_lanzy.registry import TemplateSpec
    from lazy_lanzy.upgrade import Upgrade
    from lazy_lanzy.validator import CheckItem, CheckReport


# ---------------------------------------------------------------------------
# Generic presentation primitives
# ---------------------------------------------------------------------------


def print_section(ui: UIContext, title: str) -> None:
    if ui.quiet:
        return
    ui.stdout.print()
    if ui.plain:
        ui.stdout.print(title)
    else:
        ui.stdout.print(f"  [heading]{escape(title)}[/heading]")
    ui.stdout.print()


def print_success(ui: UIContext, message: str, detail: str | None = None) -> None:
    g = ui.glyphs
    if ui.plain:
        ui.stdout.print(f"{g.ok} {message}")
        if detail:
            ui.stdout.print(f"  {detail}")
        return
    ui.stdout.print(f"  [success.bold]{g.ok}[/success.bold]  [heading]{escape(message)}[/heading]")
    if detail:
        ui.stdout.print(f"     [muted]{escape(detail)}[/muted]")


def print_warning(ui: UIContext, message: str, detail: str | None = None) -> None:
    g = ui.glyphs
    if ui.plain:
        ui.stdout.print(f"{g.warn} {message}")
        if detail:
            ui.stdout.print(f"  {detail}")
        return
    ui.stdout.print(
        f"  [warning.bold]{g.warn}[/warning.bold]  [warning]{escape(message)}[/warning]"
    )
    if detail:
        ui.stdout.print(f"     [muted]{escape(detail)}[/muted]")


def print_rule(ui: UIContext) -> None:
    if ui.quiet:
        return
    length = min(44, max(20, ui.width - 4))
    line = ui.glyphs.rule * length
    if ui.plain:
        ui.stdout.print(line)
    else:
        ui.stdout.print(f"  [muted]{line}[/muted]")


def print_configuration(
    ui: UIContext,
    title: str,
    rows: Sequence[tuple[str, str]],
    *,
    location: str | None = None,
) -> None:
    """Render a clean key-value configuration summary that adapts to narrow widths."""
    if ui.quiet:
        return
    g = ui.glyphs
    ui.stdout.print()
    if ui.plain:
        ui.stdout.print(f"{g.brand} {title}")
    else:
        ui.stdout.print(f"  [brand]{g.brand}[/brand]  [heading]{escape(title)}[/heading]")
    ui.stdout.print()

    label_width = max((len(k) for k, _ in rows), default=12) + 3
    for label, value in rows:
        if ui.plain:
            ui.stdout.print(f"  {label}: {value}")
        elif ui.is_narrow:
            ui.stdout.print(f"     [muted]{escape(label)}[/muted]")
            ui.stdout.print(f"     {escape(value)}")
        else:
            pad = " " * max(2, label_width - len(label))
            ui.stdout.print(f"     [muted]{escape(label)}[/muted]{pad}{escape(value)}")

    if location is not None:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print(f"  Location: {location}")
        else:
            ui.stdout.print("     [muted]Location[/muted]")
            ui.stdout.print(f"     {escape(location)}")


def print_summary(ui: UIContext, items: Sequence[tuple[str, str]]) -> None:
    """Render a compact horizontal or stacked summary of label/value pairs."""
    if ui.quiet:
        return
    if ui.plain:
        ui.stdout.print("  " + "  |  ".join(f"{k}: {v}" for k, v in items))
        return
    if ui.is_compact:
        for k, v in items:
            ui.stdout.print(f"     [muted]{escape(k)}:[/muted] {escape(v)}")
    else:
        parts = [f"[muted]{escape(k)}:[/muted] {escape(v)}" for k, v in items]
        ui.stdout.print("     " + "    ".join(parts))


def print_next_steps(
    ui: UIContext,
    steps: Sequence[str],
    *,
    title: str = "Next steps",
    numbered: bool = False,
) -> None:
    if not steps:
        return
    print_section(ui, title)
    for idx, step in enumerate(steps, start=1):
        if ui.plain:
            prefix = f"  {idx}  " if numbered else "  "
            ui.stdout.print(f"{prefix}{step}")
        elif numbered:
            ui.stdout.print(f"     [muted]{idx}[/muted]  [command]{escape(step)}[/command]")
        else:
            ui.stdout.print(f"     [command]{escape(step)}[/command]")


def print_path_list(ui: UIContext, paths: Sequence[str]) -> None:
    if not paths or ui.quiet:
        return
    if ui.plain or ui.is_narrow:
        for item in paths:
            ui.stdout.print(f"     {item}")
        return
    ui.stdout.print(
        Columns(
            [Text(f"  {item}", style="muted") for item in paths],
            padding=(0, 2),
            expand=False,
        )
    )


def print_diff(ui: UIContext, diff_text: str) -> None:
    """Print unified diff with semantic colors (or clean plain text)."""
    if not diff_text:
        return
    for line in diff_text.splitlines():
        if ui.plain or ui.no_color:
            ui.stdout.print(line, soft_wrap=True)
            continue
        if line.startswith(("--- ", "+++ ")):
            style = "diff.header"
        elif line.startswith("@@"):
            style = "diff.hunk"
        elif line.startswith("+"):
            style = "diff.add"
        elif line.startswith("-"):
            style = "diff.del"
        else:
            style = ""
        ui.stdout.print(Text(line, style=style), soft_wrap=True)


# ---------------------------------------------------------------------------
# check report
# ---------------------------------------------------------------------------

_CHECK_CATEGORIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Project configuration",
        (
            "Manifest",
            "Template",
            "Generator",
            "Python",
            "Database",
            "uv.lock",
            "pyproject",
            "Environment",
        ),
    ),
    (
        "Django settings",
        ("Django", "Settings", "Production", "Security", "Middleware", "INSTALLED_APPS"),
    ),
    ("Application structure", ("Core project", "App ", "Starter apps", "URL", "Abstract", "Model")),
    ("Dashboard integration", ("Dashboard", "Navigation", "Appearance", "Component")),
    ("Authentication", ("Auth", "Account", "Login", "Landing")),
    ("Roles and permissions", ("Role", "Permission", "Group")),
    ("CRUD modules", ("CRUD", "Registry", "Table", "Export")),
    (
        "Static assets",
        ("labb", "CSS", "Static", "Tailwind", "package.json", "output.css", "Vendor"),
    ),
    (
        "AI documentation",
        ("Documentation", "Markdown", "Managed", "Unmanaged", "AGENTS", "Outdated"),
    ),
)


def _categorize_check_item(item: CheckItem) -> str:
    title = item.title
    lower = title.lower()
    for category, keywords in _CHECK_CATEGORIES:
        if any(kw.lower() in lower for kw in keywords):
            return category
    return "Project configuration"


def print_check_report(ui: UIContext, report: CheckReport, *, display_path: str) -> None:
    """Render grouped project health check output, preserving all diagnostic detail."""
    from lazy_lanzy.validator import STATUS_ERROR, STATUS_WARNING

    g = ui.glyphs
    if not ui.quiet:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print(f"{g.brand} Project health: {report.manifest.project_name}")
            ui.stdout.print(
                f"  Template: {report.manifest.template_id} {report.manifest.template_version}"
            )
            ui.stdout.print(f"  Path: {display_path}")
        else:
            ui.stdout.print(f"  [brand]{g.brand}[/brand]  [heading]Project health[/heading]")
            ui.stdout.print(
                f"     [muted]{escape(report.manifest.project_name)}  "
                f"{escape(report.manifest.template_id)} {escape(report.manifest.template_version)}  "
                f"{escape(display_path)}[/muted]"
            )
        ui.stdout.print()

        # Group real check items into categories
        grouped: dict[str, list[CheckItem]] = {}
        for item in report.items:
            cat = _categorize_check_item(item)
            grouped.setdefault(cat, []).append(item)

        for category, _ in _CHECK_CATEGORIES:
            cat_items = grouped.get(category)
            if not cat_items:
                continue
            has_err = any(i.status == STATUS_ERROR for i in cat_items)
            has_warn = any(i.status == STATUS_WARNING for i in cat_items)
            if has_err:
                glyph = f"[error]{g.err}[/error]" if not ui.plain else g.err
            elif has_warn:
                glyph = f"[warning]{g.warn}[/warning]" if not ui.plain else g.warn
            else:
                glyph = f"[success]{g.ok}[/success]" if not ui.plain else g.ok
            if ui.plain:
                ui.stdout.print(f"  {glyph} {category}")
            else:
                ui.stdout.print(f"  {glyph}  {escape(category)}")
            if ui.verbose:
                for item in cat_items:
                    sub_glyph = (
                        g.err
                        if item.status == STATUS_ERROR
                        else g.warn
                        if item.status == STATUS_WARNING
                        else g.ok
                    )
                    if ui.plain:
                        ui.stdout.print(f"      {sub_glyph} {item.title}")
                    else:
                        style = (
                            "error"
                            if item.status == STATUS_ERROR
                            else "warning"
                            if item.status == STATUS_WARNING
                            else "muted"
                        )
                        ui.stdout.print(
                            f"       [{style}]{sub_glyph} {escape(item.title)}[/{style}]"
                        )

    if report.errors:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print(f"Errors ({len(report.errors)})")
        else:
            ui.stdout.print(f"  [error.bold]Errors ({len(report.errors)})[/error.bold]")
        for item in report.errors:
            if ui.plain:
                ui.stdout.print(f"  {g.err} {item.title}")
                if item.detail:
                    ui.stdout.print(f"    {item.detail}")
                if item.hint:
                    ui.stdout.print(f"    Hint: {item.hint}")
            else:
                ui.stdout.print(
                    f"  [error]{g.err}[/error]  [heading]{escape(item.title)}[/heading]"
                )
                if item.detail:
                    ui.stdout.print(f"     {escape(item.detail)}")
                if item.hint:
                    ui.stdout.print(f"     [muted]Hint: {escape(item.hint)}[/muted]")

    if report.warnings:
        ui.stdout.print()
        label = "Warnings (strict mode treats these as failures)" if report.strict else "Warnings"
        if ui.plain:
            ui.stdout.print(f"{label} ({len(report.warnings)})")
        else:
            ui.stdout.print(
                f"  [warning.bold]{escape(label)} ({len(report.warnings)})[/warning.bold]"
            )
        for item in report.warnings:
            if ui.plain:
                ui.stdout.print(f"  {g.warn} {item.title}")
                if item.detail:
                    ui.stdout.print(f"    {item.detail}")
                if item.hint:
                    ui.stdout.print(f"    Hint: {item.hint}")
            else:
                ui.stdout.print(
                    f"  [warning]{g.warn}[/warning]  [heading]{escape(item.title)}[/heading]"
                )
                if item.detail:
                    ui.stdout.print(f"     {escape(item.detail)}")
                if item.hint:
                    ui.stdout.print(f"     [muted]Hint: {escape(item.hint)}[/muted]")

    ui.stdout.print()
    print_rule(ui)
    ui.stdout.print()
    passed = len(report.passed_items)
    summary = f"passed: {passed} | warnings: {len(report.warnings)} | errors: {len(report.errors)}"
    if report.strict:
        summary += " | mode: strict"

    if report.ok:
        if ui.plain:
            ui.stdout.print(f"{g.ok} PASS {summary}")
        else:
            ui.stdout.print(
                f"  [success.bold]{g.ok}[/success.bold]  [success.bold]PASS[/success.bold]  "
                f"Validation passed"
            )
            ui.stdout.print(f"     [muted]{escape(summary)}[/muted]")
    else:
        if ui.plain:
            ui.stdout.print(f"{g.err} FAIL {summary}")
        else:
            ui.stdout.print(
                f"  [error.bold]{g.err}[/error.bold]  [error.bold]FAIL[/error.bold]  "
                f"Project validation failed"
            )
            ui.stdout.print(f"     [muted]{escape(summary)}[/muted]")


# ---------------------------------------------------------------------------
# templates
# ---------------------------------------------------------------------------


def print_templates(
    ui: UIContext,
    available: Sequence[TemplateSpec],
    planned: Sequence[TemplateSpec],
) -> None:
    """Render available and planned templates clearly."""
    g = ui.glyphs
    ui.stdout.print()
    if ui.plain:
        ui.stdout.print(f"{g.brand} Available templates")
    else:
        ui.stdout.print(f"  [brand]{g.brand}[/brand]  [heading]Available templates[/heading]")

    if available:
        ui.stdout.print()
        for spec in available:
            py_list = ", ".join(spec.python_versions) or "-"
            db_list = ", ".join(spec.databases) or "-"
            if ui.plain:
                ui.stdout.print(f"  {spec.id} (v{spec.version})  Available")
                ui.stdout.print(f"    {spec.description}")
                ui.stdout.print(f"    Python: {py_list}  |  Database: {db_list}")
            else:
                ui.stdout.print(
                    f"    [success.bold]{escape(spec.id)}[/success.bold]  "
                    f"[muted]v{escape(spec.version)}[/muted]  "
                    f"[success]Available[/success]"
                )
                ui.stdout.print(f"    [muted]{escape(spec.description)}[/muted]")
                ui.stdout.print(
                    f"    [muted]Python: {escape(py_list)}  ·  Database: {escape(db_list)}[/muted]"
                )
            for step in spec.post_generation_steps:
                optional = "optional" if step.optional else "required"
                network = ", requires network" if step.requires_network else ""
                if ui.plain:
                    ui.stdout.print(
                        f"    {spec.id} post-generation step: {step.id} "
                        f"({optional}{network}) - {step.description}"
                    )
                else:
                    ui.stdout.print(
                        f"    [muted]{escape(spec.id)} post-generation step: "
                        f"{escape(step.id)} ({optional}{network}) - "
                        f"{escape(step.description)}[/muted]"
                    )
    else:
        print_warning(ui, "No templates are available in this installation.")

    if planned:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print("Roadmap - planned presets, NOT available in this release")
        else:
            ui.stdout.print(
                "  [warning.bold]Roadmap - planned presets, NOT available in this release[/warning.bold]"
            )
        ui.stdout.print()
        col_w = max(len(spec.id) for spec in planned) + 4
        for spec in planned:
            if ui.plain or ui.is_narrow:
                ui.stdout.print(f"    {spec.id}  (not available) - {spec.title}")
            else:
                pad = " " * max(2, col_w - len(spec.id))
                ui.stdout.print(
                    f"    [muted]{escape(spec.id)}[/muted]{pad}"
                    f"[warning]not available[/warning]  [muted]{escape(spec.title)}[/muted]"
                )
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print(
                f"These roadmap presets cannot be selected yet. "
                f"Use --template {config.DEFAULT_TEMPLATE} for a working template."
            )
        else:
            ui.stdout.print(
                f"  [warning]These roadmap presets cannot be selected yet.[/warning] "
                f"Use [command]--template {escape(config.DEFAULT_TEMPLATE)}[/command] "
                f"for a working template."
            )

    if not ui.quiet:
        print_next_steps(
            ui,
            [f"lazy-lanzy init my-app --template {config.DEFAULT_TEMPLATE}"],
            title="Create a project",
        )


# ---------------------------------------------------------------------------
# docs
# ---------------------------------------------------------------------------


def print_docs_report(
    ui: UIContext,
    plan: DocsPlan,
    *,
    manifest: Manifest,
    display_path: str,
    preview: bool,
    diff: bool,
    written: list[DocPlanEntry],
) -> None:
    """Render documentation refresh summary, diffs, and conflict notices."""
    from lazy_lanzy.docs_generator import (
        STATUS_CONFLICT,
        STATUS_CREATE,
        STATUS_SKIP,
        STATUS_UNCHANGED,
        STATUS_UPDATE,
    )

    g = ui.glyphs
    mode = "preview (no files written)" if preview else "apply"

    if not ui.quiet:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print(f"{g.brand} Documentation refresh ({mode})")
            ui.stdout.print(f"  Project: {manifest.project_title} ({manifest.project_name})")
            ui.stdout.print(f"  Path: {display_path}")
        else:
            ui.stdout.print(f"  [brand]{g.brand}[/brand]  [heading]Documentation refresh[/heading]")
            ui.stdout.print(
                f"     [muted]{escape(manifest.project_title)} ({escape(manifest.project_name)})  "
                f"·  {escape(display_path)}  ·  {mode}[/muted]"
            )
        ui.stdout.print()

    create_label = "Would create" if preview else "Create"
    update_label = "Would update" if preview else "Update"
    pending = plan.pending
    if pending and not ui.quiet:
        heading = (
            f"Proposed changes ({len(pending)} file(s))"
            if preview
            else f"Changes ({len(pending)} file(s))"
        )
        if ui.plain:
            ui.stdout.print(heading)
        else:
            ui.stdout.print(f"  [heading]{heading}[/heading]")
        for entry in pending:
            if entry.status == STATUS_CREATE:
                if ui.plain:
                    ui.stdout.print(f"  + {create_label} {entry.spec.path}")
                else:
                    ui.stdout.print(
                        f"    [success]+ {create_label}[/success] {escape(entry.spec.path)}"
                    )
            else:
                if ui.plain:
                    ui.stdout.print(f"  ~ {update_label} {entry.spec.path} (managed block refresh)")
                else:
                    ui.stdout.print(
                        f"    [warning]~ {update_label}[/warning] {escape(entry.spec.path)} "
                        f"[muted](managed block refresh)[/muted]"
                    )
        ui.stdout.print()

    if plan.skipped and not ui.quiet:
        if ui.plain:
            ui.stdout.print(f"Skipped ({len(plan.skipped)}) - not managed by lazy-lanzy")
            for entry in plan.skipped:
                ui.stdout.print(f"  - {entry.spec.path}: {entry.message}")
        else:
            ui.stdout.print(
                f"  [muted]Skipped ({len(plan.skipped)}) - not managed by lazy-lanzy[/muted]"
            )
            for entry in plan.skipped:
                ui.stdout.print(
                    f"    [muted]- {escape(entry.spec.path)}: {escape(entry.message)}[/muted]"
                )
        ui.stdout.print()

    if plan.conflicts:
        if ui.plain:
            ui.stdout.print(f"Conflicts ({len(plan.conflicts)}) - left untouched")
            for entry in plan.conflicts:
                ui.stdout.print(f"  {g.err} {entry.spec.path}: {entry.message}")
        else:
            ui.stdout.print(
                f"  [error.bold]Conflicts ({len(plan.conflicts)}) - left untouched[/error.bold]"
            )
            for entry in plan.conflicts:
                ui.stdout.print(
                    f"    [error]{g.err} {escape(entry.spec.path)}: {escape(entry.message)}[/error]"
                )
            ui.stdout.print(
                "    [muted]Fix the marker problem in each conflicting file manually, "
                "then re-run `lazy-lanzy docs`.[/muted]"
            )
        ui.stdout.print()

    if diff and plan.pending:
        if ui.plain:
            ui.stdout.print("Unified diff")
        else:
            ui.stdout.print("  [heading]Unified diff[/heading]")
        ui.stdout.print()
        for entry in plan.pending:
            diff_text = entry.unified_diff()
            if diff_text:
                print_diff(ui, diff_text)
                ui.stdout.print()

    create_count = sum(1 for entry in plan.entries if entry.status == STATUS_CREATE)
    update_count = sum(1 for entry in plan.entries if entry.status == STATUS_UPDATE)
    unchanged_count = sum(1 for entry in plan.entries if entry.status == STATUS_UNCHANGED)
    skip_count = sum(1 for entry in plan.entries if entry.status == STATUS_SKIP)
    conflict_count = sum(1 for entry in plan.entries if entry.status == STATUS_CONFLICT)
    counts = (
        f"{create_count} to create, {update_count} to update, "
        f"{unchanged_count} unchanged, {skip_count} skipped, {conflict_count} conflicts"
    )

    if preview:
        if ui.plain:
            ui.stdout.print(f"Dry run: no files were written ({counts}).")
        else:
            ui.stdout.print(
                f"  [accent.bold]{g.info}[/accent.bold]  Dry run: no files were written "
                f"[muted]({counts})[/muted]."
            )
    elif written:
        written_creates = sum(1 for entry in written if entry.status == STATUS_CREATE)
        written_updates = sum(1 for entry in written if entry.status == STATUS_UPDATE)
        msg = (
            f"Documentation refreshed: {written_creates} created, {written_updates} updated, "
            f"{unchanged_count} unchanged, {skip_count} skipped, {conflict_count} conflicts."
        )
        print_success(ui, msg)
    else:
        print_success(ui, f"Documentation is up to date. ({counts}).")

    if conflict_count:
        if ui.plain:
            ui.stdout.print(
                f"Action needed: {conflict_count} conflicting file(s) were left untouched; "
                "resolve them manually and re-run."
            )
        else:
            ui.stdout.print(
                f"  [error.bold]{g.err}[/error.bold]  [error]Action needed:[/error] "
                f"{conflict_count} conflicting file(s) were left untouched; "
                "resolve them manually and re-run."
            )


# ---------------------------------------------------------------------------
# upgrade
# ---------------------------------------------------------------------------


def print_upgrade_summary(
    ui: UIContext,
    plan: Upgrade,
    *,
    current_version: str,
    target_version: str,
    diff: bool = False,
) -> None:
    """Render an offline upgrade plan summary and optional syntax-highlighted diff."""
    import difflib

    from lazy_lanzy.upgrade import MANIFEST

    migrations = [rel for rel in plan.updates if "/migrations/" in rel]
    new_files = [rel for rel in plan.updates if plan.originals.get(rel) is None]

    if not ui.quiet:
        print_configuration(
            ui,
            "Project upgrade",
            [
                ("Current version", current_version),
                ("Target version", target_version),
            ],
        )
        print_section(ui, "Changes")
        if ui.plain:
            ui.stdout.print(f"  {len(plan.updates):>3}  Files to update")
            ui.stdout.print(f"  {len(plan.conflicts):>3}  Customized files requiring review")
            ui.stdout.print(f"  {len(migrations):>3}  Database migrations")
        else:
            ui.stdout.print(f"     [heading]{len(plan.updates):>3}[/heading]  Files to update")
            ui.stdout.print(
                f"     [warning.bold]{len(plan.conflicts):>3}[/warning.bold]  "
                "Customized files requiring review"
            )
            ui.stdout.print(f"     [heading]{len(migrations):>3}[/heading]  Database migrations")

    if plan.conflicts:
        ui.stdout.print()
        print_warning(ui, "Upgrade requires attention")
        for rel in plan.conflicts:
            reason = plan.reasons.get(rel, "documentation markers or missing file")
            if ui.plain:
                ui.stdout.print(f"  Review {rel} ({reason})")
            else:
                ui.stdout.print(
                    f"     [warning]{escape(rel)}[/warning]  [muted]({escape(reason)})[/muted]"
                )
    elif plan.updates:
        if ui.verbose or new_files or migrations:
            ui.stdout.print()
            for rel in [*plan.updates]:
                tag = "new" if rel in new_files else "update"
                if ui.plain:
                    ui.stdout.print(f"  Update {rel}")
                else:
                    style = "success" if tag == "new" else "muted"
                    ui.stdout.print(f"     [{style}]{tag:<6}[/{style}]  {escape(rel)}")
        elif not ui.quiet:
            ui.stdout.print()
            for rel in plan.updates:
                if ui.plain:
                    ui.stdout.print(f"  Update {rel}")
                else:
                    ui.stdout.print(f"     [muted]Update {escape(rel)}[/muted]")
    else:
        ui.stdout.print()
        print_success(ui, f"Project is already up to date ({target_version}).")

    if diff:
        ui.stdout.print()
        for rel in [*plan.conflicts, *plan.updates]:
            if rel == MANIFEST:
                continue
            before = (plan.originals.get(rel) or b"").decode(errors="replace")
            after = plan.candidates[rel].decode()
            diff_lines = list(
                difflib.unified_diff(
                    before.splitlines(),
                    after.splitlines(),
                    rel,
                    rel + " (proposed)",
                    lineterm="",
                )
            )
            if diff_lines:
                print_diff(ui, "\n".join(diff_lines))
                ui.stdout.print()

    if plan.conflicts and not ui.quiet:
        ui.stdout.print()
        if ui.plain:
            ui.stdout.print("No files have been changed.")
        else:
            ui.stdout.print("  [muted]No files have been changed.[/muted]")
        print_next_steps(
            ui,
            ["lazy-lanzy upgrade --diff", "lazy-lanzy upgrade --guide"],
        )


# ---------------------------------------------------------------------------
# add crud
# ---------------------------------------------------------------------------


def print_crud_summary(
    ui: UIContext,
    *,
    module: str,
    model: str,
    table: dict,
    files: Sequence[str],
    dry_run: bool,
    root: Path,
) -> None:
    """Render clean CRUD module generation output with actual permissions."""
    import re

    label = re.sub(r"(?<!^)(?=[A-Z])", " ", model).lower()
    model_perm = model.lower()
    url_display = f"/{module}/ (or /dashboard/{module}/ in public landing mode)"

    if not ui.quiet:
        print_configuration(
            ui,
            "Generate CRUD module",
            [
                ("Module", module),
                ("Model", model),
                ("URL", url_display),
                ("Navigation", "Workspace"),
            ],
        )

        if dry_run:
            print_configuration(
                ui,
                "Module settings",
                [
                    ("Migrations", f"CreateModel {model}, AlterModelOptions (export)"),
                    ("Display", table["DISPLAY"]),
                    ("Status", table["ACTIVE_FIELD"] or "None"),
                    *(
                        (key, ", ".join(table[key]) or "None")
                        for key in ("COLUMNS", "SEARCH", "FILTERS", "SORT", "EXPORT_FIELDS")
                    ),
                ],
            )
            print_section(ui, "Permissions")
            for action in ("view", "add", "change", "delete", "export"):
                ui.stdout.print(f"  {module}.{action}_{model_perm}")
        print_section(ui, "Preview" if dry_run else "Generated")
        groups = [
            (
                "Model and migrations",
                any(f.endswith(("/models.py", "/0001_initial.py")) for f in files),
            ),
            ("Forms and validation", any(f.endswith("/forms.py") for f in files)),
            ("Views and routes", any(f.endswith(("/views.py", "/urls.py")) for f in files)),
            ("Tables and modal dialogs", any(f.endswith("/list.html") for f in files)),
            ("Permissions and CSV export", any(f.endswith("/0002_export.py") for f in files)),
            ("Navigation registration", "config/crud.json" in files),
            ("Automated tests", any(f.startswith("tests/test_crud_") for f in files)),
        ]
        g = ui.glyphs
        for step_label, present in groups:
            if not present:
                continue
            if ui.plain:
                ui.stdout.print(f"  {g.ok} {step_label}")
            else:
                ui.stdout.print(f"  [success]{g.ok}[/success]  {escape(step_label)}")

        if ui.verbose or dry_run:
            ui.stdout.print()
            for item in files:
                ui.stdout.print(
                    f"     [muted]{escape(item)}[/muted]" if not ui.plain else f"  {item}"
                )

    ui.stdout.print()
    if dry_run:
        print_warning(ui, "Preview only. No files written.")
    else:
        title = module.replace("_", " ").title()
        print_success(ui, f"{title} module created.")
        print_next_steps(
            ui,
            [
                "uv run python manage.py migrate",
                "lazy-lanzy docs",
                "lazy-lanzy check --strict",
            ],
        )
        if not ui.quiet:
            print_section(ui, "Permissions")
            perms = [
                f"{module}.view_{model_perm}",
                f"{module}.add_{model_perm}",
                f"{module}.change_{model_perm}",
                f"{module}.delete_{model_perm}",
                f"{module}.export_{model_perm}",
            ]
            for perm in perms:
                if ui.plain:
                    ui.stdout.print(f"  {perm}")
                else:
                    ui.stdout.print(f"     [muted]{escape(perm)}[/muted]")
            ui.stdout.print()
            if ui.plain:
                ui.stdout.print(
                    f"Grant {label} permissions in Django admin and restart the server."
                )
            else:
                ui.stdout.print(
                    f"  [muted]Grant {escape(label)} permissions in Django admin and "
                    "restart the server.[/muted]"
                )
