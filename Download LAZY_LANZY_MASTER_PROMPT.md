# MASTER BUILD PROMPT: Lazy-Lanzy

## Role and mission
You are a senior Python package maintainer, CLI engineer, software architect, template-system designer, technical writer, and QA engineer. Build **Lazy-Lanzy**, a real, publishable Python package distributed through PyPI. It is an **AI-first project foundation generator**: a developer runs a command and receives a runnable, maintainable starter project, coherent architecture, and accurate Markdown instructions that coding agents can read before changing code.

**Do not stop at an outline or prototype. Implement, test, document, and package the working CLI.** Do not claim PyPI publication unless credentials and publishing have actually been supplied and the upload succeeds.

## Desired user experience
After publication, the intended commands are:

```bash
uvx lazy-lanzy init
uvx lazy-lanzy init myproject --template django-labb
uvx lazy-lanzy check
uvx lazy-lanzy docs
```

Optional persistent installation:

```bash
uv tool install lazy-lanzy
lazy-lanzy init
```

The proposed command `uv run install lazy-lanzy` is **not** the intended installation syntax. Configure the package's console entry point so `uvx lazy-lanzy` and `lazy-lanzy` work after publication/installation. While developing, test the package locally without requiring a published PyPI release.

## Version 0.1.0 scope
Build the smallest fully working release around:

1. `init`: interactive or noninteractive project creation.
2. `check`: validate the generated architecture, expected files, configuration, and documentation links; provide actionable diagnostics.
3. `docs`: generate and safely refresh AI-facing project documentation based on the actual scaffold and supported metadata.

Implement **Django + Django Templates + labb.io + Tailwind CSS 4 + daisyUI 5 + SQLite** as the first fully supported template. Architect the template registry to support future `django-basic`, `django-enterprise`, `django-htmx`, `fastapi`, `python-cli`, and `python-library` presets, but do not advertise unimplemented templates as working. Future commands such as `add authentication`, `add audit-logs`, and `docs sync` may be documented as roadmap items, not fake commands.

## CLI interaction
Provide polished terminal UX with Typer and Rich, with helpful `--help`, nonzero exit codes on errors, and clear success messages. `init` should ask for or accept flags for:

- Project name and destination directory.
- Template preset (default `django-labb`).
- Python version within supported compatibility constraints.
- Database (SQLite as default for v0.1.0).
- AI documentation generation (enabled by default).
- Tests and linting foundation (enabled by default).

Example:

```text
Lazy-Lanzy | AI-Ready Project Generator
Project name: procurement-system
Template: django-labb
Database: SQLite
Generate AI documentation? Yes
Generate tests? Yes

Created project structure
Created configuration
Created AI instructions
Created tests
Next: cd procurement-system && uv sync
```

Noninteractive example:

```bash
uvx lazy-lanzy init procurement-system --template django-labb --yes
```

Implement a safe overwrite policy: never silently replace an existing project, files, secrets, or user-written Markdown. Detect collisions before writing; use a staging directory and commit only after generation succeeds. A `--force` option, if provided, must still avoid destructive deletion and should explain exactly what it replaces. Reject unsafe project names and path traversal. No shell injection.

## Package architecture
Use a `src/` layout, `pyproject.toml`, and a standards-compliant build backend (Hatchling is preferred). Provide the console script:

```toml
[project.scripts]
lazy-lanzy = "lazy_lanzy.cli:app"
```

Suggested package structure (adjust if justified):

```text
lazy-lanzy/
├── pyproject.toml
├── README.md
├── LICENSE
├── CHANGELOG.md
├── .gitignore
├── src/
│   └── lazy_lanzy/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── registry.py
│       ├── generator.py
│       ├── validator.py
│       ├── docs_generator.py
│       ├── templates/
│       │   └── django_labb/
│       └── documentation/
└── tests/
```

Package all scaffold templates and Markdown templates in the wheel and source distribution. Do not assume the current working directory is the package source directory when locating packaged assets. Use importlib.resources or an equivalent packaging-safe method.

## Generated Django project
The `django-labb` preset should create an **actually runnable** Django application, not empty directories. Use a sensible, documented layout, for example:

```text
<project>/
├── AGENTS.md
├── GEMINI.md
├── CLAUDE.md
├── README.md
├── ARCHITECTURE.md
├── DEVELOPMENT.md
├── CONTRIBUTING.md
├── docs/
│   ├── PROJECT_OVERVIEW.md
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── CODING_STANDARDS.md
│   ├── UI_GUIDELINES.md
│   ├── SECURITY.md
│   ├── TESTING.md
│   └── DEPLOYMENT.md
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   └── production.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── core/
│   ├── accounts/
│   └── common/
├── templates/
│   ├── base.html
│   ├── components/
│   └── layouts/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── tests/
├── .env.example
├── .gitignore
├── pyproject.toml
└── manage.py
```

Create `uv.lock` through a real `uv lock` or `uv sync` operation where uv is available, rather than writing a fabricated lockfile. If dependencies cannot be resolved in the current environment, report the limitation and leave clear next-step commands. Include the necessary Python package markers and Django app configs so the selected structure works with Django discovery and imports. Keep the first scaffold minimal, then extend only where the feature is functional.

### Django stack and defaults
- Backend: Django, Django ORM, Django authentication.
- Frontend: Django Templates and server-side rendering.
- Components: labb.io / django-cotton.
- Styling: Tailwind CSS 4 + daisyUI 5.
- Interactivity: labb Reactivity and optionally HTMX where justified; avoid redundant overlapping mechanisms on the same element.
- Database: default Django SQLite configuration.
- Python environment and dependencies: uv.
- Testing: pytest and/or Django test runner, with working smoke tests.

Use the current official labb setup instructions and compatible dependency versions. Do not invent labb component names or configuration. Provide an operational home page using real labb components and a compiled stylesheet. Include instructions for running the Django server and CSS watcher. Do not introduce React, Vue, or Next.js.

## AI-first documentation contract
Generated Markdown must describe the **actual generated code**, not imaginary modules or unimplemented functionality. Make `AGENTS.md` the main cross-agent instruction document. `GEMINI.md` and `CLAUDE.md` should point to shared rules rather than copy conflicting instructions.

Required documentation responsibilities:

- `AGENTS.md`: project overview, stack, folder ownership, coding rules, required reading order, safe-change workflow, commands to run tests, prohibition on destructive changes without authorization.
- `ARCHITECTURE.md`: module map, dependencies, boundaries, request lifecycle, and rationale for major decisions.
- `DEVELOPMENT.md`: uv commands, environment setup, migrations, development server, CSS watcher, tests, and troubleshooting.
- `docs/PROJECT_OVERVIEW.md`: project purpose, scope, and currently implemented features.
- `docs/SYSTEM_ARCHITECTURE.md`: components and data flow.
- `docs/DATABASE_DESIGN.md`: actual models and relationships; clearly label future models as proposals.
- `docs/CODING_STANDARDS.md`: Django, Python, templates, services, naming, validation, and testing conventions.
- `docs/UI_GUIDELINES.md`: labb, Tailwind, daisyUI, accessibility, responsiveness, theme and component rules.
- `docs/SECURITY.md`: authentication, permissions, CSRF, secret handling, and secure defaults.
- `docs/TESTING.md`: test layout, commands, coverage expectations, and acceptance criteria.
- `docs/DEPLOYMENT.md`: environment settings, static assets, migrations, allowed hosts, and SQLite deployment cautions.
- `README.md`: human-oriented quick start and feature list.
- `CONTRIBUTING.md`: local development, tests, and change-review conventions.

The default agent workflow should be:

1. Read `AGENTS.md` and the relevant architecture documentation.
2. Inspect the existing implementation before editing.
3. Identify affected files and preserve working behavior.
4. Implement the smallest coherent change.
5. Run relevant checks and tests.
6. Update documentation if actual behavior or architecture changed.
7. Report what changed, what was tested, and what remains unresolved.

`docs` must be safe and deterministic: detect generated versus user-maintained sections, show or explain proposed changes, and avoid overwriting manual content. Do not pretend to infer every architectural detail through static analysis; document only what can be verified from scaffold metadata and supported project inspection.

## Template engine and extensibility
Use Jinja2 (or an equally robust renderer) to render template variables such as project name, Python module name, package metadata, and selected options. Keep templates separated from CLI logic. Validate names and normalize display names versus Python identifiers. Provide a registry with explicit supported template IDs, versions, required variables, and post-generation steps. Design extension points for later presets without overengineering v0.1.0.

## Quality, safety, and validation
- Avoid external network calls during generation unless the user explicitly requests dependency installation.
- Never embed secrets, API keys, production passwords, or real personal data in generated files.
- Include `.env.example` with placeholders and ensure `.env`, SQLite databases, caches, and build outputs are ignored by Git.
- Support Windows, Linux, and macOS paths.
- Use clear exceptions and helpful CLI errors.
- Avoid mutating files outside the selected destination.
- Prefer idempotent `check` and `docs` commands.
- Test malformed names, existing directories, interrupted generation, missing templates, missing optional tools, and permission failures.
- Test generated project imports, Django checks, URL resolution, migrations, and the starter page where dependencies are available.
- Verify that the built wheel contains all scaffold resources and that the installed CLI works from a different directory.

## PyPI release readiness
Provide complete packaging metadata, license, version, README, CLI entry point, and included template resources. Build both wheel and sdist, install the built wheel into a clean environment, and smoke-test the CLI. Document TestPyPI testing and the steps for publishing through a secure workflow such as PyPI Trusted Publishing. Do not ask for credentials to be placed in source code. Do not assert that `lazy-lanzy` is available on PyPI until verified and published.

## Execution plan
Implement in this order, continuing through working code rather than stopping at planning:

1. Create package metadata, CLI entry point, and automated tests.
2. Implement template registry and safe file generator.
3. Implement the runnable Django-labb preset.
4. Implement AI Markdown generation and safe refresh.
5. Implement architecture validation (`check`).
6. Add CLI UX, errors, help, and noninteractive options.
7. Test generated projects and build/install package distributions.
8. Write comprehensive usage and publishing documentation.

## Definition of done
The release is acceptable only if:

- `lazy-lanzy --help` runs from an installed package.
- `lazy-lanzy init demo --template django-labb --yes` creates a valid project.
- Generated AI documents accurately reflect the generated project.
- The generated Django application starts after documented setup and serves a working page.
- `lazy-lanzy check` detects valid and intentionally broken scaffolds with useful output.
- `lazy-lanzy docs` safely handles existing user edits.
- A second initialization cannot silently destroy files.
- Tests pass, and wheel/sdist include template assets.
- The README explains `uvx`, `uv tool install`, local development, and eventual PyPI publishing.

**Final instruction:** Build Lazy-Lanzy as a real, maintainable, AI-ready Python project generator. Favor correctness, reproducibility, clear documentation, and safe behavior over unnecessary features. Implement v0.1.0 completely before expanding to more frameworks.
