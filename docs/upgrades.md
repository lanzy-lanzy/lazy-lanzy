# Upgrading generated applications

## Managed editor updates and rollback

Upgrade the CLI with `uv tool upgrade lazy-lanzy`. Keep the v0.7.9 scaffold and existing browser profiles. No database migration is required. Commit or back up local changes first. Run these commands in a project with the v0.7.10 or v0.7.11 editor enabled.

```sh
lazy-lanzy ui customize --status
lazy-lanzy ui customize --diff
lazy-lanzy ui customize
lazy-lanzy ui check
lazy-lanzy check --strict
```

The diff is read-only. The update saves the previous managed asset contents in `.lazy-lanzy/theme-rollback.json` alongside the project, outside static files. Keep this file for one-step recovery. Locally edited files block replacement. Review and merge them manually. Repeat the dry run to confirm zero changes.

Preview recovery with `lazy-lanzy ui customize --rollback --diff`. Run `lazy-lanzy ui customize --rollback` to restore the previous verified assets. Rollback requires a current enabled editor and an intact snapshot. It excludes template hooks, newly installed files, browser preferences and presets. Use `--disable` to hide a new installation. Refresh deployed static files and reload the dashboard after changes.

## Upgrade from 0.5.0, 0.6.0 through 0.7.8, or 0.6.2.post1

Commit local changes and back up the database. Run these commands from the application root with Lazy-Lanzy 0.7.12 installed.

## Dashboard Themes & Personalization

- Choose Midnight, Paper, Grove, Blueprint or Atelier during setup. Minimalist remains the default, and Glass and Neumorphic are still available.
- Run `lazy-lanzy init studio --dashboard-theme grove` or use the interactive style picker. Each style pairs the sidebar with the workspace.
- Switch styles in Appearance, preview them in Settings and reset to the project default. Light and dark modes, density and layout remain independent.

Update the CLI with `uv tool upgrade lazy-lanzy`. Existing dashboards need `lazy-lanzy upgrade --check` and `lazy-lanzy upgrade --diff` before `lazy-lanzy upgrade --apply`. Back up first and review local changes. No database migration is needed for the theme update from v0.7.7 or v0.7.8.

v0.7.8 used the 0.7.7 scaffold. Review dashboard.css, theme-init.js, theme_switcher.html and design/themes.json together. Keep the style names in sync across all four files.

## Security and application hardening

- Review expected grants, browser protections and production inputs with `lazy-lanzy security check`, `security check --production`, `security permissions` and `security report --json`.
- Apply one record scope across dashboard actions, related choices, reports, widgets and CSV. Recheck grants and the entire signed selection before bulk changes.
- Public signup now requires `DJANGO_PUBLIC_SIGNUP=true`. REST items require authentication and ownership. Django admin requires a staff superuser and blocks self-removal.
- Throttle login attempts, redact production event logs and validate hosts, origins, secrets and trusted proxy IPs. Add scheduled dependency reviews and update workflow runtimes.

Back up first. Review `lazy-lanzy upgrade --diff` and reconcile local policy changes before applying. No database migration is required for an unchanged 0.7.6 application. A TLS proxy now needs `DJANGO_TRUSTED_PROXY_IPS` when `DJANGO_BEHIND_TLS_PROXY=true`.

Check expected permissions with `lazy-lanzy security permissions`. Preserve the shared access checks in
custom views and review managed file conflicts before `lazy-lanzy upgrade --apply`. Confirm login,
password recovery, API clients, CSV and admin access with test accounts. Enable enrollment only if
needed. Run `lazy-lanzy security check --production` with the real process environment.


From v0.7.5, preview `lazy-lanzy upgrade --check` and `lazy-lanzy upgrade --diff`.
The upgrade adds versioned design catalogs to dashboards and refreshes managed guidance where enabled.
Review existing files at new paths before applying. Preserve any local changes to design tokens,
Cotton templates and owner notes. Run `lazy-lanzy upgrade --apply`, then `lazy-lanzy ai context --json`
and `lazy-lanzy ai validate`. Compare reported drift with the local design library. Review changes
to real routes and permissions directly. No application migration or provider credentials are required.
Use `lazy-lanzy docs` to enable guidance in projects created without it.

The v0.7.5 upgrade adds templates/cotton/ui, design/COMPONENTS.md, mobile table controls and motion tokens. Review local changes to tokens.json, dashboard.css and the table template together. Resolve conflicts before applying the upgrade, rebuild with `uv run python design/build.py`, then run `lazy-lanzy ui check`. Refresh collected static files on deployment. No database migration is needed from v0.7.4.

The v0.7.4 dashboard upgrade installs the shared shell, design assets, search and widget presentation. It preserves your existing page JSON, preferences and module code. The new three-widget Overview is seeded for fresh standard workspaces only. To adopt it in an existing workspace, open Customize, edit the shared dashboard, keep the Summary widget and place Recently updated and the module table underneath. Remove unwanted chart widgets after reviewing local needs. Back up the existing layout first.

Inspect local changes to templates, stylesheets and dashboard navigation in the upgrade diff. A collision in design/ or static/css/tokens.css must be resolved before application. Run collectstatic as appropriate for your deployment. No new database migration is required from v0.7.3.

Upgrading a v0.7.2 project refreshes release metadata and managed documentation. Existing authentication, layouts, records, migrations and modules are preserved. The new sign-in-only choice applies to new labb projects. Scripts that relied on `--component authentication` creating a workspace should specify `--feature-preset advanced` or `--dashboard`. Keep dashboard content flags separate. Replace scripts that replay old wizard numbers with stable component IDs and `--yes`. Preview with `--json` first.

The v0.7.1 to v0.7.2 upgrade refreshes release metadata and managed documentation. No application file changes or new database migrations are required. Existing apps retain their original layout mode and modules. Only new projects record an initial component selection.

From v0.7.0 the builder upgrade changes dashboard settings, layout access and generated tests. It leaves existing CRUD modules, migration histories and page JSON in place. The default layout policy is personal. Review any local settings changes before applying the upgrade.

Upgrades from v0.6.5 and v0.6.6 preserve page JSON, including custom pages and blank presets. Review custom changes in `static/js/editor.js`, `static/css/editor.css`, `static/css/dashboard.css` and `templates/core/editor.html`. Refresh deployed static files with your normal collectstatic process and check keyboard and touch controls after deployment. Review any local renderer or URL changes in the diff. Run `uv run python manage.py migrate` before serving dashboard traffic. The accounts.0002_layout migration stores personal layouts and role defaults. Back up shared page storage and use `DJANGO_WIDGET_READ_ONLY=1` if layouts are deployed through source control.

```bash
lazy-lanzy upgrade --check
lazy-lanzy upgrade --dry-run
lazy-lanzy upgrade --diff
lazy-lanzy upgrade --guide
```

Preview is the default. Keep diffs private. The optional guide writes a local `UPGRADE_GUIDE.md` for manual or AI-assisted review. No AI service is contacted. Compare customized files with the proposed changes. After merging a file manually, repeat `--keep apps/products/views.py` for each reviewed file on both preview and apply. Resolve new path collisions separately. Unresolved conflicts block all updates.

```bash
lazy-lanzy upgrade --apply
uv run python manage.py check
uv run python manage.py migrate --plan
uv run python manage.py migrate
uv run pytest
lazy-lanzy check --strict
```

The command stages files locally and rolls back write errors. It never runs database migrations. Only upgrades from 0.5.0 need the new export permission migration. Restore both source and database backups to undo a deployed migration. For older versions, use a separate reference project and manually merge the required changes.

### Migrating a 0.3.x dashboard

Back up the database and generate a separate reference with `uv run lazy-lanzy init roles-reference --dashboard --yes`. Merge the account code and migration, core views, routes and navigation, Users and overview templates, dashboard CSS and tests. If you already have account migrations, adapt the migration dependency and name before applying. Resolve collisions with the three reserved group names and two permission codes first. The data migration deliberately fails on collisions and is irreversible. Restore from backup to roll back.

Run `uv run python manage.py migrate` and `uv run pytest`. Existing accounts keep their groups and receive base access only unless granted additional permissions. Assign Analyst or Manager as needed. Analytics now returns 403 for signed-in users without access.

### Migrating a 0.2.x dashboard

Generate a separate reference project with `uv run lazy-lanzy init auth-reference --dashboard --yes`. Back up the existing project and database. Merge the account app, `config/urls.py`, settings, environment variables, core routes and view decorators, account templates, layout, user menu and static assets. Compare the generated tests and documentation with your project. Preserve your project-specific views, data and configuration. Run migrations and the test suite before enabling public landing mode. Existing Django users retain their passwords. The built-in user model is unchanged.

`lazy-lanzy docs` only refreshes documentation. It does not install authentication. Avoid using `init --force` to upgrade customized code.

## CRUD modules in 0.7.0

The upgrade adds table_config.py to standard modules and preserves their fields and existing database rows. No schema file or intermediate CLI installation is needed. Compare views.py, models.py, forms.py and any custom table code before applying. Review EXPORT_FIELDS in the module configuration, then verify both allowed and denied downloads. Applied migration files are never regenerated. For divergent v0.6.x migrations, review dependencies and explicitly keep the reviewed files. Resolve conflicting v0.5.0 export migration numbering manually before upgrading. A second preview should report zero changes.
