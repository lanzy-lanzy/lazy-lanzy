# Lazy-Lanzy

Generate a runnable Django application with editable source, tests and Markdown instructions for coding agents. Lazy-Lanzy is an Alpha project with three production-oriented starters. Review your deployment settings before going live.

```sh
uv tool install lazy-lanzy
lazy-lanzy init studio
```

**New in v0.7.16** — Get a read-only [design review](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/design-review.md) in a generated dashboard. Each finding points to evidence and a suggested change. Check available components before writing custom UI. The commands run locally without a model or API key.

```sh
lazy-lanzy ai brief --json
lazy-lanzy ui recommend metrics --page-type report
lazy-lanzy ui review --json
```

Run `lazy-lanzy ui audit` to inspect a dashboard without starting a browser. Add `--responsive --json` to measure a local test page across 14 viewport widths and both desktop rail states. The [visual audit guide](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/visual-audit.md) covers the optional Playwright installation, test sign-in and exit codes. The v0.7.14 scaffold and all eight visual styles are unchanged.

Adaptive Workspace sizes each page after accounting for the sidebar. In Settings → Appearance → Workspace, preview width, alignment and density. Save for this account, style and color mode on this device, or cancel to discard changes. [See the layout examples and upgrade steps](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/workspace.md).

Upgrade the CLI with `uv tool upgrade lazy-lanzy`. For existing apps, review the
[upgrade guide](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/upgrades.md) before applying changes.

**Django shortcuts** — Run `uvd` or `lazy-lanzy shortcuts` to list [all 15 commands](#django-shortcuts).

**Security checks** — Check access rules and production settings from the application directory.

```sh
lazy-lanzy security check
lazy-lanzy security permissions
lazy-lanzy security check --production
lazy-lanzy security report --production --json
```

The CLI reads scaffold files without running your project. Production checks use exported environment
variables. Missing required inputs or blocking failures give a nonzero exit code. Reports separate
recommendations from unavailable checks and omit setting values. They cannot certify deployed security.
Run `uv run python manage.py check --deploy --settings=config.settings.production` in your deployment environment.

**Upgrading from releases before v0.7.7** closes public registration, limits Django admin to staff superusers and makes REST items
private to their owners. Review the [upgrade steps](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/upgrades.md)
before enabling public signup or deploying behind a proxy.

Give coding agents a local map of your application. Start in `AGENTS.md` and
`docs/AI_DEVELOPMENT.md`. Claude and Gemini use the same instructions. No account or cloud service is needed.

```sh
lazy-lanzy ai context --json
lazy-lanzy ai validate
lazy-lanzy ai validate --json
```

Run these commands inside a generated project or pass `--path`. Compare the initial choices with detected
features, registered modules, route patterns, permissions, API exposure and managed files. The report uses
static source conventions and excludes database records, uploads, environment values and free-form notes.
Check identifiers before sharing the report. Custom routes and runtime settings require manual review.

Validation exits nonzero for stale guidance, broken local links, unsupported components and detected
policy or catalog drift. Read warnings even after a successful check. Review `lazy-lanzy docs --dry-run`
before refreshing managed blocks with `lazy-lanzy docs`. The refresh preserves developer notes.
Projects created with `--no-docs` can opt in with the same command.

Dashboard projects include versioned JSON under `design/` for components, patterns, motion, themes and
tokens. See the Documents example in the generated AI guide for schema choices, approval rules and private
attachment decisions. Always test application-specific authorization and review the rendered interface.

## Django shortcuts

Installing Lazy-Lanzy with `uv tool install lazy-lanzy` puts these commands on your PATH.
Run them beside `manage.py` in any trusted Django project using uv. Type `uvd` or
`lazy-lanzy shortcuts` to list them. Each shortcut forwards arguments to
`uv run python manage.py` and uses the application's environment.

| Shortcut | Django command |
| --- | --- |
| `uvm` | `makemigrations` |
| `uvmi` | `migrate` |
| `uvsu` | `createsuperuser` |
| `uvr` | `runserver` |
| `uvc` | `check` |
| `uvt` | `test` |
| `uvsh` | `shell` |
| `uvdb` | `dbshell` |
| `uvsm` | `showmigrations` |
| `uvsq` | `sqlmigrate` |
| `uvcs` | `collectstatic` |
| `uvdu` | `dumpdata` |
| `uvlo` | `loaddata` |
| `uvpw` | `changepassword` |
| `uvd <command>` | Any built-in or custom management command |

```sh
uvm orders
uvmi --plan
uvmi
uvsu
uvr 8080
```

`uvm` only creates migration files. Review them before applying with `uvmi`.
Use `uvd help` to list project commands, `uvd seed_portfolio` for the portfolio starter,
or `uvd help migrate` for Django's options. `uvt` runs Django's test runner.
Use `uv run pytest` for the generated pytest suite.

## Adaptive dashboard metrics

Use the shared Cotton component inside a metric grid. Fetch only aggregates the current user may view. Pass Decimal amounts in major units. The optional percentage is in percentage points, so 50.68 displays as 50.68%. Omit it when the denominator is zero.

```html
<section data-workspace-width="wide">
    <div class="metric-grid">
        <c-dashboard.metric_card title="Net obligations" :value="obligations"
            format="currency" currency="PHP" variant="financial"
            :percentage="utilization" caption="of authorized budget" icon="receipt" />
        <c-dashboard.metric_card title="Requests" :value="request_count" />
    </div>
</section>
```

Choose Adaptive (default), Standard, Wide, Extra wide, Fluid or Custom under Settings → Appearance → Workspace. A personal width override takes precedence. Cards support number, percentage, currency and status values. Keep existing `stat_card` calls or migrate them when you need formatting. Use `comparison` to name a real comparison period. The finance example uses synthetic figures and appears only in the development component gallery.

![Five metrics at 1120 pixels with three cards above two](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/adaptive-metrics.png)

[Mobile example](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/adaptive-metrics-mobile.png)

Open **Components → Adaptive metrics** in development. Run `lazy-lanzy ai context --json` to discover the component and guides. Run `lazy-lanzy ui check` and `lazy-lanzy ai validate` to catch invalid literal options or missing resources. Check dynamic values, focus and overflow in the browser using `design/VISUAL_QA.md`. Review [upgrade steps](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/upgrades.md) for existing applications.

## Dashboard controls

Choose a sidebar and workspace style during setup or pass `--dashboard-theme grove` to `lazy-lanzy init studio`.
Minimalist remains the default. Switch styles in Appearance or preview them in Settings.
Reset to defaults restores the project's initial choice.

![All eight visual styles in Settings with Atelier selected](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/dashboard-themes.png)

| Style | Sidebar and workspace |
| --- | --- |
| Midnight | Navy rail, cobalt selection and crisp panels |
| Paper | Parchment rail, serif headings and fine rules |
| Grove | Forest rail, rounded navigation and sage surfaces |
| Blueprint | Blue rules, square controls and a technical grid |
| Atelier | Aubergine rail, brass details and warm panels |

Filter and sort records in a mobile sheet, keep selections across pages and choose System, Reduced or Off under Appearance → Motion. Review reusable Cotton components with copyable examples in your development dashboard.

From a dashboard project with migrations applied and a local account, run these commands.

```sh
lazy-lanzy ui check
lazy-lanzy ui preview --port 8000
```

Sign in at `http://127.0.0.1:8000/components/`. The explorer is development-only. See `design/COMPONENTS.md` for properties, slots and interaction patterns. Use `ui check --json` for static checks of missing assets, unsupported literal variants, inline colors, icon labels and token drift. Also test keyboard, touch and reduced motion in a browser.

![Mobile record list](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/mobile-crud.png)
![Filter and sort sheet](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/mobile-filters.png)

Open Search with Ctrl+K or Cmd+K. Jump to a permitted page, create a record or revisit a recent change. New dashboards keep daily work on Overview and trends in Analytics. Start with `lazy-lanzy init studio --module projects --yes` or [choose components](#select-components).

You can also use `pip install lazy-lanzy` or try `uvx lazy-lanzy@latest --help`. See the [PyPI release](https://pypi.org/project/lazy-lanzy/).

| Template | Start with | Included |
| --- | --- | --- |
| `django-labb` | `lazy-lanzy init site --yes` | Clean Django + Cotton starter. Add `--dashboard` for authentication, roles, widgets and CRUD. |
| `django-portfolio` | `lazy-lanzy init folio --template django-portfolio --yes` | Projects, writing, contact inbox, light and dark themes and optional sample data via `seed_portfolio`. |
| `django-rest-api` | `lazy-lanzy init service --template django-rest-api --yes` | Django REST Framework, JWT, OpenAPI, CORS and owner-scoped item endpoints. |

### Optional custom theme editor

Run this command in a generated dashboard project to add **Settings → Appearance → Custom theme**. New projects keep the original Appearance controls until you opt in.

```sh
lazy-lanzy ui customize --dry-run
lazy-lanzy ui customize
```

Use `--path path/to/project` from another directory. Review the two template changes and four new files, deploy static files as usual, then reload the dashboard. The command stops before writing if it encounters conflicting files.

Pick any of the eight styles and a light or dark mode. Preview colors, sidebar width, navigation spacing, active indicators, top bar behavior, icons, type, panel spacing, corners and shadows. Expand the desktop sidebar to preview its width. Only links already visible to the account have icon choices.

![Custom theme editor with a Grove sidebar and record preview](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/custom-theme.png)

[Dark mode preview](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/custom-theme-dark.png) · [Mobile preview](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/custom-theme-mobile.png)

Built-in style choices take effect immediately. In **Custom theme**, type a six-digit hex color such as `#31473E` or choose a swatch. Bold labels show overrides. Review the preview and contrast hints. **Save changes** stores just this project, account, style and resolved color mode in this browser. **Cancel** restores the saved values. Switch styles or modes and return to recover the draft while the page stays loaded. In-app navigation keeps drafts in memory. Save before a full reload or closing the tab.

Use the arrow beside a field to return to its preset. **Reset this theme** stages removal of the active profile until you save. **Reset to defaults** restores the dashboard presets immediately and leaves saved custom profiles intact.

```sh
lazy-lanzy ui customize --status --json
lazy-lanzy ui customize --dry-run
lazy-lanzy ui customize
lazy-lanzy ui check
```

Status reports absent, disabled, enabled, incomplete or conflicting. It lists modified and outdated files separately. All editor operations support `--json`. Inspect `changed_paths` on a dry run before enabling or repairing. Exit codes are 0 for success, 1 for a broken installation or blocked change and 2 for invalid options or unsupported starters. A locally edited file can be valid but still block an update. Review conflicts in version control before retrying.

Run `lazy-lanzy ui customize --disable` and reload to hide the controls and stop applying overrides. The four files and saved browser preferences remain available for reactivation.

### Reusable theme presets

In **Settings → Appearance → Custom theme → Theme presets**, name the current preview and choose **Save preset**. Presets stay in this browser for this account and project. Choose **Preview preset** to reuse one or **Preview copy** to copy saved overrides from another style or color mode. Deleting a preset leaves saved profiles alone.

**Export preview** downloads `dashboard-theme.json`. **Import JSON** validates the file locally before replacing your draft. Previewing replaces unsaved edits, so save a preset first if you want to keep them. Choose **Cancel** to restore the saved profile or **Save changes** to apply the preview. The destination style supplies defaults for unspecified fields.

Version 1 accepts up to 16 KiB of JSON with known design values and standard icon slots for Overview, Analytics, Users and Settings. Only visible links receive icons. Names, account details, routes, module icons and application data stay out of exports. Unknown fields, invalid colors, unsupported icons and out-of-range measurements are rejected.

```json
{"version":1,"settings":{"sidebar":"#254335","rail":256},"icons":{"overview":"calendar"}}
```

![Reusable theme presets](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/theme-presets.png)

To update an existing editor, review `lazy-lanzy ui customize --diff` before running `lazy-lanzy ui customize`. See [managed updates and rollback](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/upgrades.md#managed-editor-updates-and-rollback).

## Accessibility and query budgets

Use Tab to reach a widget handle. Arrow keys adjust the layout, Home and End move to a limit, and Escape cancels dragging. Named action buttons and status announcements identify the affected widget. See [measured query budgets](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/performance.md) for regression tests and scope.

## Dashboard design

Each generated dashboard includes a versioned design source in `design/tokens.json`. Run `uv run python design/build.py` from the generated project to update CSS variables and `design/REFERENCE.md`. Follow the generated UI guide when extending the shell. Keep the default styles or switch to Glass, Neumorphic, compact density or a different accent from Appearance.

Search lists authorized destinations and create actions. Type to filter, navigate with arrow keys, press Enter to open a result or Escape to return. Module shortcuts on Overview follow local usage for that account and browser. Set `DASHBOARD_MODULE_ICONS` in Django settings to override module icons. Existing page definitions and personal layouts survive upgrades.

![Search pages and actions](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/search.png)

## Personal dashboards

Open **Customize** and choose **Personalize** to save your own version of Overview, Analytics or a custom page. Use **Reset layout** in the editor to follow the current default again. Superusers manage **Role defaults**. A personal layout wins, followed by the first configured Manager, Analyst or Viewer default, then the shared page. Every widget still checks current permissions.

When upgrading a dashboard, run `uv run python manage.py migrate` before restarting. The new accounts migration stores preferences in the database. Shared JSON remains compatible.

## Visual widget editor

Sign in as a superuser, open **Customize** and choose **Add widget** on an empty page or **Edit dashboard** on an existing one. Configure content, data sources, order and responsive widths beside a live preview. **Save changes** publishes the shared layout. **Cancel** discards the draft. Each viewer keeps their existing data permissions.

Drag a dotted grip in the list or preview onto another widget to move it to that position. Select **Desktop**, **Tablet** or **Mobile** and drag the double arrow to set the width from 1 to 12 columns. Only the selected width changes. Press **Escape** to cancel a drag.

| Keyboard control | Move grip | Resize handle |
| --- | --- | --- |
| Arrow keys | Up or left moves earlier, down or right moves later | Left or down narrows, right or up widens |
| Home / End | First / last position | 1 / 12 columns |

Tab to a handle or use the expanded widget’s Move up, Move down and numeric width controls. All changes stay in the draft until you save.

![Editing a dashboard with a live preview](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/editor.png)

The browser and CLI share `config/pages/*.json`. Use a persistent writable volume for that directory or set `DJANGO_WIDGET_READ_ONLY=1` for preview only. See the generated `docs/WIDGET_GUIDE.md` for deployment and recovery.

## Blank dashboard and widgets

Use the blank project above to build an Overview from your own records. The standard preset uses the same renderer with summary cards, charts, a comparison table and recent records. Both presets keep the labb sidebar, role checks and modal dialogs.

```sh
cd studio
lazy-lanzy add crud projects
uv sync
uv run python manage.py migrate
lazy-lanzy widgets
lazy-lanzy add widget stat-card --page overview --module projects --title "Total projects" --span 4
lazy-lanzy add widget recent-records --page overview --module projects --title "Recent projects" --span 8
lazy-lanzy docs
lazy-lanzy check --strict
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open [the local dashboard](http://127.0.0.1:8000/) and sign in. Add records through Projects. Use `lazy-lanzy add page reports --blank` to create another protected page. Edit the ordered widgets in `config/pages/*.json` to rearrange or resize them. See the generated `docs/WIDGET_GUIDE.md` for responsive settings and permissions.

## Generated previews

![Widget catalog from the CLI](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/cli.png)

![Standard dashboard with example project records](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/dashboard.png)

![Blank dashboard for an administrator](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/blank.png)

![Portfolio after running seed_portfolio](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/folio.png)

![REST API documentation](https://raw.githubusercontent.com/lanzy-lanzy/lazy-lanzy/v0.7.16/docs/assets/api.png)

## Commands

| Command | Purpose |
| --- | --- |
| `lazy-lanzy` | Displays the welcome screen with available commands and quick-start examples. |
| `lazy-lanzy init` | Guided interactive or `--yes` noninteractive project creation across `django-labb`, `django-portfolio`, and `django-rest-api`. |
| `lazy-lanzy check` | Read-only grouped project health validation with `--strict`, `--verbose`, and `--json`. |
| `lazy-lanzy docs` | Idempotent refresh of generated documentation blocks while preserving user-maintained blocks; supports `--dry-run` and `--diff`. |
| `lazy-lanzy upgrade` | Previews and applies verified updates from 0.5.0 and supported 0.6.x releases offline with highlighted diffs. |
| `lazy-lanzy add crud` | Adds an editable Django app, permission checks, dashboard views and navigation (`django-labb` dashboards). |
| `lazy-lanzy templates` | Lists all available templates (`django-labb`, `django-portfolio`, `django-rest-api`) separately from clearly marked roadmap presets. |

### Available templates (scaffold v0.7.14)

```powershell
# Full-stack Django + labb (default)
lazy-lanzy init my-app --template django-labb --yes

# Editorial Portfolio with sample seeder
lazy-lanzy init my-portfolio --template django-portfolio --yes

# REST API Ready (DRF + OpenAPI 3 + JWT)
lazy-lanzy init my-api --template django-rest-api --yes
```

#### `django-labb` (v0.7.14):

- **Django 5.2 LTS** with Django Templates, split settings (`base`, `development`, `production`), SQLite, and `uv`.
- **labb 0.5** (`labbui`) component library and **django-cotton 2.10** components: real `<c-lb.*>` components and project components under `templates/cotton/components/`.
- **Tailwind CSS 4.3 + daisyUI 5.7** configured through `labb.yaml`, `package.json`, and `static_src/input.css`, with a real prebuilt minified stylesheet committed at `static/css/output.css` so the app is styled before Node is installed.
- **Working pages and endpoints:** a server-rendered home page at `/`, a JSON health endpoint at `/health/`, and Django admin at `/admin/`.
- **Three registered apps:** `apps.core` (home/health), `apps.accounts` (dashboard authentication or a clean starter placeholder), `apps.common` (abstract `TimeStampedModel`). No fake models, tables, or auth flows are claimed.
- **Tests and lint (optional, enabled by default):** pytest + pytest-django suite and Ruff configuration in the generated `pyproject.toml`.
- **AI-facing documentation (optional, enabled by default):** `AGENTS.md` is the main cross-agent instruction file; `GEMINI.md` and `CLAUDE.md` point to it; `ARCHITECTURE.md`, `DEVELOPMENT.md`, `CONTRIBUTING.md`, and eight core references plus dashboard and widget guides when enabled under `docs/` are generated from the actual scaffold and available metadata, based only on facts the generator and inspection can verify. Every generated Markdown file separates a **managed block** (refreshed by `lazy-lanzy docs`) from a **user-maintained block** (never overwritten).

Planned presets (`django-basic`, `django-enterprise`, `django-htmx`, `fastapi`, `python-cli`, `python-library`) are registered only as clearly marked **roadmap** entries. They are not advertised as working and cannot be selected in 0.7.16; `lazy-lanzy templates` shows the distinction. Future commands such as `add authentication`, `add audit-logs`, and `docs sync` are roadmap ideas only — they do not exist in this release.

## Select components

Run `lazy-lanzy init studio`. Choose a starter, feature preset and capabilities. The web starter offers four starting points.

| Feature preset | Starting point |
| --- | --- |
| `minimal` | Clean starter. Docs and tests follow the normal defaults. |
| `standard` | Adds sign-in and POST sign-out to the labb site. |
| `advanced` | Full labb dashboard with personal layouts. |
| `custom` | Compose features individually from the clean starter. |

Portfolio and REST retain their own built-in features. Use `--preset blank` or `--preset standard` separately for dashboard **content**. The default `init studio --yes` still produces a clean labb site. For standalone authentication, migrate, create a user and visit `/login/`. The homepage remains public.

In the feature picker use arrows, Space or 1–9. Press `/`, type a search term and press Enter to finish searching. Search again with an empty term to clear. Use `?` for details, `u` for undo and Left to revisit presets. Enter accepts the choices and Esc cancels feature selection. Required entries follow the selected features or flags. With `--plain`, toggle comma-separated IDs or numbers and press Enter at the next prompt to continue. Try `public-landing,crud,role-defaults` to set up a public homepage, protected workspace and a guided module.

~~~powershell
lazy-lanzy init accounts-site --component authentication --no-dashboard --yes
lazy-lanzy init workspace --feature-preset advanced --preset blank --json
lazy-lanzy doctor
lazy-lanzy doctor --path accounts-site --json
lazy-lanzy inspect --path accounts-site --json
lazy-lanzy features --path accounts-site
~~~

`doctor` checks interpreter and tool availability and project dependency declarations. `inspect` reads the manifest, module registry, generated settings defaults and filesystem without loading the app. Runtime overrides are excluded. `features` compares configured capabilities with compatible options. Installation detection uses the local virtual environment. Exit 0 indicates success, 1 flags missing prerequisites or files, and 2 indicates unavailable inspection. Use `check --strict` for deeper validation.

~~~powershell
lazy-lanzy components
lazy-lanzy components --json
lazy-lanzy init studio --component public-landing,role-defaults --module projects --dry-run
lazy-lanzy init studio --component public-landing --component role-defaults --module projects --json
lazy-lanzy init studio --component public-landing,role-defaults --module projects --yes
~~~

The preview commands do not create files, install dependencies or run lock commands. The JSON plan lists requested and resolved components, reasons for dependencies, planned files and install commands. Use --verbose to list files during interactive review. Dependency installation can create additional environment and build artifacts. The manifest records the initial resolved set. Later project changes belong in the generated code and module registry.

| Selection | Result |
| --- | --- |
| `dashboard` or `public-landing` | Django + labb workspace with personal layouts by default. Public landing moves the workspace to /dashboard/. |
| `crud` | Dashboard and module builder. In non-interactive mode supply --module. |
| `widget-editor`, `role-defaults`, `personal-layouts` | Shared, role or personal editing. Higher levels include the underlying editors. Use --layouts fixed for file-only layouts. |
| `portfolio` or `contact-inbox` | Standalone Django Portfolio. |
| `rest-api`, `jwt` or `openapi` | Standalone Django REST API. |

Choose one starter per project. Portfolio, REST API and the labb dashboard each own project routes and settings. Cross-starter combinations are rejected in v0.7.16. Existing --template, --dashboard, --module, --docs and --tests flags remain supported. Conflicting requests such as --component dashboard with --no-dashboard fail before generation.

## Interactive project setup

Run `lazy-lanzy init my-app`. Each menu prints its choices once. Use Up or Down to change the answer, or press a number and Enter. Use `--plain` for numbered text prompts. Pass `--yes` to skip all questions.

Choose Django + labb for a clean site or a sidebar dashboard. Portfolio and REST API are separate starters. The dashboard always includes login, account management and permission checks. Choose a theme and a standard or blank preset. In **Dashboard setup**, add modules before connecting widgets to them. Add custom pages, then choose each widget's page, data source and width. Choose **Review choices** to inspect your setup or **Undo last change** to go back one change at a time. Choose **Continue** to finish and confirm generation.

For a custom module, select **Add CRUD module** and then **Choose fields here**. Start with the main text field. Add fields, then select columns, search, sorting, filters and CSV fields using comma-separated numbers. Exports start disabled until you select fields. You can also import a JSON schema.

Inside an existing dashboard, run `lazy-lanzy add` to choose a module, page or widget. Use `lazy-lanzy add --dry-run` to preview the change. After creating a module, run migrations, refresh enabled documentation and check the project.

You can also use flags. From a folder with your schema, run

~~~powershell
lazy-lanzy init workspace --yes --preset blank --module projects --module tickets=tickets.json --layouts roles --public-landing
~~~

| Option | Effect |
| --- | --- |
| `--module projects` | Create a standard CRUD module. Repeat for more modules. |
| `--module tickets=tickets.json` | Generate fields, filters and export rules from a local JSON schema. |
| `--public-landing` | Use a public homepage and protect the workspace at /dashboard/. |
| `--layouts personal` | Allow personal dashboards, role defaults and shared editing. This is the default. |
| `--layouts roles` | Superusers can edit shared and role layouts. Personal overrides are disabled. |
| `--layouts shared` | Superusers edit a single shared layout. |
| `--layouts fixed` | Maintain layouts in the project files. The web editors are disabled. |

Set `DASHBOARD_LAYOUTS` in config/settings/base.py to change editing policy later. Generated modules and pages are staged with the project. For existing applications use `lazy-lanzy add crud`, `lazy-lanzy add page` and `lazy-lanzy add widget` to preserve existing work.

## Optional dashboard

```powershell
uv run lazy-lanzy init inventory-system --dashboard --yes
uv run lazy-lanzy init sales-portal --dashboard-theme glass --yes
```

The clean starter remains the default. Dashboard projects include a protected overview at `/`, Analytics at `/analytics/` and browser preferences at `/settings/`. Add a module and grant View to populate reports. See the generated `docs/DASHBOARD_GUIDE.md` for examples.

Minimalist, Glass, Neumorphic (experimental), Midnight, Paper, Grove, Blueprint and Atelier support light, dark and system modes. Select Standard or Bento independently in Appearance. Brand color changes the project marks and active navigation. Accent color changes the charts, links and controls. Compact density reduces spacing. Reset to defaults restores the generated style, system mode, Standard layout, comfortable density, graphite colors and compact sidebar.

Dashboard projects include an interactive component gallery at `/components/` under development settings only. The gallery uses sample data and has no production route.

Local Alpine.js 3.14.9 and Unpoly 3.12.0 assets and prebuilt CSS support offline use after Python setup. Use `--no-dashboard` to skip the interactive question. It conflicts with `--dashboard-theme`.

Set `LAZY_LANZY_BROWSER=1` and `LAZY_LANZY_INTEGRATION=1` and run `uv run pytest tests/test_integration.py` to test each generated dashboard with a temporary test owner. Use `PLAYWRIGHT_CHANNEL=chrome` for installed Chrome or install Chromium with `uv run --with playwright playwright install chromium`.

## Dashboard accounts

Run `uv run python manage.py migrate` and `uv run python manage.py createsuperuser`, then sign in at `/login/`. Registration at `/register/` is disabled by default. Set `DJANGO_PUBLIC_SIGNUP=true` only for intentional public enrollment. Django admin requires an active staff superuser.

### Roles and permissions

Run `uv run python manage.py createsuperuser` after migrating. Sign in as that user and open **Users** at `/users/` (or `/dashboard/users/` in public landing mode). Search by username or email, select a role and save. A page reload refreshes the menu after a role change.

| Dashboard group | Access |
| --- | --- |
| Dashboard Viewer | Overview, personal appearance settings and the development gallery. New registrations receive this group. |
| Dashboard Analyst | Viewer pages and Analytics via `auth.view_dashboard_analytics`. |
| Dashboard Manager | Analyst pages and user management via `auth.manage_dashboard_users`. Can assign Viewer or Analyst and activate or deactivate ordinary users. |

Only superusers can appoint or edit Managers through Users. Self-edits, staff, superusers, custom groups and individual grants are protected. Use Django admin for exceptional accounts. Staff access alone grants no dashboard permissions. Views and menus check effective Django permissions, including direct grants. All signed-in users get the base Viewer pages, even without a group.

Request recovery at `/password-reset/`. In development the link appears in the runserver terminal. Production uses an SMTP relay with STARTTLS. Set `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD` and `DJANGO_FROM_EMAIL` in the server environment. Never commit real credentials.

By default `/`, `/analytics/` and `/settings/` require sign-in. Set `DJANGO_PUBLIC_LANDING=true` in the process environment and restart to use `/` as a public landing page. The named routes move to `/dashboard/`, `/dashboard/analytics/` and `/dashboard/settings/`. Old Analytics and Settings links redirect with their query strings. Account URLs, the public `/health/` endpoint and the development-only `/components/` URL stay in place. Use named URLs in templates so links work in both modes.

## Generate a CRUD module

### Custom fields in v0.7.0

Save [tickets.json](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/src/lazy_lanzy/examples/tickets.json) in your dashboard project. The schema creates an editable form, detail page, searchable table, permission checks, migrations and optional tests.

~~~powershell
lazy-lanzy add crud tickets --schema tickets.json --dry-run
lazy-lanzy add crud tickets --schema tickets.json
uv run python manage.py migrate
lazy-lanzy docs
lazy-lanzy check --strict
~~~

Filter by priority and due date. Only subject and priority can be exported, with both View and Export. Use [the schema guide](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/schema.md) for supported types and status mapping. After generation, edit Django code and add migrations. The JSON is generation input only.

### Standard fields

From a generated dashboard project with the Lazy-Lanzy CLI installed, run

~~~powershell
lazy-lanzy add crud products --dry-run
lazy-lanzy add crud products
lazy-lanzy add crud suppliers
uv run python manage.py migrate
lazy-lanzy docs
lazy-lanzy check --strict
uv run pytest
~~~

Skip pytest for projects created without tests. The docs command refreshes managed sections and enables documentation if it was disabled. Skip it to keep docs disabled. Restart the server after adding modules. Use `--path` to select a project from elsewhere. Use lowercase Python names such as `stock_items` and specify irregular singulars with `--model Person` for `people`.

Each module creates an app under `apps/` with a model, initial migration, admin registration, form, views, routes, templates and optional tests. Customize the starter name, description and active fields there. Run `makemigrations` and `migrate` after model changes. The registry in `config/crud.json` connects installed apps, URLs and sidebar entries. Existing modules are never regenerated. Check custom URL prefixes for collisions first.

Products appear at `/products/` or `/dashboard/products/` in public landing mode. Search matches name and description. Status filters and pagination keep the current query. Use the named routes `products:list`, `products:detail`, `products:create`, `products:edit` and `products:delete`.

Sign in as a superuser. In Django admin create a separate group, grant `products.view_product` and any of `products.add_product`, `products.change_product` and `products.delete_product`, then add users to it. Keep the reserved dashboard groups unchanged. Accounts with custom groups are managed through Django admin. Refresh the dashboard to update navigation. Every page requires View and each write also requires its own permission. By default these grants cover the module. Define `RECORD_SCOPES` in settings for narrower visibility. An `owner` foreign key to the user model automatically limits ordinary users to their own rows.

## Sidebar and dialogs

Users and Settings sit at the bottom of the sidebar. Staff can open Django Admin from the account menu. Health and the development gallery remain available by URL. Use the icon on the sidebar edge to expand or collapse it. Edit `apps/core/navigation.py` to group custom routes. For two links sharing a namespace, list each link's detail and edit routes in `view_names`. An exact route wins over a listed view, then the namespace fallback.

Add, Edit, Delete and short record previews use Unpoly dialogs. Descriptions over 320 characters open on a full page. Keep regular links for complex details. For a custom form, follow the generated module's templates and views. Use `up-layer="new" up-mode="modal" up-target="#record-layer"`, preserve CSRF and permissions, render invalid forms in the same layer and call `modal_or_redirect` only after a successful write. Test Escape with unsaved edits, an invalid submission, a successful save and a direct visit with JavaScript disabled.

Table toolbars, filter/batch controls, and CRUD row actions (`View`, `Edit`, `Delete`) pair visible text labels with local SVG icons from `templates/cotton/components/icon.html` (`eye`, `edit`, `trash`, `plus`, `plus-circle`, `minus-circle`, `download`, `filter`, `sliders`), wrapped in `.table-actions` so row buttons stay aligned horizontally right-aligned.

## Work with application records

The dashboard counts records in registered modules the signed-in user can view. Analytics also requires `auth.view_dashboard_analytics`. The period filters creation counts for surviving records over at most 366 days. Totals and status counts describe current rows. Deleted records and earlier edits have no history here. Check `apps/core/reports.py` when changing model fields. Put shared row restrictions in `visible()` in `apps/core/tables.py` and test the list, detail, writes, reports and downloads with two users.

Filter a list, choose a page size, sort a heading and hide a column. Open Edit, save and check that the query survives. Generated forms support full-page navigation without JavaScript. Select rows across pages or select all matching rows and uncheck exceptions. A filter change starts a new selection. Up to 5,000 rows can be selected for 30 minutes. Confirm activation, deactivation or deletion within 10 minutes. If a row changes or disappears, review the entire selection again. Users supports bulk status changes only for eligible accounts. Use Django admin for privileged and custom access.

For example, grant `products.view_product` and `products.export_product` in Django admin after migration. Set `EXPORT_FIELDS = ("name", "active")` in `apps/products/table_config.py` to restrict downloads. Try page, filtered and selected CSV downloads. Verify the header, then revoke Export and verify the download is denied. Column visibility is a preference, never an access rule.

After adding modules run `lazy-lanzy docs`, `lazy-lanzy check --strict` and `uv run pytest`. Give an AI assistant the generated AGENTS.md when enabled, the relevant module and a specific task such as "Add a due date to Projects, create a migration and test filtering. Keep it out of CSV." Review the diff and test permission denials before deploying.

## Upgrade an existing project

Back up your project and database, then run `lazy-lanzy upgrade --check` and `lazy-lanzy upgrade --diff` in the project directory. Review conflicts before `lazy-lanzy upgrade --apply`. Upgrades preserve v0.6.5 and v0.6.6 page definitions and presets. Earlier dashboards receive standard pages. Keep your own page definitions under version control. See the [upgrade guide](https://github.com/lanzy-lanzy/lazy-lanzy/blob/v0.7.16/docs/upgrades.md) for migration and rollback steps.

## Requirements

- **Python 3.11+** to run Lazy-Lanzy itself.
- **uv** is recommended for running the CLI and required to work with a generated project (the generated project pins Python in `.python-version` and uses `uv` commands).
- **Node.js 20+ and npm** are only needed to rebuild a generated project's CSS (`npm install`, `uv run labb build`). The generated app runs without Node because the stylesheet is prebuilt.

## Installation

Install from PyPI or run directly with `uvx`:

```bash
# Run the latest release without installing
uvx lazy-lanzy@latest --help

# Or install as a persistent tool
uv tool install lazy-lanzy
lazy-lanzy --help

# Upgrade an existing tool installation
uv tool upgrade lazy-lanzy

# Or install with pip
pip install lazy-lanzy
```

For developing Lazy-Lanzy itself from a local checkout, see [Local development from source](#local-development-from-source).

## Quick start

```bash
# Interactive: prompts for every option (including auto-installing uv + npm + labb build)
lazy-lanzy init

# Noninteractive with defaults (fast, offline-safe)
lazy-lanzy init procurement-system --template django-labb --yes

# Noninteractive + install Python & Node dependencies and build CSS in one command
lazy-lanzy init procurement-system --install --yes
```

Then work in the generated project:

```bash
cd procurement-system
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/> for the home page, <http://127.0.0.1:8000/health/> for the JSON health check, and <http://127.0.0.1:8000/admin/> for Django admin. The prebuilt stylesheet loads immediately. To rebuild CSS after changing templates or CSS sources:

```bash
npm install
uv run labb build   # one-off minified build
uv run labb dev     # watch templates and CSS while developing
```

### `init` options

```text
lazy-lanzy init [PROJECT_NAME] [OPTIONS]
```

| Option | Description | Default |
| --- | --- | --- |
| `PROJECT_NAME` | Directory name, title, and Python module base. ASCII letters, digits, `-`, `_`; must start with a letter; max 64 chars. | Prompted when interactive |
| `--component`, `--components` | Repeat or combine feature IDs with commas | Automatic |
| `--dry-run`, `--json` | Preview configuration in text or JSON without writing | Off |
| `--template`, `-t` | Template preset ID | `django-labb` |
| `--output-dir`, `-o` | Directory that will contain the new project folder | Current directory |
| `--python-version` | Generated project's Python version: `3.11`, `3.12`, `3.13`, or `3.14` | `3.12` |
| `--database` | Database backend; v0.7.16 supports only `sqlite` | `sqlite` |
| `--dashboard` / `--no-dashboard` | Add a protected dashboard, account flows and appearance controls | Disabled |
| `--preset` | Enable the dashboard with `standard` or `blank` content, independent of the theme | `standard` |
| `--dashboard-theme` | Set the sidebar and workspace style. Choose from Minimalist, Glass, Neumorphic (experimental), Midnight, Paper, Grove, Blueprint and Atelier | `minimalist` |
| `--docs` / `--no-docs` | Generate AI-facing documentation (`AGENTS.md`, pointers, guides, `docs/`) | Enabled |
| `--tests` / `--no-tests` | Generate `tests/` and pytest/Ruff configuration | Enabled |
| `--yes`, `-y` | Never prompt; use flags and defaults. Required when stdin is not a terminal | Off |
| `--force`, `-f` | For a non-empty destination, replace **only** generated non-documentation files that differ; existing Markdown docs and user blocks are preserved, and nothing is deleted | Off |
| `--lock` | Run a real `uv lock` in staging to create `uv.lock` (requires `uv` and network access) | Off |
| `--install` / `--no-install` | Run `uv sync`, `npm install`, and `uv run labb build` after generation so `.venv/`, `node_modules/`, and CSS are ready immediately | Prompted (`Yes`) when interactive; off with `--yes` unless `--install` is passed |

Unsafe names (empty, leading digits, spaces, path separators, `.`/`..`, Windows reserved names, non-ASCII) are rejected with exit code 2 before anything is written. Without `--yes`, a non-terminal stdin is rejected with a hint to use `--yes` rather than hanging.

### Generated django-labb project layout

```text
<project>/
├── AGENTS.md, GEMINI.md, CLAUDE.md
├── README.md, ARCHITECTURE.md, DEVELOPMENT.md, CONTRIBUTING.md
├── docs/                         # Includes WIDGET_GUIDE.md on dashboards (when AI docs enabled)
├── config/
│   ├── settings/{base,development,production}.py
│   ├── urls.py, asgi.py, wsgi.py
│   └── pages/, page.schema.json   # dashboard only
├── apps/{core,accounts,common}/
├── apps/widgets/                 # dashboard only
├── templates/
│   ├── base.html
│   ├── cotton/components/{site_header,site_footer}.html
│   └── core/home.html
├── static/{css/output.css,js/,images/}
├── static_src/input.css
├── tests/                        # when tests enabled
├── .env.example, .gitignore, .python-version
├── labb.yaml, package.json, pyproject.toml, manage.py
└── .lazy-lanzy.json              # manifest: options, files, versions
```

When `--no-docs` is used, only `README.md` is generated and the manifest records `ai_docs: false`; running `lazy-lanzy docs` later creates the remaining guides. When `--no-tests` is used, `tests/` and the dev dependency group/Ruff/pytest configuration are omitted, and the generated docs describe that accurately.

## Safety and overwrite policy

- **Staged generation:** files are rendered into a temporary staging directory next to the destination and committed only after generation (and optional `uv lock`) succeeds. A failure or interruption removes the staging directory and leaves the destination untouched.
- **Collision detection before writing:** a non-empty destination without `--force` fails with exit code 1 and lists existing entries. Existing empty directories are replaced safely.
- **`--force` never deletes and never touches existing Markdown docs:** it compares each staged file with the existing destination. Identical files stay untouched; differing generated code/config files are backed up and replaced atomically; new generated files are created. **Existing documentation files (including `README.md`, `AGENTS.md`, and `docs/*.md`) are never overwritten by `--force`**, because they can contain user-maintained blocks; refresh their managed blocks separately with `lazy-lanzy docs`. Unrelated files, `.env`, and other secrets are preserved. Before replacing code/config files interactively, it shows the exact list of files to replace and asks for confirmation (use `--yes` to accept noninteractively); afterwards it reports exactly what was created, replaced, unchanged, preserved documentation, and preserved unrelated files. If a write fails, replaced files are restored and newly created files are removed.
- **No shell injection:** the generator writes files directly; the only subprocess is `[uv, "lock"]` via an argument list with `shell=False`, and only when `--lock` is passed. No network access happens during generation unless `--lock` is explicitly requested.
- **User Markdown is never overwritten:** `lazy-lanzy docs` edits only the block between `<!-- lazy-lanzy:managed:begin -->` and `<!-- lazy-lanzy:managed:end -->`. Missing markers, duplicate markers, overlapping blocks, unreadable files, or non-files are reported as conflicts/skips and left untouched. Files with markers absent (not created by Lazy-Lanzy) are skipped.
- **Real `uv.lock` only:** `uv.lock` is never fabricated. With `--lock`, a real `uv lock` runs in staging before docs are rendered so the docs can reflect whether the file exists. If `uv` is missing, the command fails, or times out, the project is still generated and the CLI reports the limitation plus next steps (`uv lock` inside the project).

## Command reference

### `lazy-lanzy check [PATH] [--path PATH] [--strict] [--json]`

Read-only validation of a generated project with actionable diagnostics:

- manifest validity and recorded file lists vs. actual scaffold files;
- expected settings, URLs, apps, templates, static artifacts, `.env.example`, `.gitignore`, `package.json`, `.python-version`;
- Django settings wiring (apps, middleware, templates, Cotton, labb, SQLite, static files);
- production hardening guards (`DEBUG`, `SECRET_KEY` length/prefix checks, `ALLOWED_HOSTS`, HTTPS/security flags);
- `labb.yaml`, `input.css`, compiled `output.css`, base/home templates;
- documentation presence, managed blocks, freshness, marker layout, and relative Markdown links.

Exit code is `0` on pass and `1` on failure. Warnings alone still pass unless `--strict` is given. `--json` prints a machine-readable report. Nothing is modified.

### `lazy-lanzy docs [PATH] [--path PATH] [--dry-run] [--diff]`

Deterministic documentation refresh:

- creates missing managed guides with a placeholder user block;
- refreshes only managed blocks in documents whose markers are valid;
- skips existing files that are not managed by Lazy-Lanzy;
- reports conflicts and exits `1` without writing conflicting files (safe updates to other files still apply);
- updates `.lazy-lanzy.json` to list all generated documents (15 for clean projects, 16 for dashboards) and `ai_docs: true` when files are written;
- `--dry-run` shows the plan without writing; `--diff` additionally prints unified diffs and never writes.

### `lazy-lanzy templates [--json]`

Shows available templates with version, supported Python versions/database, description, and post-generation steps, followed by the roadmap table where each preset is explicitly marked **not available**. Pass `--json` for machine-readable output.

### Global options

`--help` shows command help for the root command and every subcommand. `--version` prints the installed version (for example `lazy-lanzy 0.7.16`). Shell completion is available via `--install-completion` and `--show-completion`.

Output controls supported globally and across commands:

- `--quiet` / `-q`: print only essential results, required prompts, warnings, and errors.
- `--verbose` / `-v`: display detailed tasks, generated files, individual validation checks, and extra diagnostics.
- `--debug`: print redacted exception tracebacks for troubleshooting.
- `--no-color`: disable ANSI color sequences (also respects `NO_COLOR`).
- `--plain`: disable decorative symbols, animations, branding, and rich formatting for scripts and CI logs.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success (including `check` pass, `docs` up to date, dry runs without conflicts) |
| `1` | Expected operational failure: collision, generation error, `check` failure, `docs` conflict, or manifest problem |
| `2` | Usage/validation error: bad name, unsupported option/template (including planned templates), missing interactive input |
| `130` | Interrupted (Ctrl+C / abort) with no incomplete project committed |

Expected errors print a concise message and hint instead of a traceback.

## Local development from source

Requires [uv](https://docs.astral.sh/uv/) (the repo was developed and tested with uv 0.11.x).

```bash
uv sync                 # creates .venv and installs runtime + dev dependencies
uv run lazy-lanzy --help
uv run pytest           # unit and CLI tests
uv run ruff check .     # lint
```

You can also run `uv run python -m lazy_lanzy ...`. Optional heavier test groups are gated by markers/environment variables (see `tests/` and `pyproject.toml`):

- `LAZY_LANZY_INTEGRATION=1 uv run pytest -m integration`: generates a project, runs `uv sync`, Django checks/migrations, the generated pytest suite, Ruff, the production deploy check, `npm install` + `uv run labb build`, documentation freshness checks, and live HTTP requests to `/`, `/health/`, and the compiled stylesheet (needs uv, npm, and network access).
- `LAZY_LANZY_PACKAGING=1 uv run pytest -m packaging`: builds the wheel and sdist, checks their complete asset lists and metadata, installs each into a clean environment, and runs the installed `lazy-lanzy` CLI from an unrelated directory (`--version`, `init`, `check`, `docs --dry-run`, `templates`).

### Package layout

```text
lazy-lanzy/
├── pyproject.toml            # Hatchling, src layout, console script, tool config
├── README.md, CHANGELOG.md, PUBLISHING.md, LICENSE
├── src/lazy_lanzy/
│   ├── cli.py                # Typer + Rich CLI (init, check, docs, templates)
│   ├── config.py             # options, validation, dependency specs
│   ├── registry.py           # template registry (available + roadmap)
│   ├── generator.py          # staging, rendering, safe commit, real uv lock
│   ├── inspection.py         # manifest + read-only project inspection
│   ├── validator.py          # check implementation
│   ├── docs_generator.py     # managed-block docs planner/applier
│   ├── py.typed              # PEP 561 typing marker
│   ├── documentation/        # shared and template-specific Markdown
│   ├── pages.py, widget_schema.py
│   └── templates/{django_labb,django_portfolio,django_rest_api,crud}/
└── tests/                    # pytest suite
```

Scaffold and documentation templates are loaded with `importlib.resources` / Jinja `PackageLoader`, never relative to the current working directory, and are included in both the wheel and sdist (Hatchling includes package files automatically).

## Publishing

See [PUBLISHING.md](PUBLISHING.md) for the build, wheel/sdist smoke test, and PyPI Trusted Publishing workflow (automated via `.github/workflows/publish.yml` on GitHub Releases). Credentials are never stored in source.

## Known limitations and roadmap

- Dashboard presets and CRUD generation require `django-labb`. Portfolio and REST API have their own app layouts.
- SQLite is the only database option in 0.6.x.
- `docs`/`check` inspection is intentionally static and conservative: it parses `apps/*/apps.py`, `apps/*/models.py` via `ast`, reads `labb.yaml`, and checks file presence; it does not import project code or infer routes, field types, relationships, or business rules. Document those in user-maintained blocks.
- `uv.lock` generation requires `uv` and network access; without `--lock`, no lockfile is created.
- Authentication feature commands, audit-log commands, and `docs sync` do not exist yet; they are documented only as future ideas.
- The clean starter uses Django Templates, django-cotton, labb, Tailwind CSS and daisyUI. The optional dashboard adds Alpine.js and Unpoly.

## License

MIT — see [LICENSE](LICENSE).
