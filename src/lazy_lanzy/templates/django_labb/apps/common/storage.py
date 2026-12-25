"""Development static files storage with automatic mtime cache-busting."""

from __future__ import annotations

from pathlib import Path

from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import StaticFilesStorage


class DevCacheBustingStaticFilesStorage(StaticFilesStorage):
    """Append a file mtime query parameter to static URLs in development.

    Django's development static server emits ``Last-Modified`` without a
    ``Cache-Control`` header, which allows browsers to heuristically cache
    rebuilt stylesheets like ``static/css/output.css``. Appending ``?v=<mtime>``
    forces the browser to fetch the freshly compiled labb/Tailwind/daisyUI CSS
    on the first load after every build without requiring a hard refresh.
    """

    def url(self, name: str | None) -> str:
        base_url = super().url(name)
        if not name:
            return base_url

        found_path = finders.find(name)
        if isinstance(found_path, str):
            try:
                mtime_ns = Path(found_path).stat().st_mtime_ns
            except OSError:
                return base_url
            separator = "&" if "?" in base_url else "?"
            return f"{base_url}{separator}v={mtime_ns}"
        return base_url
