# Publishing Lazy-Lanzy

This document describes how to verify and publish `lazy-lanzy` through **TestPyPI first** and then **PyPI**, using PyPI Trusted Publishing (OIDC) so no long-lived API tokens live in source code. It is a runbook; it is not a claim that publication has happened.

> Publication status: **not published** as of the 0.1.0 source tree. Do not state or imply that `pip install lazy-lanzy`, `uv tool install lazy-lanzy`, or `uvx lazy-lanzy` works from PyPI/TestPyPI until the uploads below have actually succeeded and been verified.

## 1. Pre-release checklist

1. Confirm the version:
   - `src/lazy_lanzy/__init__.py` (`__version__ = "0.1.0"`),
   - `CHANGELOG.md` has an entry for that version,
   - `pyproject.toml` metadata (description, classifiers, dependencies, script entry point).
2. Ensure the working tree is clean and committed in a real git repository (the current working copy may not be a git repo yet; publishing should be done from a tagged commit).
3. Run the checks locally:

   ```bash
   uv sync
   uv run pytest
   uv run ruff check .
   ```

   Optional heavier checks:

   ```bash
   # Install and exercise a freshly generated project (needs uv + network)
   LAZY_LANZY_INTEGRATION=1 uv run pytest -m integration

   # Build and inspect wheel + sdist
   LAZY_LANZY_PACKAGING=1 uv run pytest -m packaging
   ```

## 2. Build wheel and sdist

```bash
uv build
```

This writes `dist/lazy_lanzy-0.1.0-py3-none-any.whl` and `dist/lazy_lanzy-0.1.0.tar.gz` using Hatchling.

Inspect both archives before publishing:

```bash
python -m zipfile -l dist/lazy_lanzy-0.1.0-py3-none-any.whl
tar -tzf dist/lazy_lanzy-0.1.0.tar.gz
```

Verify the wheel contains:

- `lazy_lanzy/cli.py`, `generator.py`, `validator.py`, `docs_generator.py`, `inspection.py`, `registry.py`, `config.py`, `errors.py`, `__main__.py`, and `py.typed`;
- all 15 Markdown templates under `lazy_lanzy/documentation/`;
- every scaffold file under `lazy_lanzy/templates/django_labb/`, including `static/css/output.css`, `labb.yaml`, `package.json`, `tests/`, `.env.example` (stored as itself), and the template-only dotfiles stored as `_gitignore` and `_python-version` and renamed to `.gitignore`/`.python-version` on generation;
- **no** `.labb/`, `node_modules/`, `.venv/`, `db.sqlite3`, `__pycache__/`, or `.lazy-lanzy-stage-*` directories;
- the `lazy-lanzy` console script in the wheel's `entry_points.txt`.

The sdist should include `pyproject.toml`, `README.md`, `CHANGELOG.md`, `PUBLISHING.md`, `LICENSE`, `src/` (with the same scaffold, documentation templates, and `py.typed`), and `tests/`.

## 3. Smoke-test the built wheel in a clean environment

Never publish a wheel that has not been installed and exercised from another directory. Example with uv:

```bash
# From the repository root, after `uv build`
uv venv --python 3.12 /tmp/ll-smoke   # or a Windows path such as %TEMP%\ll-smoke
uv pip install --python /tmp/ll-smoke/bin/python dist/lazy_lanzy-0.1.0-py3-none-any.whl
cd /tmp
/tmp/ll-smoke/bin/lazy-lanzy --version
/tmp/ll-smoke/bin/lazy-lanzy --help
/tmp/ll-smoke/bin/lazy-lanzy templates
/tmp/ll-smoke/bin/lazy-lanzy init smoke-demo --template django-labb --yes
cd smoke-demo
/tmp/ll-smoke/bin/lazy-lanzy check
/tmp/ll-smoke/bin/lazy-lanzy docs --dry-run
/tmp/ll-smoke/bin/lazy-lanzy docs
```

On Windows, the executables live in `/tmp/ll-smoke/Scripts/` (for example `Scripts\python.exe` and `Scripts\lazy-lanzy.exe`). Verify that generation works when the current working directory is **not** the repository or source tree — templates must load from installed package resources.

Smoke-test the sdist too, for example:

```bash
/tmp/ll-smoke/bin/python -m pip install --force-reinstall dist/lazy_lanzy-0.1.0.tar.gz
```

(or `uv pip install --python ... dist/lazy_lanzy-0.1.0.tar.gz`), then repeat `--version` and a generation check.

## 4. Publish to TestPyPI first

TestPyPI is a separate index (`https://test.pypi.org`). Create accounts/projects there as needed and configure a **Trusted Publisher** before uploading.

### Option A: Trusted Publishing with GitHub Actions (recommended)

PyPI and TestPyPI issue short-lived OIDC tokens to a trusted workflow, so no API token is stored anywhere. Typical setup:

1. Push the repository to GitHub.
2. On <https://test.pypi.org>, go to **Account → Publishing** (or the project's **Publishing** settings after a first manual upload) and add a GitHub Actions trusted publisher:
   - Owner/repository: your GitHub org/user and repo name.
   - Workflow filename: e.g. `publish.yml`.
   - Environment name: e.g. `testpypi` (or leave empty if you do not use a GitHub environment).
3. Repeat later on <https://pypi.org> with a separate trusted publisher and a protected environment such as `pypi` (add required reviewers for extra safety).
4. Add a workflow that only triggers on published releases/tags (or manual `workflow_dispatch` for TestPyPI) and grants `id-token: write`:

   ```yaml
   name: Publish package

   on:
     release:
       types: [published]
     workflow_dispatch:

   jobs:
     build:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
         - uses: actions/setup-python@v5
           with:
             python-version: "3.12"
         - run: python -m pip install build
         - run: python -m build
         - uses: actions/upload-artifact@v4
           with:
             name: dist
             path: dist/

     publish-testpypi:
       needs: build
       runs-on: ubuntu-latest
       environment: testpypi
       permissions:
         id-token: write
       steps:
         - uses: actions/download-artifact@v4
           with:
             name: dist
             path: dist/
         - uses: pypa/gh-action-pypi-publish@release/v1
           with:
             repository-url: https://test.pypi.org/legacy/

     publish-pypi:
       needs: publish-testpypi
       if: github.event_name == 'release'
       runs-on: ubuntu-latest
       environment: pypi
       permissions:
         id-token: write
       steps:
         - uses: actions/download-artifact@v4
           with:
             name: dist
             path: dist/
         - uses: pypa/gh-action-pypi-publish@release/v1
   ```

   The `publish-pypi` job only runs for a GitHub Release, after the TestPyPI job succeeds. Review the action versions and environment names against your repository policies; the snippet is a starting point and is not committed as a live workflow in 0.1.0.

### Option B: Local upload with an API token (manual fallback)

Only if you are not using Trusted Publishing. Create a scoped token on TestPyPI and pass it via the environment or a credential store — never commit it:

```bash
# uv (uses keyring or UV_PUBLISH_TOKEN)
uv publish --index testpypi --token "$TEST_PYPI_API_TOKEN"

# or Twine
twine upload --repository testpypi dist/*
```

Use the repository URL `https://test.pypi.org/legacy/` for TestPyPI. Treat tokens as secrets: do not place them in files in this repository, shell history, or CI logs.

### Verify the TestPyPI release

Because dependencies such as Typer and Rich are normally on PyPI (not necessarily mirrored on TestPyPI), install from TestPyPI while allowing PyPI for dependencies:

```bash
uvx --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ lazy-lanzy --version
uvx --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ lazy-lanzy init testpypi-smoke --yes
```

Or with pip in a clean virtual environment:

```bash
python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ lazy-lanzy==0.1.0
lazy-lanzy templates
```

Check the TestPyPI project page shows the expected version, README, license, classifiers, and Python requirements. TestPyPI is a testing index and its packages may be removed; it is not the final distribution channel.

## 5. Publish to PyPI

Only after TestPyPI verification:

1. Configure the PyPI Trusted Publisher for this repository (or keep the API token in a secret manager/CI secret if you must use tokens).
2. Tag the verified commit (for example `git tag v0.1.0 && git push --tags`) and create a GitHub Release from that tag. The release event triggers the `publish-pypi` job above, or run the equivalent `uv publish` / `twine upload dist/*` manually with a PyPI-scoped token.
3. A version can only be uploaded to PyPI once. If the upload has a metadata problem, fix it, bump the version (for example `0.1.1`), and upload again. Never try to reuse a deleted upload to work around an immutable version.

### Verify on PyPI

```bash
uvx lazy-lanzy --version
uv tool install lazy-lanzy
lazy-lanzy --help
```

Check <https://pypi.org/project/lazy-lanzy/> for the rendered README, license, project links, and files. Only after these checks succeed should documentation or announcements state that Lazy-Lanzy is available on PyPI.

## 6. Release hygiene

- Keep `CHANGELOG.md` updated for every published version and record the release date.
- Tag the release in git and keep the built artifacts attached to the release if desired.
- Never commit API tokens, `.pypirc` files, or credentials; use Trusted Publishing or environment/CI secrets.
- If a release is broken, publish a fixed patch version rather than attempting to overwrite an existing PyPI version.
- Keep the generated-project dependency specs and documentation in sync with the versions verified by the integration tests (`config.py` holds the authoritative specs).
