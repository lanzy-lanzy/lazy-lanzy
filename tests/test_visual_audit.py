"""CLI contracts and reproducible visual evidence from a synthetic local page."""

import json
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from typer.testing import CliRunner

from lazy_lanzy import audit, cli, config
from lazy_lanzy.generator import generate_project
from lazy_lanzy.workspace import PAGES, WIDTHS

runner = CliRunner()


@pytest.fixture()
def root(tmp_path):
    return generate_project(
        config.InitOptions(
            project=config.validate_project_name("studio"), output_dir=tmp_path, dashboard=True
        )
    ).destination


def invoke(root, *options, code=0):
    result = runner.invoke(cli.app, ["ui", "audit", "--path", str(root), *options, "--json"])
    assert result.exit_code == code, (result.output, result.exception)
    return json.loads(result.stdout)


def test_static_without_execution(root, monkeypatch):
    monkeypatch.setattr(audit, "browse", lambda *args: pytest.fail("unexpected browser"))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    report = invoke(root)
    assert report["ok"] and report["skipped"][0]["check"] == "browser"
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    sample = root / "templates/custom.html"
    sample.write_text('<div data-workspace-width="{{ width }}"></div>')
    assert invoke(root)["findings"][0]["rule_id"] == "static.dynamic"
    sample.write_text('<div data-workspace-width="SECRET"></div>')
    broken = invoke(root, code=1)
    assert "SECRET" not in json.dumps(broken)
    assert broken["findings"][0]["rule_id"] == "static.workspace"
    assert invoke(root.parent, code=2)["status"] == "incomplete"


def test_terminal(root, monkeypatch):
    monkeypatch.setenv("COLUMNS", "30")
    monkeypatch.setenv("CI", "1")
    result = runner.invoke(cli.app, ["ui", "audit", "-p", str(root)])
    assert result.exit_code == 0
    assert "Skipped browser" in result.output and "\x1b" not in result.output
    assert max(map(len, result.output.splitlines())) <= 30


def test_unavailable_and_local_only(root, monkeypatch):
    for url in (
        "https://example.com",
        "file:///tmp/data",
        "http://127.0.0.1.example.org",
        "http://admin@localhost",
        "http://localhost:bad",
        "http://localhost\\@remote.test",
    ):
        assert audit.origin(url) is None
    assert audit.origin("http://[::1]:8123/") == ("http", "::1", 8123)
    for flags in (
        ("--url", "http://localhost:9876/"),
        ("--responsive", "--url", "https://remote.invalid"),
    ):
        report = invoke(root, *flags, code=2)
        assert not report["ok"] and report["skipped"]
    import sys

    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    assert "playwright install" in invoke(root, "--browser", code=2)["skipped"][0]["reason"]


HTML = """<!doctype html>
<html lang="en" data-theme="light" data-enhanced="true" data-dashboard-style="minimalist">
<meta charset="utf-8"><title>Visual QA fixture</title>
<link href="/dashboard.css" rel="stylesheet">
<link href="/metrics.css" rel="stylesheet">
<link href="/workspace.css" rel="stylesheet">
<style>
*{box-sizing:border-box}body,h1,h2{margin:0}
table{width:100%;border-collapse:collapse}button,input{font:inherit}
.dash-sidebar a{text-decoration:none}.dash-top{justify-content:space-between}
.grid-scroll{margin-top:16px}.dash-table th{text-align:left}
.dash-table th:last-child{text-align:right}
.metric-card svg{width:18px;height:18px}
</style>
<body><div class="dash-shell" data-workspace="example">
<aside class="dash-sidebar"><div class="dash-brand"><span class="dash-mark">S</span>
<strong class="dash-label">Studio</strong></div>
<nav><a aria-current="page"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor">
<rect x="1" y="1" width="14" height="14" rx="2"/><path d="M6 1v14m0-7h9"/></svg>
<span class="dash-label">Overview</span></a></nav></aside>
<div class="dash-workspace" data-workspace-default="adaptive" data-layouts='LAYOUTS'>
<header class="dash-top"><span>Workspace / Overview</span><span class="dash-mark">S</span></header>
<main id="dashboard-main" data-page-type="dashboard">
<div class="dash-heading"><h1>Overview</h1></div>
<div class="metric-filters"><label>Report date<input type="date"></label><button>Apply</button></div>
<div class="metric-grid">
<article class="dash-stat metric-card" data-format="currency">
<header><h2>Authorized</h2><svg aria-hidden="true" viewBox="0 0 18 18"><circle cx="9" cy="9" r="6"/></svg></header>
<strong class="metric-value">PHP 14,700,000.00</strong></article>
<article class="dash-stat metric-card"><header><h2>Open tickets</h2></header>
<strong class="metric-value">128</strong></article></div>
<div class="grid-scroll" role="region" aria-label="Totals" tabindex="0">
<table class="dash-table"><thead><tr><th>Ticket status</th><th>Count</th></tr></thead>
<tbody><tr><td>New</td><td>32</td></tr><tr><td>In progress</td><td>81</td></tr>
<tr><td>Waiting for review</td><td>15</td></tr></tbody></table>
</div></main></div></div>
<script>window.dashboardPreferences={initial:{density:'comfortable'}}</script>
<script src="/workspace.js"></script><script src="/metrics.js"></script></body></html>"""


@pytest.fixture
def site(root, tmp_path):
    folder = tmp_path / "synthetic"
    folder.mkdir()
    for name in (
        "tokens.css",
        "dashboard.css",
        "metrics.css",
        "workspace.css",
        "metrics.js",
        "workspace.js",
    ):
        shutil.copy(root / "static" / name.split(".")[-1] / name, folder / name)
    layout = json.dumps(dict(pages=PAGES, widths=WIDTHS, custom=dict(min=880, max=1600, step=40)))
    (folder / "index.html").write_text(HTML.replace("LAYOUTS", layout), encoding="utf8")
    (folder / "login.html").write_text("<h1>Sign in</h1>")
    (folder / "broken.html").write_text(
        HTML.replace("LAYOUTS", layout).replace(
            "<h1>", "<style>body{min-width:3000px}</style><h1>"
        ),
        encoding="utf8",
    )

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(folder), **kwargs)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


@pytest.mark.skipif(os.getenv("LAZY_LANZY_BROWSER") != "1", reason="requires local Chromium")
def test_visual_evidence(root, site, tmp_path):
    from playwright.sync_api import sync_playwright

    artifacts = Path(os.getenv("LAZY_LANZY_AUDIT_EVIDENCE", tmp_path / "evidence"))
    artifacts.mkdir(parents=True, exist_ok=True)
    report = invoke(root, "--responsive", "--url", site)
    assert "14,700" not in json.dumps(report)
    assert report["mode"] == "responsive" and report["summary"]["samples"] == 23
    assert any(
        f["rule_id"] == "workspace.whitespace" and f["severity"] == "warning"
        for f in report["findings"]
    )
    assert {s["viewport"] for s in report["measurements"]} == set(audit.VIEWPORTS)
    assert {s["sidebar"] for s in report["measurements"]} == {"collapsed", "expanded", "overlay"}
    assert all(s["metrics"] == 2 and s["controls"] == 2 for s in report["measurements"])
    (artifacts / "responsive.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    assert invoke(root, "--browser", "--url", site + "login.html", code=2)["status"] == "incomplete"
    assert (
        invoke(
            root, "--browser", "--url", site, "--storage-state", tmp_path / "missing.json", code=2
        )["status"]
        == "incomplete"
    )
    broken = invoke(root, "--browser", "--url", site + "broken.html", code=1)
    assert broken["summary"]["samples"] == 1
    assert "page.overflow" in {i["rule_id"] for i in broken["findings"]}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL"))
        page = browser.new_page()
        page.goto(site)
        audit.capture(page, dict(measurements=[], findings=[]), False)
        page.screenshot(path=artifacts / "baseline.png")
        page.evaluate("()=>document.querySelector('main').dataset.pageType='report'")
        changed = dict(measurements=[], findings=[])
        audit.capture(page, changed, False)
        assert changed["measurements"][0]["preset"] == "extra-wide"
        page.evaluate("()=>document.querySelector('main').dataset.pageType='dashboard'")
        for rule, css in {
            "page.overflow": "body{min-width:3000px}",
            "workspace.header": "header.dash-top{transform:translateX(21px)}",
            "workspace.width": "#dashboard-main{width:650px!important}",
            "workspace.alignment": "#dashboard-main{transform:translateX(-20px)}",
            "metric.overlap": ".metric-card svg{transform:translateY(30px)}",
            "metric.clipping": ".metric-value{width:28px;overflow:hidden!important}",
            "metric.currency": ".metric-value{width:110px;white-space:normal!important;word-break:break-all}",
            "control.name": "button{display:block}",
            "control.unreachable": "button{transform:translateX(2000px)}",
            "filters.alignment": "button{transform:translateY(9px)}",
            "table.compression": "table{width:90px!important}th{max-width:20px;white-space:nowrap}",
            "table.scroll": "table{width:2200px!important}.grid-scroll{overflow:hidden}",
        }.items():
            style = page.add_style_tag(content=css)
            if rule == "control.name":
                page.locator("button").evaluate("el=>el.textContent=''")
            evidence = dict(measurements=[], findings=[])

            def screenshot(tab, sample, issues, rule=rule):
                tab.screenshot(path=artifacts / f"{rule}.png")

            audit.capture(page, evidence, False, screenshot)
            (artifacts / f"{rule}.json").write_text(json.dumps(evidence, indent=2), encoding="utf8")
            assert rule in {item["rule_id"] for item in evidence["findings"]}, rule
            style.evaluate("el=>el.remove()")
            if rule == "control.name":
                page.locator("button").evaluate("el=>el.textContent='Apply'")
            fixed = dict(measurements=[], findings=[])
            audit.capture(page, fixed, False)
            assert rule not in {item["rule_id"] for item in fixed["findings"]}, rule
        browser.close()


def design(root, *args, code=0):
    result = runner.invoke(cli.app, [*args, "--json", "-p", str(root)])
    assert result.exit_code == code, (result.output, result.exception)
    return json.loads(result.stdout)


def test_design_guidance(root):
    from lazy_lanzy.review import RULES

    assert set(audit.FIXES) <= set(" ".join(RULES.values()).split())
    for path in ("AGENTS.md", "docs/UI_GUIDELINES.md"):
        assert "ui review" in (root / path).read_text(encoding="utf8")
    all_items = design(root, "ui", "recommend")["recommendations"]
    assert all(
        (root / i["component_path"]).is_file()
        and (root / i["pattern_path"]).is_file()
        and (root / i["guide"]).is_file()
        for i in all_items
    )
    assert "allowlists" in next(i for i in all_items if i["intent"] == "crud")["advice"]
    report = design(root, "ui", "recommend", "metrics", "--page-type", "report")
    metric, shell = report["recommendations"]
    assert metric["component"] == "dashboard.metric_card" and "metric-grid" in metric["preview"]
    assert report["preset"] == "extra-wide" and "page_type %}report" in shell["preview"]
    for cmd in (
        ["recommend", "unknown"],
        ["review", "--page-type", "invalid"],
        ["review", "--template", "../other.html"],
    ):
        assert runner.invoke(cli.app, ["ui", *cmd, "-p", str(root)]).exit_code == 2
    result = runner.invoke(cli.app, ["ui", "recommend", "metrics", "-p", str(root)])
    assert "Preview only" in result.output


def test_review_preserves_work_and_separates_judgment(root):
    file = root / "templates/custom.html"
    file.write_text(
        '<c-dashboard.panel><c-dashboard.panel class="grid-cols-5 shadow-xl">PRIVATE</c-dashboard.panel></c-dashboard.panel>'
    )
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    report = design(root, "ui", "review", "--template", "templates/custom.html")
    assert report["human_review_required"] and report["summary"]["warnings"] == 3
    assert all(item["manual"] for item in report["actions"])
    assert "PRIVATE" not in json.dumps(report)
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    file.write_text('<c-dashboard.metric_card format="currency" :value="total" />')
    brief = design(root, "ai", "brief", code=1)
    assert brief["instructions"] and brief["actions"][0]["rule_id"] == "static.metric"
    assert "currency" in brief["recommendations"][0]["preview"]
    assert (
        design(root, "ui", "review", "--browser", "--url", "https://example.org/private", code=2)[
            "status"
        ]
        == "incomplete"
    )


def test_catalog_mismatch(root):
    file = root / "design/components.json"
    data = json.loads(file.read_text(encoding="utf8"))
    data["components"]["dashboard.metric_card"] = {"path": "../PRIVATE", "examples": ["PRIVATE"]}
    file.write_text(json.dumps(data))
    report = design(root, "ui", "recommend", "metrics", code=2)
    item = report["recommendations"][0]
    assert item["unavailable"] == ["dashboard.metric_card"] and not item["preview"]
    assert "PRIVATE" not in json.dumps(report)
    file.write_text("invalid")
    assert not design(root, "ui", "recommend", "metrics", code=2)["ok"]


@pytest.mark.skipif(os.getenv("LAZY_LANZY_BROWSER") != "1", reason="requires local Chromium")
def test_review_correction(root, site, tmp_path):
    folder = tmp_path / "synthetic"
    fixture = folder / "index.html"
    original = fixture.read_text(encoding="utf8")
    override = "<style>.metric-value{width:28px;overflow:hidden!important}</style>"
    broken = original.replace("<h1>", override + "<h1>")
    fixture.write_text(broken, encoding="utf8")
    args = ("ui", "review", "--responsive", "--url", site)
    before = design(root, *args, code=1)
    action = next(a for a in before["actions"] if a["rule_id"] == "metric.clipping")
    assert "remove just those declarations" in action["change_preview"]
    assert len(action["evidence_indices"]) > 1 and not action["manual"]
    suggestion = next(i for i in before["recommendations"] if i["intent"] == action["intent"])
    assert "c-dashboard.metric_card" in suggestion["preview"]
    assert fixture.read_text(encoding="utf8") == broken
    assert site not in json.dumps(before)
    fixture.write_text(broken.replace(override, ""), encoding="utf8")
    after = design(root, *args)
    assert after["summary"]["samples"] == before["summary"]["samples"] == 23
    assert not any(a["rule_id"] == "metric.clipping" for a in after["actions"])
    artifacts = Path(os.getenv("LAZY_LANZY_AUDIT_EVIDENCE", tmp_path / "evidence"))
    artifacts.mkdir(parents=True, exist_ok=True)
    for name, report in (("before", before), ("after", after)):
        (artifacts / f"review-{name}.json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
