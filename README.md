# Lazy-Lanzy

**AI-first project foundation generator.** One command produces a runnable, documented starter project plus Markdown instructions that coding agents can read before they change code — and refresh safely later without clobbering project notes.

> **PyPI:** `lazy-lanzy` is published at <https://pypi.org/project/lazy-lanzy/>. Run it directly with `uvx lazy-lanzy@latest --help` or install it with `uv tool install lazy-lanzy` / `pip install lazy-lanzy`. See [PUBLISHING.md](PUBLISHING.md) for the release and Trusted Publishing process.

## What is in 0.1.0

Version 0.1.0 focuses on one complete, actually runnable template and two companion commands:

| Command | Purpose |
| --- | --- |
| `lazy-lanzy init` | Interactive or noninteractive project creation in a staging directory with safe collision handling. |
| `lazy-lanzy check` | Read-only validation of the manifest, files, Django settings, labb/CSS artifacts, apps, and Markdown links with actionable diagnostics. |
| `lazy-lanzy docs` | Idempotent refresh of generated documentation blocks while preserving user-maintained blocks; supports `--dry-run` and `--diff`. |
| `lazy-lanzy templates` | Lists genuinely available templates separately from clearly marked roadmap presets. |

### The `django-labb` template

The only implemented template is `django-labb` (v0.1.0):

- **Django 5.2 LTS** with Django Templates, split settings (`base`, `development`, `production`), SQLite, and `uv`.
- **labb 0.5** (`labbui`) component library and **django-cotton 2.10** components: real `<c-lb.*>` components and project components under `templates/cotton/components/`.
- **Tailwind CSS 4.3 + daisyUI 5.7** configured through `labb.yaml`, `package.json`, and `static_src/input.css`, with a real prebuilt minified stylesheet committed at `static/css/output.css` so the app is styled before Node is installed.
- **Working pages and endpoints:** a server-rendered home page at `/`, a JSON health endpoint at `/health/`, and Django admin at `/admin/`.
- **Three registered apps:** `apps.core` (home/health), `apps.accounts` (registered placeholder), `apps.common` (abstract `TimeStampedModel`). No fake models, tables, or auth flows are claimed.
- **Tests and lint (optional, enabled by default):** pytest + pytest-django suite and Ruff configuration in the generated `pyproject.toml`.
- **AI-facing documentation (optional, enabled by default):** `AGENTS.md` is the main cross-agent instruction file; `GEMINI.md` and `CLAUDE.md` point to it; `ARCHITECTURE.md`, `DEVELOPMENT.md`, `CONTRIBUTING.md`, and eight deep references under `docs/` are generated from the actual scaffold and available metadata, based only on facts the generator and inspection can verify. Every generated Markdown file separates a **managed block** (refreshed by `lazy-lanzy docs`) from a **user-maintained block** (never overwritten).

Planned presets (`django-basic`, `django-enterprise`, `django-htmx`, `fastapi`, `python-cli`, `python-library`) are registered only as clearly marked **roadmap** entries. They are not advertised as working and cannot be selected in 0.1.0; `lazy-lanzy templates` shows the distinction. Future commands such as `add authentication`, `add audit-logs`, and `docs sync` are roadmap ideas only — they do not exist in this release.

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
| `--template`, `-t` | Template preset ID | `django-labb` |
| `--output-dir`, `-o` | Directory that will contain the new project folder | Current directory |
| `--python-version` | Generated project's Python version: `3.11`, `3.12`, `3.13`, or `3.14` | `3.12` |
| `--database` | Database backend; v0.1.0 supports only `sqlite` | `sqlite` |
| `--docs` / `--no-docs` | Generate AI-facing documentation (`AGENTS.md`, pointers, guides, `docs/`) | Enabled |
| `--tests` / `--no-tests` | Generate `tests/` and pytest/Ruff configuration | Enabled |
| `--yes`, `-y` | Never prompt; use flags and defaults. Required when stdin is not a terminal | Off |
| `--force`, `-f` | For a non-empty destination, replace **only** generated non-documentation files that differ; existing Markdown docs and user blocks are preserved, and nothing is deleted | Off |
| `--lock` | Run a real `uv lock` in staging to create `uv.lock` (requires `uv` and network access) | Off |
| `--install` / `--no-install` | Run `uv sync`, `npm install`, and `uv run labb build` after generation so `.venv/`, `node_modules/`, and CSS are ready immediately | Prompted (`Yes`) when interactive; off with `--yes` unless `--install` is passed |

Unsafe names (empty, leading digits, spaces, path separators, `.`/`..`, Windows reserved names, non-ASCII) are rejected with exit code 2 before anything is written. Without `--yes`, a non-terminal stdin is rejected with a hint to use `--yes` rather than hanging.

### Generated project layout

```text
<project>/
├── AGENTS.md, GEMINI.md, CLAUDE.md
├── README.md, ARCHITECTURE.md, DEVELOPMENT.md, CONTRIBUTING.md
├── docs/                         # 8 reference documents (when AI docs enabled)
├── config/
│   ├── settings/{base,development,production}.py
│   ├── urls.py, asgi.py, wsgi.py
├── apps/{core,accounts,common}/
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
- updates `.lazy-lanzy.json` to list all 15 documents and `ai_docs: true` when files are written;
- `--dry-run` shows the plan without writing; `--diff` additionally prints unified diffs and never writes.

### `lazy-lanzy templates [--json]`

Shows available templates with version, supported Python versions/database, description, and post-generation steps, followed by the roadmap table where each preset is explicitly marked **not available**. Pass `--json` for machine-readable output.

### Global options

`--help` shows command help for the root command and every subcommand. `--version` prints the installed version (for example `lazy-lanzy 0.1.2`). Shell completion is available via `--install-completion` and `--show-completion`.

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
│   ├── documentation/        # 15 packaged Markdown Jinja templates
│   └── templates/django_labb/ # packaged scaffold files (including prebuilt CSS)
└── tests/                    # pytest suite
```

Scaffold and documentation templates are loaded with `importlib.resources` / Jinja `PackageLoader`, never relative to the current working directory, and are included in both the wheel and sdist (Hatchling includes package files automatically).

## Publishing

See [PUBLISHING.md](PUBLISHING.md) for the build, wheel/sdist smoke test, and PyPI Trusted Publishing workflow (automated via `.github/workflows/publish.yml` on GitHub Releases). Credentials are never stored in source.

## Known limitations and roadmap

- Only `django-labb` is implemented. The six other registered presets are roadmap entries only.
- SQLite is the only database option in 0.1.x.
- `docs`/`check` inspection is intentionally static and conservative: it parses `apps/*/apps.py`, `apps/*/models.py` via `ast`, reads `labb.yaml`, and checks file presence; it does not import project code or infer routes, field types, relationships, or business rules. Document those in user-maintained blocks.
- `uv.lock` generation requires `uv` and network access; without `--lock`, no lockfile is created.
- Authentication feature commands, audit-log commands, and `docs sync` do not exist yet; they are documented only as future ideas.
- The generated project deliberately does not use React, Vue, Next.js, or any JavaScript framework; it uses Django Templates, django-cotton, labb, Tailwind CSS, and daisyUI.

## License

MIT — see [LICENSE](LICENSE).
