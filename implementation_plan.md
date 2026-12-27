# Optional sidebar dashboard for django-labb

**Status** — Proposed implementation plan. The commands and features below describe future releases.

The dashboard should give developers a working Django application layout they can extend by adding a named route, a navigation entry and a page template. Keep the clean starter as the default. Dashboard projects should run with the shipped assets, without Node.js or a CDN at runtime.

## Suggested release roadmap

| Target | Focus | Deliverables |
| --- | --- | --- |
| **v0.2.0** | Dashboard foundation | Opt-in CLI, separate public and dashboard layouts, configurable navigation, responsive sidebar, reusable Cotton components, Minimalist and Glass styles, light/dark/system modes, local assets, validation and generated documentation. |
| **v0.2.1** | Appearance and component previews | Bento grid layout, experimental Neumorphic style, brand and accent colors, comfortable/compact density, reset to defaults and a development-only component showcase. |
| **v0.3.0** | Authentication | Login, logout, registration, password reset, user menu, authentication layout and protected dashboard views. Provide a migration path for projects that want a public landing page at `/` and dashboard at `/dashboard/`. |
| **v0.4.0** | Authorization | Roles, Django permissions, server-side access checks, permission-aware navigation and user management. Test direct URL access as well as menu visibility. |
| **v0.5.0** | Application scaffolding | CRUD generation with forms, tables, filtering, pagination and navigation registration. Preserve developer edits when adding modules. |

These targets are suggestions. The implementation steps and release checks below cover **v0.2.0**. Keep later features out of the CLI, generated routes and documentation until they ship.

## v0.2.0 user experience

### Initialization

```powershell
# Existing clean starter
uv run lazy-lanzy init my-app --yes

# Dashboard with Minimalist styling and system color mode
uv run lazy-lanzy init inventory-system --dashboard --yes

# Selecting a style also enables the dashboard
uv run lazy-lanzy init sales-portal --dashboard-theme glass --yes
```

| Input | Expected behavior |
| --- | --- |
| Interactive initialization without dashboard flags | Ask “Include a sidebar dashboard? [y/N]”. Prompt for a style only when enabled and no style was supplied. |
| `--yes` without dashboard flags or explicit `--no-dashboard` | Generate the existing clean starter. |
| `--dashboard` | Offer `minimalist` and `glass` interactively. Use `minimalist` by default. |
| `--dashboard-theme <style>` | Enable the dashboard, normalize case and validate the style. Skip both dashboard prompts. |
| `--no-dashboard --dashboard-theme glass` or an unsupported style | Raise `UsageError` with exit code 2 and an actionable hint before creating files. |

Show the resolved layout, initial style and live switcher in the generation summary. Include the switcher in every dashboard project. Keep personal appearance choices in the browser so initialization stays short.

### Pages and navigation

| Path | Django URL name | Behavior |
| --- | --- | --- |
| `/` | `core:home` | Dashboard overview with a starter checklist, project facts and examples of reusable cards. Clean projects retain their current home page. |
| `/analytics/` | `core:analytics` | Dashboard-only example with a CSS bar chart, accessible data table and clearly labeled sample data. |
| `/settings/` | `core:settings` | Dashboard-only appearance preferences, style previews, color mode and sidebar controls. |
| `/health/` | `core:health` | Existing JSON endpoint. Use a regular link outside partial navigation. |
| `/admin/` | `admin:index` | Existing Django admin with its own access controls and full-page navigation. |

The v0.2.0 dashboard pages are public examples. Keep sensitive settings and environment details out of them. Show verified project facts or explicitly labeled examples. Avoid hard-coded uptime, online status and version badges.

## Implementation steps

### 1. Resolve options and preserve existing projects

- In [config.py](src/lazy_lanzy/config.py), extend `InitOptions` with `dashboard: bool = False` and `dashboard_theme: str = "minimalist"`. Define `DEFAULT_DASHBOARD`, `DEFAULT_DASHBOARD_THEME`, `SUPPORTED_DASHBOARD_THEMES = ("minimalist", "glass")` and `validate_dashboard_theme()`.
- In [cli.py](src/lazy_lanzy/cli.py), implement the flag and prompt rules above in `_run_init()`. Preserve the distinction between omitted and explicitly disabled flags. Update `_print_generation_plan()` and help text.
- In [inspection.py](src/lazy_lanzy/inspection.py), carry the resolved options through `Manifest`, `ProjectFacts`, `build_manifest()`, serialization and parsing. Read missing keys in v0.1.x manifests as disabled and Minimalist. Ignore the style when the dashboard is disabled. Track the files for the selected layout.
- In [generator.py](src/lazy_lanzy/generator.py), pass the options through `scaffold_context()`, `_included_template_files()`, `expected_scaffold_files()` and `_write_documentation()`. Use one shared list of dashboard-only paths for generation, inspection and validation. Preserve the existing tests and AI documentation switches.
- In [validator.py](src/lazy_lanzy/validator.py), update `_check_manifest()`, `_check_files()` and `_check_templates()`. Validate the selected layout, required components, stylesheet and script references. Report missing files by path. Keep clean and legacy projects valid without dashboard files.

### 2. Separate the layouts and centralize navigation

All scaffold paths below are relative to [the django-labb template](src/lazy_lanzy/templates/django_labb).

```text
apps/core/
    navigation.py
    urls.py
    views.py
templates/
    base.html
    layouts/
        public.html
        dashboard.html
    core/
        home.html
        analytics.html
        settings.html
    cotton/
        components/
            site_header.html
            site_footer.html
            dashboard_sidebar.html
            dashboard_topbar.html
            theme_switcher.html
            breadcrumbs.html
        dashboard/
            page_header.html
            stat_card.html
            panel.html
            data_table.html
            empty_state.html
            loading_state.html
            filter_bar.html
static/
    css/dashboard.css
    js/theme-init.js
    js/dashboard.js
    vendor/
```

- Keep the clean starter's existing base, home, header and footer intact. Exclude dashboard-only assets, layouts, navigation and example pages from clean projects.
- For dashboard projects, let `base.html` own shared HTML, labb dependencies, page title and extension blocks. Let `layouts/public.html` reuse the existing header and footer. **Retain both components in dashboard projects** so the public layout works without adding a public route.
- Let `layouts/dashboard.html` own the sidebar, topbar, breadcrumbs and `<main id="dashboard-main">`. Dashboard pages extend this layout. Add the authentication layout when authentication ships.
- Conditionally register Analytics and Settings in `apps/core/urls.py` and implement their views in `apps/core/views.py`. Preserve the existing home and health URL names.

Define navigation once in `apps/core/navigation.py`. For example,

```python
SIDEBAR_NAVIGATION = [
    {
        "label": "Main",
        "items": [
            {"label": "Overview", "icon": "home", "url_name": "core:home"},
            {"label": "Analytics", "icon": "chart", "url_name": "core:analytics"},
            {"label": "Settings", "icon": "settings", "url_name": "core:settings"},
        ],
    },
    {
        "label": "System",
        "items": [
            {"label": "Health", "icon": "pulse", "url_name": "core:health", "full_page": True},
            {"label": "Django Admin", "icon": "lock", "url_name": "admin:index", "full_page": True},
        ],
    },
]
```

Expose the groups to dashboard views through a shared context helper. Resolve named URLs with Django, derive the current item from `request.resolver_match.view_name` and map icon names to local SVGs. Adding a page should require no sidebar markup edits. Keep future permission checks on the server.

### 3. Build reusable, theme-aware Cotton components

Use labb primitives where available. Give each project component a small, documented interface and let it inherit appearance through CSS variables. Keep application queries and sample values in the view or page template.

| Component | Responsibility |
| --- | --- |
| `page_header`, `breadcrumbs` | Title, description, navigation trail and optional actions. |
| `stat_card`, `panel` | Labeled values, optional icons and reusable content slots. |
| `data_table`, `filter_bar` | Semantic table structure, captions, column headings and ordinary GET form controls. |
| `empty_state`, `loading_state` | Accessible feedback for empty results and pending navigation. |

Example usage in a downstream project

```html
<c-dashboard.page_header title="Inventory" description="Manage products and stock levels." />
<c-dashboard.stat_card title="Total products" value="{{ total_products }}" />
```

Exercise these components in the example pages and test their rendered HTML. Keep the examples replaceable without changing the shell.

### 4. Implement appearance and asset delivery

Keep visual style, color mode and grid layout independent. The CLI flag `--dashboard-theme` selects the initial visual style. A user’s browser preferences must never change the project manifest.

| Setting | Values in v0.2.0 | Storage and rendering |
| --- | --- | --- |
| Visual style | `minimalist` (default), `glass` | Store `ll_dashboard_style` and set `data-dashboard-style` on the root element. |
| Color mode | `system` (default), `light`, `dark` | Store `ll_color_mode` and resolve it to a light or dark daisyUI `data-theme`. Follow OS changes while in system mode. |
| Desktop sidebar | Expanded (default), collapsed | Store `ll_sidebar_collapsed`. Keep mobile drawer state transient. |

1. Inspect the rendered output of `{% labb_theme %}` and `<c-lb.m.dependencies />` before adding scripts. Reuse existing dependencies where compatible and establish one owner for theme initialization. Check for duplicate Alpine.js or Unpoly instances.
2. Ship any additional JavaScript and Unpoly CSS locally under `static/vendor/` with exact versions, license notices and update instructions. Include assets in the wheel and source distribution. Avoid runtime CDN requests.
3. Render the CLI-selected style in the HTML. Load a small local `theme-init.js` in the head before dashboard CSS to apply validated preferences before first paint. Handle blocked storage and invalid values gracefully. Static files are copied raw, so read defaults from HTML attributes.
4. In `dashboard.css`, define shared variables for surfaces, text, borders, spacing, shadows and focus rings. Minimalist uses flat surfaces and crisp borders. Glass uses translucent surfaces over a gradient with an opaque fallback. Check contrast in both color modes.
5. Rebuild and ship the required Tailwind utilities. Verify the packaged CSS covers every new template before the user runs npm. Keep the clean starter free of dashboard-specific scripts and stylesheets. Verify `uv run labb build` preserves the dashboard styling.

### 5. Make navigation and preferences work together

- In `dashboard.js`, use a shared Alpine component for the sidebar, topbar switcher and Settings controls. Keep both sets of controls synchronized after page swaps. Render a compact style preview and provide accessible names for every control.
- Support a desktop sidebar that collapses from 16rem to a 5rem icon rail. On mobile, provide a drawer with backdrop, Escape dismissal, keyboard focus containment and focus restoration. Close it after navigation. Keep links reachable without JavaScript.
- Use ordinary Django links enhanced with `up-follow` and `up-target="#dashboard-main"` for dashboard pages. After each swap or history change, synchronize the document title, breadcrumb, page heading, active link and `aria-current`. Keep the sidebar mounted and initialize new controls exactly once.
- Provide visible focus indicators, keyboard-operable menus, accessible icon labels and reduced-motion behavior. Disable optional transitions under `prefers-reduced-motion`. Verify normal full-page navigation when JavaScript is disabled.

### 6. Keep generated guidance accurate

Update [the documentation templates](src/lazy_lanzy/documentation) and [docs_generator.py](src/lazy_lanzy/docs_generator.py) together.

- Update `README.md.j2`, `AGENTS.md.j2`, `ARCHITECTURE.md.j2`, `docs/PROJECT_OVERVIEW.md.j2`, `docs/SYSTEM_ARCHITECTURE.md.j2`, `docs/CODING_STANDARDS.md.j2` and `docs/UI_GUIDELINES.md.j2` to describe the selected layout, actual components, routes and asset workflow.
- Register `docs/DASHBOARD_GUIDE.md.j2` and generate `docs/DASHBOARD_GUIDE.md` only for dashboard projects with AI documentation enabled. Walk through adding a named route, registering navigation, composing a page, customizing styles and testing partial navigation.
- Use the same document selection rules for initialization, validation and `lazy-lanzy docs` refresh. Only link to documents that are generated. Preserve user-maintained blocks and keep repeated refreshes idempotent.
- Update the package README, CLI examples and changelog when the release ships. Clearly distinguish available features from future releases.

## v0.2.0 verification and release criteria

### Automated coverage

| Area | Required checks |
| --- | --- |
| `tests/test_config_registry.py` and `tests/test_cli.py` | Help output, default values, case normalization, invalid and conflicting flags, implicit enablement, interactive prompts and prompt skipping. |
| `tests/test_generation.py` | Clean starter regression, both dashboard styles, generated file sets, optional tests and AI docs, manifest round trip and packaged assets. |
| `tests/test_validator.py` | Strict validation for both layouts, legacy manifests, missing dashboard assets, missing components and incorrect template wiring. |
| Documentation tests | Dashboard guide selection, valid links, accurate layout references, repeated refreshes and preserved user notes. |
| Generated Django tests | Retain existing clean assertions. For dashboards, render both layouts, verify named routes, initial style, active navigation, local assets, example pages and unchanged JSON health response. |
| Browser tests | Cover the interaction matrix below in a generated project. Run browser tooling in the generator's test workflow without adding it as a runtime dependency. |

Run from the repository root after implementation. Use a fresh temporary directory for each run.

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build

$output = Join-Path $env:TEMP ("lazy-lanzy-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $output | Out-Null

uv run lazy-lanzy init plain --no-dashboard --yes -o $output
uv run lazy-lanzy init minimal --dashboard --yes -o $output
uv run lazy-lanzy init glass-demo --dashboard-theme glass --yes -o $output

foreach ($name in @("plain", "minimal", "glass-demo")) {
    $project = Join-Path $output $name
    uv run lazy-lanzy check --strict $project
    Push-Location $project
    try {
        uv sync
        uv run python manage.py check
        uv run python manage.py migrate
        uv run pytest
    } finally {
        Pop-Location
    }
}
```

Repeat dashboard generation from the built wheel in a clean environment to catch missing packaged templates, scripts, stylesheets or license files.

### Browser interaction matrix

- [ ] Run each generated project before installing Node dependencies. Block external network requests and verify styling, icons, navigation and preferences still work.
- [ ] Check Minimalist and Glass in light and dark modes. Verify system mode follows OS changes and saved choices survive reloads without flashing the wrong style.
- [ ] Change preferences from the topbar and Settings page. Test invalid or unavailable browser storage.
- [ ] Navigate across Overview, Analytics and Settings, then use Back and Forward. Confirm titles, breadcrumbs, active links and controls stay synchronized. Verify Health and Admin use full-page navigation.
- [ ] Test the collapsed desktop sidebar and a 375px mobile viewport. Check keyboard focus, Escape, drawer dismissal and touch targets.
- [ ] Check contrast, reduced motion, unsupported backdrop blur and navigation without JavaScript.
- [ ] Rebuild CSS in a dashboard project and repeat the visual checks. Verify the clean starter retains its original presentation.

## Design notes for later releases

### v0.2.1 appearance controls

- Introduce `data-dashboard-layout="bento"` as a grid option that can combine with either existing style. Keep the standard grid available.
- Add `neumorphic` as an experimental visual style with raised and inset surfaces. Require visible boundaries and focus indicators independent of shadows.
- Offer brand and accent colors, compact and comfortable density, and a reset action that restores the generated defaults without clearing unrelated browser storage.
- Serve `/components/` only in development. Demonstrate buttons, badges, forms, validation, tables, pagination, dialogs, dropdowns, notifications, cards, empty states, loading states and typography. Verify the route is absent in production.

### v0.3.0–v0.5.0 application features

Build authentication on the separate layouts. Introduce server-enforced permissions before filtering navigation by role. Reuse the same navigation configuration and Cotton components when generating CRUD modules. Document any URL changes and provide migration instructions for existing projects.

Potential future CLI examples, subject to design and implementation

```powershell
lazy-lanzy add authentication
lazy-lanzy add roles
lazy-lanzy add crud products
lazy-lanzy add crud suppliers
```
