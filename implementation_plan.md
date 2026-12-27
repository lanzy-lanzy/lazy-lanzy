# Lazy-Lanzy implementation plan and release roadmap

**Current release** — [v0.6.4](CHANGELOG.md). **Proposed next release** — v0.7.0, configurable CRUD modules. The proposed commands and file formats below are design examples. They are unavailable in v0.6.x.

## v0.6.4 multi-template expansion

Added two new selectable templates alongside `django-labb`: `django-portfolio` (database-backed editorial portfolio with Alpine.js + Unpoly + `seed_portfolio`) and `django-rest-api` (DRF + OpenAPI 3 / Swagger / ReDoc + SimpleJWT + owner-scoped CRUD), backed by template-aware generation, validation, and AI documentation.

## v0.6.3 modern CLI experience

Refactored the CLI presentation layer under `src/lazy_lanzy/ui/` with semantic colors, Unicode/ASCII-safe status glyphs, a welcome screen, arrow-key interactive prompts, real-time task progress, grouped project health checks, highlighted diffs, global output flags (`--quiet`, `--verbose`, `--debug`, `--no-color`, `--plain`), and backward compatibility for `0.6.1`/`0.6.2` projects.

## v0.6.1–v0.6.2 dashboard refinements

Keep the icon-only desktop toggle on the sidebar divider. Pin Users and Settings below the workspace, keep admin in the staff account menu and preserve direct access to Health and the development gallery. Use Unpoly dialogs for short record details and common writes. Retain full pages for long details and JavaScript-disabled browsers. See the [release notes](CHANGELOG.md) for upgrade coverage.

## Recommendation for v0.7.0

Let developers describe a record once and generate a working Django module around it. A developer building a ticket tracker should be able to choose a subject, priority and due date and immediately get a matching form, table, detail page, migration, permissions and tests.

Today [the generated model](src/lazy_lanzy/templates/crud/models.j2) and [form](src/lazy_lanzy/templates/crud/forms.j2) start with `name`, `description` and `active`. [Shared tables](src/lazy_lanzy/templates/django_labb/apps/core/tables.py) also rely on those names for searching, sorting and bulk actions. Changing a model alone can break the list. Removing this dependency would make the existing dashboard useful across more applications and give coding assistants a smaller, reviewable change to propose.

**Release goal** — Generate two working modules with different fields in the same dashboard, without editing shared Python, HTML or JavaScript. Keep the existing one-command starter and preserve developer ownership of generated code.

## Release roadmap

| Target | Proposed outcome | Dependency or release gate |
| --- | --- | --- |
| **v0.7.0** | Configurable fields, forms, table columns, search, filters, export policy and generated tests. Include guided upgrades from v0.6.0 and AI instructions. | Both custom and default modules pass the acceptance scenarios below. |
| **v0.7.x** | Address compatibility, accessibility and performance issues found in real projects. | Prioritize reproducible defects and add regression tests before extending the format. |
| **v0.8.0** | Add relationships and record-level access. Start with foreign keys, permission-filtered choices, related search and explicit deletion rules. | Verify two users with different access cannot discover each other's records through choices, counts, links, bulk actions or downloads. |
| **v0.9.0** | Add optional activity history for record changes, bulk actions, role changes and exports. Show a permission-aware timeline. | Define redaction, retention and event visibility first. Record only successful operations. Historical reporting starts when tracking is enabled. |
| **v1.0.0 candidate** | Stabilize the CLI, module format, generated extension points and upgrade process. | Require documented compatibility rules, tested migration paths, installed-package examples and a supported-version matrix. Reassess readiness after v0.9.0. |

The sequence is provisional. Relationships introduce new access paths. Activity history stores data beyond a record's lifetime. Give each its own design and permission tests. Defer CSV imports, a visual schema builder, REST APIs and additional framework presets until the module format has been exercised in real applications.

## Proposed developer workflow

Run the existing initialization command and enter the generated project.

```powershell
lazy-lanzy init team-workspace --dashboard --yes
Set-Location team-workspace
```

Save this proposed input as `tickets.json`. The filenames and field names are examples. No ticket-specific behavior belongs in the generator.

```json
{
  "version": 1,
  "model": "Ticket",
  "display": "subject",
  "fields": {
    "subject": {"type": "string", "max_length": 160},
    "priority": {"type": "choice", "choices": ["low", "normal", "high"], "default": "normal"},
    "due_date": {"type": "date", "required": false},
    "notes": {"type": "text", "required": false}
  },
  "table": {
    "columns": ["subject", "priority", "due_date"],
    "search": ["subject"],
    "filters": ["priority", "due_date"],
    "sort": ["due_date", "subject"]
  },
  "export_fields": ["subject", "priority"]
}
```

Use the proposed `--schema` option to preview and generate the module. Only the two lines with that option require v0.7.0.

```powershell
lazy-lanzy add crud tickets --schema tickets.json --dry-run
lazy-lanzy add crud tickets --schema tickets.json
lazy-lanzy add crud projects
lazy-lanzy docs
lazy-lanzy check --strict
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py migrate --plan
uv run python manage.py migrate
uv run pytest
```

**Expected result** — Tickets shows Subject, Priority and Due date. Search uses Subject. Priority has a choice filter and Due date has a range filter. Notes appears on the form and detail page. CSV offers only Subject and Priority to a user with both View and Export. Projects retains the standard fields and active-state actions. Both modules contribute to permitted dashboard totals.

## v0.7.0 implementation sequence

### 1. Define and validate the module format

- Add an optional `--schema PATH` to [the CLI](src/lazy_lanzy/cli.py). Keep `add crud projects` and `--model` working. Reject conflicting model names with an actionable error before writing files.
- Start with string, text, integer, decimal, boolean, date and single-choice fields. Specify required and optional values, defaults, length limits, decimal precision and choice validation. Keep primary keys and timestamps generator-managed.
- Require a display field. Allow an optional `active_field` pointing to a boolean. No mapping means no activation controls. Default new schema exports to an empty allowlist. Keep the existing default module policy for the command without a schema.
- Reject duplicate keys, unknown versions, reserved Django names, invalid identifiers, incompatible defaults, unsupported lookups and references to absent fields. Report the file, field path and correction. Treat all input as data and escape labels and choices in generated code and HTML.
- Show proposed files, permissions, migration operations, searchable fields and CSV columns in the dry run. Failed validation and previews leave the project byte-for-byte unchanged.

### 2. Generate editable Django code

- In [crud.py](src/lazy_lanzy/crud.py), normalize the existing defaults and custom input into one validated representation. Render [CRUD templates](src/lazy_lanzy/templates/crud) from that representation, including model, migration, admin, form, detail, views, display label and realistic test fixtures.
- Generate a small module-local Python configuration for the shared table and reporting code. Keep `config/crud.json` compatible with the existing module-to-model mapping. The app must run after the original JSON input is removed.
- Treat generation as a one-time operation. Record the format version and original generation metadata in the manifest for upgrades. Refuse to overwrite an existing app. Subsequent changes belong in Django code and new migrations. Never rewrite an applied migration.
- Keep installation atomic across the app, tests, registry and manifest. Simulate failure on the final write and verify restoration of every original file.

### 3. Reuse the dashboard and enforce permissions

- Extend [tables.py](src/lazy_lanzy/templates/django_labb/apps/core/tables.py), [the shared table](src/lazy_lanzy/templates/django_labb/templates/core/table.html) and [reports.py](src/lazy_lanzy/templates/django_labb/apps/core/reports.py) to consume declared fields. Keep the labb-inspired layout, all three styles, mobile cards, keyboard controls, drawers and full-page fallbacks.
- Apply only approved search, sort and filter fields on the server. Add a primary-key tie-breaker for stable pagination. Preserve query state across edits. Reset selection on filter changes and isolate stored column preferences by module and configuration version.
- Keep the shared visibility check on lists, details, writes, reports and exports. Require View plus the specific action permission. Enforce the export allowlist independently of visible columns. Reject forged fields and unsupported status actions on the server.
- Preserve signed selections and all-or-nothing confirmation. Retain Users as a separate account configuration with existing protected-account rules, individual role changes and no CSV or bulk deletion.
- Count accessible records and creation dates across modules. Show active and inactive counts only where mapped. Explain coverage when aggregating mixed modules. Keep current-record creation trends distinct from event history.

### 4. Upgrade existing projects safely

- Extend [upgrade.py](src/lazy_lanzy/upgrade.py) with a bundled v0.6.0 reference. Support preview, diff, local guide and explicit apply. Preserve a tested path from v0.5.0 through the v0.6.0 baseline. Document any required intermediate installation.
- Adapt existing default modules without requiring schema files or changing their data. Flag custom models, forms, table code and divergent migrations for review. Include the reason, affected files and verification steps in the guide.
- Block the entire upgrade on unresolved conflicts. Recheck originals before writing, update the manifest last and restore earlier writes on failure. Keep database migrations separate. Verify an immediate second preview reports zero pending changes.

### 5. Make each feature usable by coding assistants

- Update [generated guidance](src/lazy_lanzy/documentation) alongside each feature. Use `AGENTS.md` as a short index to a module guide with actual field names, permission names, extension points, examples and validation commands. Describe the live project after developer edits and flag anything inspection cannot establish.
- Include a worked request such as “Add an optional follow-up date to Tickets, make it filterable and leave it out of CSV.” Show separate steps for a new module and an existing module. For the latter, edit the model, form and table configuration, create a new migration and test the export boundary.
- Keep guidance local and optional. Preserve managed document boundaries, developer notes, `--no-docs` and `--no-tests`. Verify two consecutive documentation refreshes produce identical output.

## Acceptance and release checks

| Scenario | Required evidence |
| --- | --- |
| Default and custom modules coexist | Generate Projects and Tickets together. Create, edit, search, filter, sort, paginate and delete records. Test optional dates, invalid choices and stable ordering. Verify both URL modes. |
| Actions match the model | Tickets has no status action or fictitious active count. A second schema mapping a boolean with a different name supports activation. Direct unsupported POSTs change nothing. |
| Export access is explicit | Test View only, Export only, both and neither. Try page, filtered and selected CSV. Reject a requested Due date despite its visible column. Adding a field never grants export access. |
| Bulk changes stay consistent | Select across pages, change one selected record and add a new match. Confirmation changes zero rows. Repeat after revoking a grant and verify the review screen hides inaccessible data. |
| Invalid input is harmless | Submit invalid names, duplicate keys, unsupported types, bad defaults and conflicting paths. Compare complete project snapshots before and after. |
| Upgrades preserve work | Upgrade a v0.6.0 fixture with existing records, custom code and developer notes. Exercise conflicts, rollback, migration planning and repeated preview. Verify the older upgrade path. |
| Dashboard remains usable | Run browser checks at 320, 360 and 1280 pixels across Minimalist, Glass and Neumorphic. Cover keyboard focus, dark mode, no JavaScript and blocked browser storage. Compare list query counts at 10 and 100 rows to detect per-row queries. |
| Release artifacts work | Install the wheel and source distribution in fresh environments. Generate clean, default, custom and documentation-disabled projects. Verify strict checks, Django checks, migrations, generated tests and packaged examples. |

Run the repository checks from the root with Chrome and the integration dependencies available.

```powershell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
$env:LAZY_LANZY_INTEGRATION = "1"
$env:LAZY_LANZY_BROWSER = "1"
$env:PLAYWRIGHT_CHANNEL = "chrome"
$env:LAZY_LANZY_PACKAGING = "1"
uv run pytest
uv build
```

Before tagging, confirm CI passes on supported Python versions, publish migration instructions and review the changelog against the installed CLI. After publishing, install the exact PyPI version in a fresh environment and repeat the two-module example.

---

## Historical dashboard plan

The sections below preserve the original design and test notes. Their routes, public access assumptions and sample data describe earlier releases. Use the [current README](README.md) and [changelog](CHANGELOG.md) for shipped behavior.

| Release | Focus | Original scope |
| --- | --- | --- |
| **v0.2.0** | Dashboard foundation | Opt-in CLI, separate public and dashboard layouts, configurable navigation, responsive sidebar, reusable Cotton components, Minimalist and Glass styles, light/dark/system modes, local assets, validation and generated documentation. |
| **v0.2.1** | Appearance and component previews | Bento grid layout, experimental Neumorphic style, brand and accent colors, comfortable/compact density, reset to defaults and a development-only component showcase. |
| **v0.3.0** | Authentication | Login, logout, registration, password reset, user menu, authentication layout and protected dashboard views. Provide a migration path for projects that want a public landing page at `/` and dashboard at `/dashboard/`. |
| **v0.4.0** | Authorization | Roles, Django permissions, server-side access checks, permission-aware navigation and user management. Test direct URL access as well as menu visibility. |
| **v0.5.0** | Application scaffolding | CRUD generation with forms, tables, filtering, pagination and navigation registration. Preserve developer edits when adding modules. |
| **v0.6.0** | Application data and shared tables | Permission-aware reports, cross-page selection, bulk actions, CSV export and guided upgrades from v0.5.0. |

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

## Historical design notes for v0.2.1 through v0.5.0

### v0.2.1 appearance controls

- Introduce `data-dashboard-layout="bento"` as a grid option that can combine with either existing style. Keep the standard grid available.
- Add `neumorphic` as an experimental visual style with raised and inset surfaces. Require visible boundaries and focus indicators independent of shadows.
- Offer brand and accent colors, compact and comfortable density, and a reset action that restores the generated defaults without clearing unrelated browser storage.
- Serve `/components/` only in development. Demonstrate buttons, badges, forms, validation, tables, pagination, dialogs, dropdowns, notifications, cards, empty states, loading states and typography. Verify the route is absent in production.

### v0.3.0–v0.5.0 application features

Build authentication on the separate layouts. Introduce server-enforced permissions before filtering navigation by role. Reuse the same navigation configuration and Cotton components when generating CRUD modules. Document any URL changes and provide migration instructions for existing projects.
