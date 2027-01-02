# Visual audit

Run these commands from a generated Lazy-Lanzy dashboard, or specify its directory with `--path`. The CLI works with the v0.7.14 dashboard shell. There is no template upgrade for v0.7.15.

| Command | Scope |
| --- | --- |
| `lazy-lanzy ui audit` | Read project files and check assets, tokens, templates, page presets, component usage and editor integration. No app code or browser runs. |
| `lazy-lanzy ui audit --browser` | Also measure a local page at 1440 × 900 with its current sidebar preference. |
| `lazy-lanzy ui audit --responsive` | Also run 23 samples at 14 viewport widths. This flag implies browser execution. |
| `lazy-lanzy ui audit --browser --responsive --json` | Run the same matrix with a single JSON document on standard output. |

## Set up the optional browser

Use a disposable development database with synthetic records and a test account that can view the page. Start the development server in the application directory.

```sh
uv run python manage.py runserver 127.0.0.1:8000
```

In a second terminal, use Playwright with the CLI. The following PowerShell example keeps the temporary session outside the repository. Sign in to the test application in the window that opens, navigate to Components and close the window to save state.

```powershell
uvx --from playwright playwright install chromium
$state = Join-Path $env:TEMP ("lazy-audit-" + (New-Guid) + ".json")
try {
    uvx --from playwright playwright open --save-storage $state http://127.0.0.1:8000/
    uvx --from "lazy-lanzy[audit]==0.7.15" lazy-lanzy ui audit --responsive --storage-state $state --json
} finally {
    if (Test-Path -LiteralPath $state) { Remove-Item -LiteralPath $state }
}
```

If Chrome is already installed, set `$env:PLAYWRIGHT_CHANNEL = "chrome"` and use `--channel chrome` with Playwright open. On other platforms use the same CLI flags with a private temporary path. For a persistent installation use `uv tool install --force "lazy-lanzy[audit]"`. The base installation supports static checks without Playwright.

The default page is `http://127.0.0.1:8000/components/`. Override it with `--url http://127.0.0.1:8000/analytics/` or another direct local URL. Use the same origin when signing in. A session file may contain sensitive cookies. Never commit it, upload it as evidence or reuse a personal browser profile. Browser mode runs page JavaScript, so use only a trusted local test server. The probe restricts HTTP requests to GET and HEAD on the chosen loopback origin, blocks redirects and WebSockets, and disables service workers. It does not start Django, create users, change the saved profile or capture application screenshots. Development reload and remote assets may be unavailable. Serve fonts and UI assets locally.

## Read the results

- **0** means the requested checks ran without a confirmed error. Review warnings and skipped checks.
- **1** means a confirmed error was found. Fix the component and repeat the same command with the same fixture.
- **2** means inspection was incomplete. Check the project, Playwright installation, browser channel, direct URL, test session and permissions. A login page or unavailable browser cannot pass the rendered checks.

JSON schema version 1 has `mode`, `status`, `ok`, `summary`, `findings`, `measurements` and `skipped`. Each finding includes a stable `rule_id`, `severity`, `component`, `viewport`, `sidebar`, `evidence` and `fix`. Static findings use a project-relative reference and null viewport. Browser components use one-based positions. Measurements record viewport and workspace widths in CSS pixels, page preset, sidebar, visible component counts and longest metric length. Rendered values and URLs are omitted.

| IDs | Interpretation |
| --- | --- |
| `static.asset`, `static.workspace`, `static.metric`, `static.convention` | Resolve the static declaration or asset error. Use `ui check` for local details. |
| `static.dynamic` | Verify a dynamic template choice with representative data. |
| `workspace.header`, `workspace.width`, `workspace.alignment`, `form.width` | Check shell edges, preset width, alignment or the form reading width. Allow one CSS pixel of rounding. |
| `page.overflow`, `metric.overlap`, `metric.clipping`, `metric.currency` | Reflow content, preserve complete monetary values and keep icons clear. |
| `control.name`, `control.unreachable`, `table.scroll` | Check control names, viewport access and keyboard scrolling. |
| `filters.alignment`, `table.compression`, `workspace.whitespace` | Review suggestions visually. Large margins can be intentional on ultrawide screens. |

The matrix uses 320, 360, 375, 768, 959, 960, 1024, 1199, 1200, 1366, 1440, 1920, 2560 and 3440 px at 900 px high. Below 960 px it measures the closed mobile overlay. Larger sizes cover expanded and collapsed navigation. The probe opens the metric examples on the development Components page, waits for fonts and layout frames, and disables transitions. It inspects one page in the chosen profile. Repeat for other routes, styles and permitted roles. Review touch, focus order, navigation, motion, permissions, whitespace and hierarchy separately. These measurements do not certify accessibility or visual quality.

## Reproduce CI evidence

```powershell
$env:PLAYWRIGHT_CHANNEL = "chrome"
$env:LAZY_LANZY_BROWSER = "1"
$env:LAZY_LANZY_AUDIT_EVIDENCE = Join-Path $env:TEMP "lazy-visual-evidence"
uv run --locked --extra audit pytest tests/test_visual_audit.py
```

The CI artifact `visual-qa` contains only the synthetic baseline, responsive report and deliberately broken examples with measured bounds. Each defect must trigger its rule and clear after correction. The separate starter suite runs the probe on authenticated generated dashboards and checks keyboard workflows, long values, zoom, themes and navigation. Keep the labb-inspired hierarchy when correcting a finding.
