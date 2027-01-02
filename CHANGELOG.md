# Changelog

All notable changes to Lazy-Lanzy are documented in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses semantic versioning within the `0.x` line.

## [0.7.16] - 2027-01-02

### Added

- `lazy-lanzy ui review` groups audit evidence by rule and suggests minimal changes. Optional template checks flag visual decisions for human review. Responsive checks retain viewport, sidebar and skipped coverage.
- `lazy-lanzy ui recommend` checks component and pattern references in the dashboard catalog before showing reusable examples and page presets.
- `lazy-lanzy ai brief`, AI context metadata and generated Markdown explain how to preserve local changes and verify a correction. The [design review guide](docs/design-review.md) walks through a clipped metric and its retest.
- The visual QA job records before and after reports for a synthetic fixture. All eight labb-inspired styles and the 0.7.14 scaffold remain unchanged.

## [0.7.15] - 2027-01-02

### Automated Visual QA and Responsive Validation

- Add `lazy-lanzy ui audit` for read-only static checks. Use `--browser` for a local page or `--responsive` for 23 viewport and sidebar combinations. Playwright is an optional extra.
- Report layout errors, review warnings, numeric evidence, suggested fixes and skipped checks in plain text or versioned JSON. Return exit code 2 for an incomplete run.
- Exercise deliberate failures with synthetic screenshots in CI. Check generated component pages in Chrome and include the commands in AI guidance.
- Keep the v0.7.14 scaffold, preferences and application data unchanged. See the [audit guide](docs/visual-audit.md).

## [0.7.14] - 2027-01-02

### Adaptive Workspace and Accessible Workflows

- Size the header and content together. New dashboards follow page intent, with wider reports and bounded forms. Preserve legacy project defaults during upgrades.
- Preview, save, cancel and reset workspace width, alignment and spacing per account and visual profile. The optional theme editor shares the custom width.
- Add labeled table regions, numeric alignment, active filters and return navigation for generated records.
- Share page presets with the component catalog, generated design instructions, AI context and static validation. See [workspace examples](docs/workspace.md) and [migration instructions](docs/upgrades.md).

## [0.7.13] - 2027-01-02

### Adaptive Dashboard, Smart Components & AI Design Guardrails

- Add adaptive metric grids, standard, wide and fluid workspace sizes and reusable Cotton cards. Preserve legacy stat cards and remove the fixed comparison month.
- Add decimal and currency formats, progress captions, explicit availability states and a development-only five-card example.
- Supply generated design guides, metric metadata for AI tools, literal option checks and browser regressions for collisions, clipping, broken currency grouping and page overflow.
- Support upgrades from the v0.7.9 scaffold used through v0.7.12. Review the upgrade diff before applying changes.

## [0.7.12] - 2027-01-01

### Reusable Theme Presets, Import and Export

- Save named local presets and preview another profile’s settings before applying changes.
- Share design overrides and standard icon choices through validated version 1 JSON files.
- Review managed editor changes with `ui customize --diff` and restore previous verified assets with `--rollback`. The editor stays opt-in.

## [0.7.11] - 2027-01-01

### Dashboard and Theme Editor Reliability

- Inspect editor files with `lazy-lanzy ui customize --status`. Preview, enable, repair and disable support JSON. UI, project and AI checks detect incomplete installations.
- Update unmodified v0.7.10 editor assets in place. The v0.7.9 scaffold and browser profile keys are unchanged.
- Preview navigation and record controls, type hex values and review contrast hints. Drafts survive in-app navigation and color mode changes in memory. Resetting dashboard defaults preserves custom profiles.

## [0.7.10] - 2027-01-01

### Custom Theme Editor

- Added an opt-in custom theme editor for all eight dashboard styles with live previews, per-link icons, sidebar, palette and layout controls. Run `lazy-lanzy ui customize` to enable it, with `--dry-run` to preview file changes or `--disable` to remove the dashboard hooks.

- Kept the v0.7.9 scaffold compatible. Existing dashboards can opt in without regenerating the project. Local template and asset conflicts stop installation before any files change.

## [0.7.9] - 2026-12-31

### Dashboard Themes & Personalization

- Choose Midnight, Paper, Grove, Blueprint or Atelier during setup. Minimalist remains the default, and Glass and Neumorphic are still available.
- Run `lazy-lanzy init studio --dashboard-theme grove` or use the interactive style picker. Each style pairs the sidebar with the workspace.
- Switch styles in Appearance, preview them in Settings and reset to the project default. Light and dark modes, density and layout remain independent.

Update the CLI with `uv tool upgrade lazy-lanzy`. Existing dashboards need `lazy-lanzy upgrade --check` and `lazy-lanzy upgrade --diff` before `lazy-lanzy upgrade --apply`. Back up first and review local changes. No database migration is needed for the theme update from v0.7.7 or v0.7.8.

## [0.7.8] - 2026-12-31

### Django Command Shortcuts & Developer Productivity

- Add short Django commands through uv, including `uvm`, `uvmi`, `uvsu` and `uvd` for any project command. Run `lazy-lanzy shortcuts` for the list.

## [0.7.7] - 2026-12-30

### Security and application hardening

- Review expected grants, browser protections and production inputs with `lazy-lanzy security check`, `security check --production`, `security permissions` and `security report --json`.
- Apply one record scope across dashboard actions, related choices, reports, widgets and CSV. Recheck grants and the entire signed selection before bulk changes.
- Public signup now requires `DJANGO_PUBLIC_SIGNUP=true`. REST items require authentication and ownership. Django admin requires a staff superuser and blocks self-removal.
- Throttle login attempts, redact production event logs and validate hosts, origins, secrets and trusted proxy IPs. Add scheduled dependency reviews and update workflow runtimes.

Back up first. Review `lazy-lanzy upgrade --diff` and reconcile local policy changes before applying. No database migration is required for an unchanged 0.7.6 application. A TLS proxy now needs `DJANGO_TRUSTED_PROXY_IPS` when `DJANGO_BEHIND_TLS_PROXY=true`.

## [0.7.6] - 2026-12-29

### AI-assisted development

- Inspect registered application features, routes, permission names, UI components, API exposure and guidance locally with `lazy-lanzy ai context --json`.
- Run `lazy-lanzy ai validate` to detect stale documentation, invalid references, missing policy conventions and design drift. Review warnings for custom routes.
- Discover 28 Cotton components, reference patterns, theme choices and motion tokens in versioned dashboard catalogs.
- Start with AGENTS.md and follow the generated Documents exercise. The guide distinguishes schema scaffolding from custom approval and attachment policies.
- Upgrade v0.7.5 projects without new database migrations. Managed refreshes preserve developer notes.

## [0.7.5] - 2026-12-29

### Component library, mobile workflows and motion

- Browse and copy Cotton examples with `lazy-lanzy ui preview`. Check static UI conventions with `lazy-lanzy ui check --json`.
- Use mobile filter sheets, persistent selection controls and full-screen editors. Keep permission checks and signed bulk confirmations on the server.
- Choose System, Reduced or Off in Appearance. Shared tokens cover feedback, drawers, menus, navigation and reorder motion.
- Upgrade from v0.7.4 with conflict detection. No database migration is required.

## [0.7.4] - 2026-12-29

### Design System and Dashboard UX

- Generate versioned dashboard tokens, CSS variables and a design reference. Rebuild with `uv run python design/build.py`.
- Use Ctrl+K or Cmd+K to search permitted pages and actions. Customize module icons and access personal, role and shared layouts through Customize.
- Start with a permission-aware first action and a dismissible administrator checklist. New Overview pages prioritize recently updated records and frequently used modules.
- Compare real data in Analytics with clearer filters and explanations for empty or insufficient history.
- Preserve existing page definitions and saved layouts during upgrade. Review local template conflicts before applying. No new database migration is required.

## [0.7.3] - 2026-12-29

### Intelligent Application Builder

- Choose a starter and feature preset, search grouped features, inspect dependencies and undo choices before generation.
- Use `--component authentication` for standalone Django sign-in and POST sign-out. Use `--feature-preset advanced` for the previous full workspace behavior.
- Preview files, dependency reasons and install commands with `init --json` or `--dry-run`.
- Run `doctor`, `inspect` and `features` with optional JSON output to check tools and compare a project with available capabilities.
- Upgrade v0.7.2 without replacing application code or introducing database migrations.

## [0.7.2] - 2026-12-28

### Multi-select CLI and component dependency resolution

- Choose several compatible features with Space, numeric shortcuts or a comma-separated text prompt. Keep your choices while correcting a conflict.
- List components with `lazy-lanzy components`. Automate setup with repeatable `--component` flags, and inspect the plan with `init --dry-run` or `init --json`.
- Resolve required permissions, accounts, layout editors and starter dependencies automatically. Reject incompatible starters and conflicting flags before writing files.
- Record the initial components in the project manifest and generated guidance. Upgrade v0.7.1 without changing application files or database migrations.

## [0.7.1] - 2026-12-28

### Interactive Application Builder

- Fix duplicated template menus in narrow terminals. Navigate with arrows or numbers, or use numbered text prompts in plain mode.
- Build a dashboard with CRUD modules, custom fields, pages and widgets during setup. Review choices and undo changes before creating the project.
- Select personal, role-based, shared or fixed layouts and an optional public homepage. Enforce editing restrictions on the server.
- Extend existing dashboards with the guided `lazy-lanzy add` menu. Preview changes with `--dry-run`.
- Upgrade v0.7.0 dashboards without rewriting custom modules, migrations or page definitions.

## [0.7.0] - 2026-12-28

- Generate Django CRUD modules from versioned JSON via `add crud --schema`. Preview fields, permissions and migration operations before writing.
- Configure search, sorting, filters, optional status actions and explicit CSV columns in module-local Python. Use the same record visibility rules in tables and dashboard reports.
- Upgrade from v0.6.9 with migration conflict detection and refresh the generated module guide from local source. Existing modules keep their standard data and export policy.

## [0.6.9] - 2026-12-28

- Improve keyboard focus and screen reader announcements when moving, editing and removing widgets.
- Reuse report totals for matching counts and avoid repeated account eligibility checks.
- Measure layout, report and pagination queries in generated tests. Add v0.6.8 upgrade support with personal layouts preserved.

## [0.6.8] - 2026-12-28

- Save personal dashboard layouts per page and reset to the current default. Superusers can configure and reset Manager, Analyst and Viewer defaults.
- Check module and Analytics grants on every request. Reject stale saves and keep shared JSON independent of database preferences.
- Upgrade dashboards with `lazy-lanzy upgrade --apply` and apply the new accounts migration with `uv run python manage.py migrate` before serving traffic.

## [0.6.7] - 2026-12-28

- Drag the grip in the widget list or preview to reorder a shared dashboard. Resize by dragging the double arrow in the preview.
- Choose a mobile, tablet or desktop width independently. The editor snaps to a 12-column grid and keeps existing page files compatible.
- Tab to a handle and use the arrows, Home or End. Escape or an interrupted gesture cancels a drag. Move buttons and numeric fields remain available.
- Save changes to publish the layout, or cancel to discard the draft. Upgrading from v0.6.6 preserves custom pages and presets.

## [0.6.6] - 2026-12-28

- Edit Overview, Analytics and custom dashboards as a superuser. Add, configure, reorder and remove widgets with a live, noninteractive preview.
- Save shared layouts atomically or cancel without writing. Detect stale drafts and coordinate saves with the CLI.
- Keep page format 1 and existing JSON files. Support preview-only deployments with `DJANGO_WIDGET_READ_ONLY=1`.
- Upgrade v0.6.5 projects without resetting presets or customized pages. See the generated widget guide for storage and permissions.

## [0.6.5] - 2026-12-28

- Start with a blank or standard labb dashboard. Compose eight permission-aware widget types in ordered, responsive JSON pages.
- Discover widgets with `lazy-lanzy widgets`, create protected pages and preview changes with `add widget --dry-run`. Generated dashboards include a schema and widget guide.
- Keep table filters, selection and export fields isolated. Share report queries within requests and handle widget errors locally.
- Upgrade supported earlier dashboards to standard pages with conflict checks and rollback. Recognize v0.6.3 and v0.6.4 baselines.
- Correct Portfolio and REST API documentation, lint generated starters and test installed packages across all presets.

## [0.6.4] - 2026-12-27

### Multi-template expansion: Portfolio & REST API

- Generalized `registry.py`, `generator.py`, `inspection.py`, `validator.py`, `docs_generator.py`, and `cli.py` to support multiple selectable templates alongside `django-labb`.
- Added **`django-portfolio`** template: database-backed editorial portfolio with `SiteProfile`, `Project`, `Experience`, `Article`, `Testimonial`, and `ContactMessage` models, idempotent `seed_portfolio` management command, handcrafted `portfolio.css` design system, Alpine.js Light/Dark/System toggle & mobile menu, Unpoly category filtering & case-study modals, honeypot-protected contact form, SEO (`robots.txt`, `sitemap.xml`), and pytest suite.
- Added **`django-rest-api`** template: production-ready Django REST Framework backend with `drf-spectacular` OpenAPI 3 / Swagger UI (`/api/docs/`) & ReDoc (`/api/redoc/`), SimpleJWT authentication (`/api/v1/auth/register/`, `token/`, `token/refresh/`, `me/`), owner-scoped reference CRUD (`/api/v1/items/`), filtering/search/ordering, `django-cors-headers`, standardized JSON error envelopes, DB-aware `/health/`, and `APIClient` tests.
- Updated interactive `lazy-lanzy init` template selection, tailored completion screens, template-aware `check` validation, and template-aware AI documentation (`AGENTS.md` / `README.md`).

## [0.6.3] - 2026-12-27

### Modern CLI design and developer experience

- Added a modular CLI presentation layer under `src/lazy_lanzy/ui/` (`theme.py`, `console.py`, `branding.py`, `prompts.py`, `progress.py`, `summaries.py`, `errors.py`) with isolated per-invocation `UIContext` consoles (no global mutable console state).
- Introduced centralized semantic color tokens (indigo brand, cyan accent, green success, amber warning, red error, blue info) and restrained Unicode status glyphs (`◆`, `✓`, `✗`, `!`, `›`, `→`, `•`, `…`) with automatic ASCII fallbacks (`[OK]`, `[ERROR]`, `[WARN]`, `[INFO]`, `>`).
- Added a clean root welcome screen when running `lazy-lanzy` with no arguments.
- Upgraded interactive `lazy-lanzy init` with arrow-key selection menus (including dashboard style previews and Esc/Left go-back support on interactive TTYs), responsive configuration summaries, real-time task progress with elapsed timing, and tailored next-step completion screens.
- Redesigned output for `add crud` (with generated permissions and URL modes), `check` (grouped health categories + `--verbose` individual checks), `upgrade` (clear change counts, conflict list, and highlighted diffs), `docs`, and `templates`.
- Added consistent global output flags (`--quiet`, `--verbose`, `--debug`, `--no-color`, `--plain`) with secret redaction on debug diagnostics and strict stdout/stderr separation.
- Lazy-loaded heavy backend modules in `cli.py` for faster `--version` and `--help` startup.
- Decoupled CLI-only version compatibility (`COMPATIBLE_TEMPLATE_VERSIONS`) so existing `0.6.1` and `0.6.2` projects remain valid under `lazy-lanzy check` without forcing unnecessary upgrades.

## [0.6.2.post1] - 2026-12-27

- Updated `README.md` (PyPI project description) to reflect `v0.6.2`.

## [0.6.2] - 2026-12-27

- Bundled 9 standard local CRUD action SVG icons (`eye`, `edit`, `trash`, `plus`, `plus-circle`, `minus-circle`, `download`, `filter`, `sliders`) in `templates/cotton/components/icon.html`.
- Added `.table-actions` CSS helper in `static/css/dashboard.css` so multiple row action buttons sit horizontally side-by-side right-aligned instead of stacking vertically, and normalized `.dash-action svg` sizing.
- Added icons alongside text labels across table toolbars, filter/batch controls, CRUD row actions (`View`, `Edit`, `Delete`), detail pages, and delete confirmation forms.
- Added guided upgrades from `0.6.1` without database changes (`0.5.0` and `0.6.0` upgrades remain supported).

## [0.6.1] - 2026-12-27

- Moved Users and Settings to the sidebar footer and added an icon-only toggle on the desktop divider. Staff can reach Django Admin from the account menu. Health and the development gallery remain available by URL.
- Added precise active-link matching for views sharing an app namespace.
- Added themed Unpoly dialogs for short record previews, CRUD forms, user role changes and bulk confirmation. Preserved validation, filters and full-page fallbacks.
- Improved form borders and focus styling across all dashboard themes.
- Added guided upgrades from 0.6.0 without database changes. Upgrades from 0.5.0 remain supported.

## [0.6.0] - 2026-12-27

- Replaced sample dashboard data with permission-aware module totals, recent updates and creation trends.
- Added sortable, filterable tables, mobile layouts, drawers, column preferences and cross-page selection. Bulk changes recheck the selected records before committing. Users has additional account safeguards.
- Added per-module CSV permissions, explicit field lists and page, filtered or selected exports.
- Added offline upgrade previews, local migration guidance, conflict checks and rollback on write errors for 0.5.0 projects.
- Updated generated AI instructions and dashboard examples. Run migrations after upgrading and assign export permissions explicitly.

## [0.5.0] - 2026-12-27

### CRUD generation

- Added `lazy-lanzy add crud` for permission-aware dashboard apps with model migrations, admin registration, forms, filtered and paginated tables and deletion confirmation.
- Added registry-based routing and navigation, previews, collision checks, generated tests and dashboard upgrade guidance.

### Roles and permissions

- Added Viewer, Analyst and Manager groups and Django permissions for Analytics and Users.
- Added permission-aware navigation, a searchable user directory, guarded role changes and account activation controls. New registrations start as Viewers.
- Added migration guidance and access tests covering direct URLs, menu visibility and protected accounts.

### Authentication

- New dashboard projects require sign-in. Added public registration, username login, POST sign-out, a user menu and email password recovery using Django sessions and the default user model.
- Added the optional public landing page and prefixed dashboard routes with redirects for older links.
- Added generated account tests, protected-route validation, browser coverage and migration instructions. Clean starters keep their public home page.

### Appearance and component gallery

- Added an independent Bento layout, experimental Neumorphic styling, brand and accent palettes, compact density and a scoped appearance reset. The default sales dashboard retains its standard grid.
- Added a development-only interactive component gallery at `/components/` and production routing checks.
- Extended dashboard validation, generated guidance, packaged project tests and browser coverage.

### Dashboard foundation

- Added optional Django dashboard generation, configurable navigation, Cotton components, local Alpine and Unpoly assets, and persistent Minimalist and Glass preferences.
- Extended manifest inspection, strict checks and generated guidance while retaining the clean default and earlier manifest support.
- Preserved uncached development loaders by opting out of Cotton's automatic loader configuration.

## [0.1.4] - 2026-12-25

### Fixed

- **Windows UTF-8 subprocess encoding**: set `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, and `encoding="utf-8"` / `errors="replace"` when running `uv lock`, `uv sync`, `npm install`, and `uv run labb build` so `labb build` no longer fails with `UnicodeEncodeError: 'charmap' codec can't encode character '\U0001f528'` on Windows legacy code pages.

## [0.1.3] - 2026-12-25

### Added

- **Automatic dependency & CSS setup (`--install` / `--no-install`)**:
  - Interactive `lazy-lanzy init` now prompts to install dependencies (`uv sync`, `npm install`, `uv run labb build`) with default **Yes**, so `node_modules/` and `.venv/` are ready immediately and `uv run labb build` / `uv run labb dev` work out of the box.
  - Non-interactive `lazy-lanzy init <name> --yes` stays fast and offline-safe by default; pass `--install` (`lazy-lanzy init <name> --install --yes`) to run full setup in one command.
  - Gracefully skips missing tools (`uv` or `npm`) without failing generation, and tailors the Next Steps panel to show `uv run labb dev` and `uv run labb build`.

## [0.1.2] - 2026-12-25

### Added

- **CI workflow (`.github/workflows/ci.yml`)**: runs Ruff lint, unit/CLI tests across Python 3.11–3.13, and wheel/sdist packaging verification on pushes to `main` and pull requests.
- **Pre-publish test gate**: `.github/workflows/publish.yml` now runs `ruff check .` and `pytest` before building and publishing distributions to PyPI.
- **PyPI project links**: added `[project.urls]` (`Homepage`, `Repository`, `Issues`, `Changelog`) to `pyproject.toml`.
- **`lazy-lanzy templates --json`**: added machine-readable JSON output for available and roadmap templates.
- **Shell completion**: enabled Typer `--install-completion` / `--show-completion` flags.
- **Uncached development template loaders**: `config/settings/development.py` now disables `django.template.loaders.cached.Loader` so Django and Cotton template edits reflect immediately alongside `django-browser-reload`.

### Changed

- Updated `README.md` and `PUBLISHING.md` to reflect live PyPI availability (`uvx lazy-lanzy@latest`, `uv tool install lazy-lanzy`, `pip install lazy-lanzy`) and active Trusted Publishing.
- Documented `django-shortcuts` commands (`uv run django r`, `m`, `mm`, `t`) and `django-browser-reload` live reload in generated `DEVELOPMENT.md`.
- Replaced hardcoded `0.1.0` strings in registry/database error messages with `GENERATOR_VERSION`.

## [0.1.1] - 2026-12-25

### Added

- **Development CSS cache-busting (`apps/common/storage.py`)**: added `DevCacheBustingStaticFilesStorage` in `config/settings/development.py` so `/static/css/output.css` automatically includes a `?v=<mtime>` query parameter and newly rebuilt labb/daisyUI/Tailwind styles apply immediately without hard-refreshing.
- **Automatic browser reload (`django-browser-reload`)**: added `django-browser-reload>=1.18` to `[dependency-groups].dev`, enabled it in `config/settings/development.py`, and mounted `/__reload__/` in `config/urls.py` when `DEBUG = True`.
- **`django-shortcuts`**: added `django-shortcuts>=1.6` to the `django-labb` runtime dependencies and validator checks.

## [0.1.0] - 2026-12-25

Initial source release candidate. Not yet published to PyPI or TestPyPI.

### Added

- **CLI (`lazy-lanzy` / `python -m lazy_lanzy`)** built with Typer and Rich with `init`, `check`, `docs`, and `templates` commands plus `--version` and per-command `--help`.
- **`init`** with interactive prompts and noninteractive flags/prompts for project name, output directory, template, Python version (`3.11`–`3.14`), database (`sqlite`), AI documentation toggle, and tests/lint toggle; `--yes`, `--force`, and `--lock`.
- **Template registry** with explicit template IDs, versions, required variables, supported runtimes/databases, and post-generation steps. `django-labb` is available; `django-basic`, `django-enterprise`, `django-htmx`, `fastapi`, `python-cli`, and `python-library` are registered only as planned roadmap presets with helpful errors and a clear `templates` listing.
- **Runnable `django-labb` scaffold**: Django 5.2 LTS + Django Templates, labb 0.5 components via django-cotton 2.10, Tailwind CSS 4.3 + daisyUI 5.7 through `labb.yaml`/`package.json`/`static_src/input.css`, a real prebuilt `static/css/output.css`, SQLite, three registered apps (`core`, `accounts`, `common`), split settings with production hardening guards, a working home page using real labb components, a JSON `/health/` endpoint, Django admin registration, `.env.example`, `.gitignore`, `.python-version`, `pyproject.toml`, `manage.py`, and `.lazy-lanzy.json`.
- **Generated tests and lint** (optional): pytest + pytest-django tests for the home page, health endpoint, installed apps/middleware, abstract timestamp model, and production settings guards; Ruff configuration with `E`, `F`, `I`, `UP`, `B`, `DJ` rules.
- **Generated AI-facing documentation** (optional): `AGENTS.md` (main cross-agent instruction file with a seven-step workflow), `GEMINI.md` and `CLAUDE.md` pointers, `README.md`, `ARCHITECTURE.md`, `DEVELOPMENT.md`, `CONTRIBUTING.md`, and eight references under `docs/` (project overview, system architecture, database design, coding standards, UI guidelines, security, testing, deployment), rendered from the manifest and read-only inspection with managed and user-maintained marker blocks.
- **Safe generation**: staging directory with commit only on success, atomic replacement of empty destinations, pre-write collision detection and non-empty destination refusal without `--force`, `--force` replacement limited to differing generated code/config files with backups, rollback on failure/interruption, preservation of existing Markdown documentation (so user blocks are never clobbered by `init --force`), and preservation of unrelated files, `.env`, and user content.
- **Real `uv.lock` support**: `--lock` runs an actual `uv lock` in staging before docs are rendered and reports success, missing `uv`, failure, or timeout with next steps; lockfiles are never fabricated.
- **`check`**: read-only, idempotent validation with structured results, `--strict`, `--json`, actionable hints, and exit codes.
- **`docs`**: deterministic managed-block planning/applying with `--dry-run` and `--diff`, creation of missing guides, safe skipping of unmanaged files, conflict reporting without overwriting conflicting files, and manifest synchronization.
- **Packaging**: Hatchling build backend, `src/` layout, `importlib.resources`-based asset loading, packaged scaffold and documentation templates in wheel and sdist, console script entry point, MIT license, and publishing documentation for TestPyPI and PyPI Trusted Publishing.

### Known limitations

- SQLite is the only supported database in 0.1.0.
- Only the `django-labb` template is implemented; roadmap presets cannot be selected.
- Future commands such as `add authentication`, `add audit-logs`, and `docs sync` are roadmap ideas only.
- No CI workflow is included in the repository.

[0.1.0]: https://pypi.org/project/lazy-lanzy/
