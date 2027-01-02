"""Read-only dashboard inspection. Browser dependencies are imported only on request."""

import os
import re
import shutil
import textwrap
from importlib.resources import files
from urllib.parse import urlsplit

from .errors import LazyLanzyError
from .inspection import load_manifest
from .workspace import PAGES, WIDTHS

VIEWPORTS = (320, 360, 375, 768, 959, 960, 1024, 1199, 1200, 1366, 1440, 1920, 2560, 3440)
DEFAULT_URL = "http://127.0.0.1:8000/components/"
FIXES = {
    "page.overflow": "Remove fixed minimum widths. Confine wide tables to a labeled scroll region.",
    "workspace.header": "Align the header and main content in the same workspace.",
    "workspace.width": "Use the page preset and a single gutter after the visible rail.",
    "workspace.alignment": "Apply the saved alignment inside the workspace.",
    "workspace.whitespace": "Review large margins against the purpose of the page.",
    "metric.overlap": "Keep the icon in the header above the value.",
    "metric.clipping": "Let the grid shed a column or provide a focusable full-value scroller.",
    "metric.currency": "Keep the currency marker and amount together on one line.",
    "control.unreachable": "Keep enabled controls inside the viewport or a reachable scroll region.",
    "control.name": "Provide an associated label or accessible name.",
    "filters.alignment": "Align control bottoms and wrap whole label and input pairs.",
    "table.compression": "Review column spacing and move secondary information into details.",
    "table.scroll": "Give the table its own named keyboard-focusable scroll region.",
    "form.width": "Use the constrained form layout.",
}


def record(rule, component, evidence, fix, severity="error", viewport=None, sidebar=None):
    return dict(
        rule_id=rule,
        component=component,
        severity=severity,
        viewport=viewport,
        sidebar=sidebar,
        evidence=evidence,
        fix=fix,
    )


def static_checks(root, report):
    from .ui_commands import findings

    if not load_manifest(root).dashboard:
        raise ValueError("dashboard required")
    warnings = set()
    for issue in findings(root, warnings):
        path, _, reason = issue.partition(": ")
        if not reason:
            path, reason = "dashboard", issue
        rule = "static.asset" if "missing" in reason else "static.convention"
        if "workspace" in reason or "page-type" in reason:
            rule = "static.workspace"
        elif "metric" in reason or "currency" in reason:
            rule = "static.metric"
        # Keep arbitrary template values and editor paths out of shareable reports.
        reason = re.sub(
            r"(unsupported (?:workspace-width|page-type|metric \w+|[\w.-]+ variant)) .*",
            r"\1",
            reason,
        )
        report["findings"].append(
            record(
                rule, path, {"check": reason}, "Review this declaration with lazy-lanzy ui check."
            )
        )
    for warning in sorted(warnings):
        path, _, reason = warning.partition(": ")
        report["findings"].append(
            record(
                "static.dynamic",
                path,
                {"check": reason},
                "Verify this choice in a rendered page.",
                "warning",
            )
        )


def origin(url):
    try:
        parsed = urlsplit(url)
        if (
            parsed.scheme in {"http", "https"}
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and parsed.username is None
            and parsed.password is None
            and "\\" not in url
            and not any(ord(c) < 32 for c in url)
        ):
            return (
                parsed.scheme,
                parsed.hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
            )
    except ValueError:
        pass
    return None


def capture(page, report, responsive, on_failure=None):
    script = files("lazy_lanzy").joinpath("audit.js").read_text(encoding="utf8")
    page.add_style_tag(
        content="*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}"
    )
    page.evaluate("""()=>{const library=document.querySelector('details#metric-library');
        if(library) library.open=true;}""")
    for width in VIEWPORTS if responsive else (1440,):
        page.set_viewport_size({"width": width, "height": 900})
        rails = ("expanded", "collapsed") if responsive and width >= 960 else (None,)
        for rail in rails:
            sample = page.evaluate(script, dict(pages=PAGES, widths=WIDTHS, rail=rail))
            issues = sample.pop("issues")
            report["measurements"].append(sample)
            for rule, component, evidence in issues:
                level = (
                    "warning"
                    if rule in {"filters.alignment", "table.compression", "workspace.whitespace"}
                    else "error"
                )
                report["findings"].append(
                    record(rule, component, evidence, FIXES[rule], level, width, sample["sidebar"])
                )
            if issues and on_failure:
                on_failure(page, sample, issues)


def browse(report, url, state, responsive):
    target = origin(url)
    if not target:
        return "Use a loopback HTTP(S) URL without credentials."
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        return "Install lazy-lanzy[audit] and run playwright install chromium."
    try:
        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel=os.environ.get("PLAYWRIGHT_CHANNEL") or None)
            except Error:
                return "Chromium unavailable. Run playwright install chromium or set PLAYWRIGHT_CHANNEL."
            try:
                context = browser.new_context(
                    storage_state=str(state) if state else None,
                    reduced_motion="reduce",
                    service_workers="block",
                    accept_downloads=False,
                )
                context.set_default_timeout(10000)

                # Do not follow redirects automatically. Every hop must match the test origin.
                def route_local(route):
                    request = route.request
                    if origin(request.url) != target or request.method not in {"GET", "HEAD"}:
                        route.abort()
                        return
                    try:
                        response = route.fetch(max_redirects=0, timeout=10000)
                        if 300 <= response.status < 400 and response.status != 304:
                            route.abort()
                        else:
                            route.fulfill(response=response)
                    except Error:
                        route.abort()

                context.route("**/*", route_local)
                context.route_web_socket("**/*", lambda socket: socket.close())
                page = context.new_page()
                response = page.goto(url, wait_until="load", timeout=15000)
                if not response or not response.ok or origin(page.url) != target:
                    return "Local page unavailable or denied. Check the URL and test account."
                if not page.locator(".dash-workspace #dashboard-main").is_visible():
                    return "Expected a rendered dashboard. Check the URL and test sign-in."
                if not page.locator(".dash-workspace[data-effective]").count():
                    return "Workspace sizing did not initialize. Check the v0.7.14 shell and static assets."
                capture(page, report, responsive)
            finally:
                browser.close()
    except (Error, OSError, ValueError, TypeError, AttributeError, KeyError):
        return "Browser audit interrupted. Check the local server, direct URL and test sign-in."
    return None


def run(path, *, browser=False, responsive=False, url=DEFAULT_URL, storage_state=None):
    mode = "responsive" if responsive else "browser" if browser else "static"
    report = dict(schema_version=1, mode=mode, findings=[], measurements=[], skipped=[])
    failure = None
    try:
        static_checks(path.resolve(), report)
    except (OSError, LazyLanzyError, ValueError, TypeError, RuntimeError):
        failure = "Choose a readable generated dashboard with lazy-lanzy ui audit --path."
    if not failure and (browser or responsive):
        failure = browse(report, url, storage_state, responsive)
    elif not failure and (storage_state or url != DEFAULT_URL):
        failure = "Specify --browser or --responsive to inspect a local URL."
    skipped = report["skipped"]
    if failure:
        skipped.append(dict(check=mode, reason=failure))
    elif mode == "browser":
        skipped.append(
            dict(
                check="responsive",
                reason="Single viewport requested. Use --responsive for all widths.",
            )
        )
    elif mode == "static":
        skipped.append(
            dict(check="browser", reason="Not requested. Use --browser or --responsive.")
        )
    if report["measurements"]:
        for group in ("metrics", "filters", "tables", "controls", "forms"):
            if not any(m[group] for m in report["measurements"]):
                skipped.append(dict(check=group, reason="No visible examples on this page."))
    skipped.append(
        dict(
            check="human-review",
            reason="Review hierarchy, spacing, motion and keyboard flow manually.",
        )
    )
    errors = sum(item["severity"] == "error" for item in report["findings"])
    report["summary"] = dict(
        errors=errors,
        warnings=len(report["findings"]) - errors,
        samples=len(report["measurements"]),
    )
    report["status"] = "incomplete" if failure else "failed" if errors else "passed"
    report["ok"] = report["status"] == "passed"
    return report


def render(report):
    counts = report["summary"]
    lines = [
        f"UI audit ({report['mode']}) - {report['status'].upper()}",
        f"{counts['errors']} errors, {counts['warnings']} warnings, {counts['samples']} browser samples",
    ]
    for sample in report["measurements"]:
        lines.append(
            f"{sample['viewport']}px {sample['sidebar']} - {sample['preset']} {sample['effective_width']}px"
        )
    for item in report["findings"]:
        where = f" {item['viewport']}px {item['sidebar']}" if item["viewport"] else ""
        lines.append(f"{item['severity']} {item['rule_id']}{where} {item['component']}")
        lines.append(" ".join(f"{k}={v}" for k, v in item["evidence"].items()))
        lines.append(item["fix"])
    for skip in report["skipped"]:
        lines.append(f"Skipped {skip['check']} - {skip['reason']}")
    width = max(20, min(100, shutil.get_terminal_size().columns))
    return "\n".join(textwrap.fill(line, width) for line in lines)
