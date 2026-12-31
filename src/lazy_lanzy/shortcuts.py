"""Short console entry points for the current Django project's management commands."""

import subprocess
import sys
from pathlib import Path

COMMANDS = {
    "uvm": "makemigrations",
    "uvmi": "migrate",
    "uvsu": "createsuperuser",
    "uvr": "runserver",
    "uvc": "check",
    "uvt": "test",
    "uvsh": "shell",
    "uvdb": "dbshell",
    "uvsm": "showmigrations",
    "uvsq": "sqlmigrate",
    "uvcs": "collectstatic",
    "uvdu": "dumpdata",
    "uvlo": "loaddata",
    "uvpw": "changepassword",
}


def shortcuts() -> None:
    """List Django shortcuts installed alongside Lazy-Lanzy."""
    print("Django shortcuts   |   from the directory containing manage.py")
    print("uvd <command> [args]   uv run python manage.py <command> [args]")
    for alias, command in COMMANDS.items():
        print(f"{alias:5} {command}")
    print("Examples   uvm orders   |   uvmi --plan   |   uvr 8080   |   uvd help")


def main() -> int:
    name = Path(sys.argv[0]).name.lower().removesuffix(".exe").removesuffix("-script.py")
    args = sys.argv[1:]
    if name == "uvd":
        if not args:
            shortcuts()
            return 0
    elif name in COMMANDS:
        args = [COMMANDS[name], *args]
    else:
        print("Unknown shortcut. Run lazy-lanzy shortcuts.", file=sys.stderr)
        return 2

    if not Path("manage.py").is_file():
        print("No manage.py here. Change to your Django project directory.", file=sys.stderr)
        return 2
    try:
        # Inherit all streams for interactive prompts, shells and redirected output.
        return subprocess.run(["uv", "run", "python", "manage.py", *args], check=False).returncode
    except FileNotFoundError:
        print("Cannot find uv. Install uv and add it to PATH.", file=sys.stderr)
        return 127
    except KeyboardInterrupt:
        return 130
