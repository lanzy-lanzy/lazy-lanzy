"""Brand headers and root welcome screen for Lazy-Lanzy."""

from __future__ import annotations

from rich.markup import escape

from lazy_lanzy import __version__
from lazy_lanzy.ui.console import UIContext


def print_header(
    ui: UIContext,
    subtitle: str | None = None,
    *,
    compact: bool = False,
) -> None:
    """Render the Lazy-Lanzy brand header (suppressed in --plain / --quiet)."""
    if not ui.show_branding:
        return
    g = ui.glyphs
    ui.stdout.print()
    if compact:
        if subtitle:
            ui.stdout.print(
                f"  [brand]{g.brand}[/brand]  [heading]{escape(subtitle)}[/heading]  "
                f"[muted]Lazy-Lanzy v{escape(__version__)}[/muted]"
            )
        else:
            ui.stdout.print(
                f"  [brand]{g.brand}[/brand]  [heading]Lazy-Lanzy[/heading]  "
                f"[muted]v{escape(__version__)}[/muted]"
            )
        return

    ui.stdout.print(
        f"  [brand]{g.brand}[/brand]  [heading]Lazy-Lanzy[/heading]  "
        f"[muted]v{escape(__version__)}[/muted]"
    )
    if subtitle:
        ui.stdout.print()
        ui.stdout.print(f"     [muted]{escape(subtitle)}[/muted]")


def _print_command_group(ui: UIContext, title: str, rows: list[tuple[str, str]]) -> None:
    ui.stdout.print()
    ui.stdout.print(f"  [heading]{escape(title)}[/heading]")
    ui.stdout.print()
    col_width = max(len(cmd) for cmd, _ in rows) + 3
    for cmd, desc in rows:
        if ui.is_narrow:
            ui.stdout.print(f"    [command]{escape(cmd)}[/command]")
            ui.stdout.print(f"      [muted]{escape(desc)}[/muted]")
        else:
            pad = " " * max(2, col_width - len(cmd))
            ui.stdout.print(
                f"    [command]{escape(cmd)}[/command]{pad}[muted]{escape(desc)}[/muted]"
            )


def print_welcome(ui: UIContext) -> None:
    """Render the root welcome screen when `lazy-lanzy` is invoked with no subcommand."""
    if ui.plain:
        ui.stdout.print(f"Lazy-Lanzy v{__version__} - Build Django applications faster.")
        ui.stdout.print("")
        ui.stdout.print("Get started:")
        ui.stdout.print("  lazy-lanzy init my-app       Create a new application")
        ui.stdout.print("  lazy-lanzy templates         Explore available templates")
        ui.stdout.print("  lazy-lanzy components        Inspect feature dependencies")
        ui.stdout.print("")
        ui.stdout.print("Manage your application:")
        ui.stdout.print("  lazy-lanzy add               Choose a module, page or widget")
        ui.stdout.print("  lazy-lanzy add crud          Generate a CRUD module")
        ui.stdout.print("  lazy-lanzy check             Validate a project")
        ui.stdout.print("  lazy-lanzy docs              Refresh documentation")
        ui.stdout.print("  lazy-lanzy upgrade           Upgrade an existing project")
        ui.stdout.print("")
        ui.stdout.print("Learn more:")
        ui.stdout.print("  lazy-lanzy --help            View all commands")
        ui.stdout.print("  lazy-lanzy init --help       View initialization options")
        return

    print_header(ui, "Build Django applications faster.")
    _print_command_group(
        ui,
        "Get started",
        [
            ("lazy-lanzy init my-app", "Create a new application"),
            ("lazy-lanzy templates", "Explore available templates"),
            ("lazy-lanzy components", "Inspect feature dependencies"),
        ],
    )
    _print_command_group(
        ui,
        "Manage your application",
        [
            ("lazy-lanzy add", "Choose a module, page or widget"),
            ("lazy-lanzy add crud", "Generate a CRUD module"),
            ("lazy-lanzy check", "Validate a project"),
            ("lazy-lanzy docs", "Refresh documentation"),
            ("lazy-lanzy upgrade", "Upgrade an existing project"),
        ],
    )
    _print_command_group(
        ui,
        "Learn more",
        [
            ("lazy-lanzy --help", "View all commands"),
            ("lazy-lanzy init --help", "View initialization options"),
        ],
    )
    ui.stdout.print()
