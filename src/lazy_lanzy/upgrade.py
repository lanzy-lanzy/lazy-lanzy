"""Compare packaged templates offline. Never run code from the target project."""

import difflib
import json
import os
from dataclasses import dataclass, field, replace
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import DictLoader

from . import __version__, config
from .crud import REGISTRY, module_context, read_registry, render_module
from .docs_generator import STATUS_CONFLICT, documentation_files_for, plan_docs
from .errors import GenerationError
from .generator import scaffold_context, scaffold_environment
from .inspection import inspect_project, load_manifest
from .registry import registry
from .schema import STANDARD, validate

MANIFEST = config.MANIFEST_FILENAME
NEW = (
    "apps/core/reports.py",
    "apps/core/tables.py",
    "templates/core/table.html",
    "templates/core/confirm.html",
    "templates/core/report.html",
    "static/js/tables.js",
)


def checked(root, rel):
    path = root / rel
    if not path.resolve().is_relative_to(root) or path.resolve() != path:
        raise GenerationError(f"Unsafe path in upgrade: {rel}")
    return path


def read(root, rel):
    path = checked(root, rel)
    return path.read_bytes() if path.exists() else None


@dataclass
class Upgrade:
    root: Path
    originals: dict = field(default_factory=dict)
    updates: dict = field(default_factory=dict)
    conflicts: list = field(default_factory=list)
    candidates: dict = field(default_factory=dict)
    reasons: dict = field(default_factory=dict)

    def compare(self, rel, old, new, keep):
        actual = read(self.root, rel)
        self.originals[rel] = actual
        current = actual.replace(b"\r\n", b"\n") if actual is not None else None
        target = new.encode()
        if current == target:
            return
        self.candidates[rel] = target
        if old is not None and current == old.encode():
            self.updates[rel] = target
        elif old is None and actual is None:
            self.updates[rel] = target
        elif actual is not None and rel in keep and old is not None:
            return
        elif (
            old != new
            or actual is None
            or rel.endswith(
                ("/models.py", "/urls.py", "/forms.py", "/navigation.py", "/settings/base.py")
            )
        ):
            self.conflicts.append(rel)
            self.reasons[rel] = (
                "missing source"
                if actual is None
                else "new path already exists"
                if old is None
                else "local changes"
            )

    def describe(self, diff=False):
        lines = [
            f"Target {config.SCAFFOLD_VERSION} · {len(self.updates)} pending · {len(self.conflicts)} conflicts"
        ]
        for rel in [*self.conflicts, *self.updates]:
            if rel in self.conflicts:
                lines.append(
                    f"Review {rel} ({self.reasons.get(rel, 'documentation markers or missing file')})"
                )
            else:
                lines.append("Update " + rel)
            if diff and rel != MANIFEST:
                before = (self.originals[rel] or b"").decode(errors="replace")
                after = self.candidates[rel].decode()
                lines.extend(
                    difflib.unified_diff(
                        before.splitlines(),
                        after.splitlines(),
                        rel,
                        rel + " (proposed)",
                        lineterm="",
                    )
                )
        return "\n".join(lines)

    def guide(self):
        return f"""# Upgrade to {config.SCAFFOLD_VERSION}

{self.describe()}

## Review

Run `lazy-lanzy upgrade --diff` locally. Review means the file is missing,
customized or could not be verified. Reconcile each change with the original project.
Keep model fields, project access rules and user notes. Review shared table dependencies,
the visibility rules in apps/core/tables.py, report queries and the CSV field list.
From 0.5.0 apply the export permission migration. Apply accounts.0002_layout on dashboards upgrading from before 0.6.8.
Keep local routes and permission checks when merging navigation. Users and Settings
move to the footer. Admin moves to the staff account menu. Health and the development
gallery stay available by URL. Replace data-editor links with Unpoly modal links
and use modal_or_redirect after successful writes. Check the full-page fallback.
Preserve previously applied migrations. Never grant exports automatically.

The standard preset retains your reports. Review config/pages, apps/widgets,
custom module names and any existing report templates. Keep blank pages opt-in.
Check module permissions and the analytics guard with two different users.
Refresh managed documentation separately if only the instructions are outdated.

For each manually merged source file still flagged, pass `--keep relative/path`
to both the preview and apply commands. This explicitly accepts the local file as reviewed.
Resolve missing files and new path collisions before applying. Back up the database.
Run `lazy-lanzy upgrade --dry-run`, then `lazy-lanzy upgrade --apply`.
No project code or database migration runs during the upgrade.

## Verify

Run `uv run python manage.py check`, inspect `uv run python manage.py migrate --plan`,
then run migrations and tests. Verify allowed and denied access, CSV columns,
stale selections and dashboard counts. Run `lazy-lanzy check --strict`.
To roll back after a successful upgrade, restore the prior source revision and
matching database backup together.
"""

    def apply(self):
        if self.conflicts:
            raise GenerationError("Resolve all upgrade conflicts before applying.")
        if not self.updates:
            return
        with TemporaryDirectory(dir=self.root) as tmp:
            stage = Path(tmp)
            for i, (rel, data) in enumerate(self.updates.items()):
                (stage / f"new{i}").write_bytes(data)
                if self.originals[rel] is not None:
                    (stage / f"old{i}").write_bytes(self.originals[rel])
            for rel, original in self.originals.items():
                if read(self.root, rel) != original:
                    raise GenerationError(f"{rel} changed during preview. Retry.")
            done = []
            created_dirs = []
            try:
                for i, rel in enumerate(self.updates):
                    path = checked(self.root, rel)
                    if read(self.root, rel) != self.originals[rel]:
                        raise GenerationError(f"{rel} changed during apply.")
                    for parent in reversed(path.relative_to(self.root).parents):
                        folder = self.root / parent
                        if not folder.exists():
                            folder.mkdir()
                            created_dirs.append(folder)
                    os.replace(stage / f"new{i}", path)
                    done.append((i, rel))
            except BaseException as exc:
                failed = []
                for i, rel in reversed(done):
                    try:
                        path = checked(self.root, rel)
                        if self.originals[rel] is None:
                            path.unlink()
                        else:
                            os.replace(stage / f"old{i}", path)
                    except (OSError, GenerationError):
                        failed.append(rel)
                for folder in reversed(created_dirs):
                    try:
                        folder.rmdir()
                    except OSError:
                        failed.append(str(folder))
                if failed:
                    recovery = stage.rename(self.root / (stage.name + "-recovery"))
                    raise GenerationError(
                        f"Restore failed for {failed}. Backups in {recovery}"
                    ) from exc
                raise


def plan_upgrade(root, keep=()):
    root = root.resolve()
    result = Upgrade(root)
    result.originals[MANIFEST] = read(root, MANIFEST)
    m = load_manifest(root)
    target = config.TEMPLATE_VERSIONS.get(m.template_id)
    if m.template_version == target:
        return result
    if m.template_version not in config.BASELINES or not target:
        raise GenerationError("No verified baseline for this template version. Review manually.")
    if m.template_id != config.DEFAULT_TEMPLATE and m.template_version not in {
        "0.7.0",
        "0.7.1",
        "0.7.2",
        "0.7.3",
        "0.7.4",
        "0.7.5",
        "0.7.6",
        "0.7.7",
        "0.7.9",
        "0.7.13",
        "0.6.9",
        "0.6.8",
        "0.6.7",
        "0.6.4",
        "0.6.5",
        "0.6.6",
    }:
        raise GenerationError("No verified baseline for this template version.")
    options = config.InitOptions(
        project=config.validate_project_name(m.project_name),
        dashboard=m.dashboard,
        dashboard_theme=m.dashboard_theme,
        ai_docs=m.ai_docs,
        tests_enabled=m.tests_enabled,
        python_version=m.python_version,
        database=m.database,
    )
    context = scaffold_context(options, registry.get(m.template_id))
    context["public_landing"] = "public-landing" in m.raw.get("components", {}).get("resolved", [])
    env = scaffold_environment()
    legacy = m.template_version == "0.5.0"
    baseline = f"reference_{config.BASELINES[m.template_version]}.json"
    reference = json.loads(files("lazy_lanzy").joinpath(baseline).read_text(encoding="utf8"))
    if m.dashboard and m.template_version not in {
        "0.7.4",
        "0.7.5",
        "0.7.6",
        "0.7.7",
        "0.7.9",
        "0.7.13",
    }:
        # Delta snapshots contain only templates that changed in that release.
        previous = files("lazy_lanzy").joinpath("reference_073.json")
        recent = files("lazy_lanzy").joinpath("reference_074.json")
        reference = {
            **json.loads(recent.read_text(encoding="utf8")),
            **json.loads(previous.read_text(encoding="utf8")),
            **reference,
        }
    themes_only = m.template_version in {"0.7.7", "0.7.9", "0.7.13"}
    if not themes_only:
        security = files("lazy_lanzy").joinpath("reference_076.json")
        themes = files("lazy_lanzy").joinpath("reference_077.json")
        reference = {
            **json.loads(themes.read_text(encoding="utf8")),
            **json.loads(security.read_text(encoding="utf8")),
            **reference,
        }
    if m.dashboard and m.template_version != "0.7.13":
        previous = files("lazy_lanzy").joinpath("reference_0713.json")
        reference = {**json.loads(previous.read_text(encoding="utf8")), **reference}
        metrics = files("lazy_lanzy").joinpath("reference_079.json")
        reference = {**json.loads(metrics.read_text(encoding="utf8")), **reference}
    oldenv = env.overlay(loader=DictLoader(reference))
    oldcontext = dict(
        context, template_version=m.template_version, generator_version=m.template_version
    )
    data = m.raw
    paths = set(m.scaffold_files)
    if m.dashboard and not config.WORKSPACE_FILES.intersection(paths):
        context["workspace_default"] = "legacy"
    prefix = m.template_id.replace("-", "_") + "/"
    if not themes_only:
        for rel in ["config/security.py"] + (["apps/core/access.py"] if m.dashboard else []):
            result.compare(rel, None, env.get_template(prefix + rel).render(context), keep)
            paths.add(rel)
    if not m.dashboard:
        for key in sorted(reference):
            if m.template_id == config.DEFAULT_TEMPLATE and not key.startswith(
                (prefix + "config/settings/", prefix + ".env.example")
            ):
                continue
            if key.startswith(prefix) and (rel := key.removeprefix(prefix)) in paths:
                old = oldenv.get_template(key).render(oldcontext)
                result.compare(rel, old, env.get_template(key).render(context), keep)
    if m.dashboard:
        from .theme_editor import HOOKS, inspect_editor

        editor = inspect_editor(root, True)
        if read(root, "static/js/custom-theme.js") is not None:
            rel = "static/js/custom-theme.js"
            if rel in editor.plan.updates:
                result.originals[rel] = editor.plan.originals[rel]
                result.updates[rel] = editor.plan.updates[rel]
            elif rel in editor.modified:
                result.compare(
                    rel,
                    "",
                    files("lazy_lanzy").joinpath("customizer/theme.js").read_text(encoding="utf8"),
                    keep,
                )
        result.originals[REGISTRY] = read(root, REGISTRY)
        modules = read_registry(root)
        for rel in paths:
            if (
                rel.startswith("apps/")
                and rel.endswith("/list.html")
                and rel.split("/")[1] not in modules
            ):
                raise GenerationError(f"Check missing module registration for {rel}")
        for key in sorted(reference):
            if not key.startswith("django_labb/"):
                continue
            rel = key.split("/", 1)[1]
            if (
                rel not in paths
                or rel in {REGISTRY, "apps/core/sample_sales.py"}
                or "migrations/" in rel
            ):
                continue
            if rel.startswith("static/"):
                old = reference[key]
                new = env.loader.get_source(env, key)[0].replace("\r\n", "\n")
            else:
                old = oldenv.get_template(key).render(oldcontext)
                new = env.get_template(key).render(context)
            if rel in HOOKS:
                marker, hook = HOOKS[rel]
                block = marker + "\n" + hook
                if block in (read(root, rel) or b"").decode().replace("\r\n", "\n"):
                    old = old.replace(marker, block)
                    new = new.replace(marker, block)
            if old != new or rel in {
                "config/urls.py",
                "config/settings/base.py",
                "apps/core/navigation.py",
                "apps/core/urls.py",
            }:
                result.compare(rel, old, new, keep)
        for directory in ("apps/widgets", "config/pages"):
            folder = checked(root, directory)
            if folder.exists() and not m.raw["options"].get("page_version"):
                result.conflicts.append(directory)
                result.reasons[directory] = "existing directory, review before installing widgets"
                result.originals[directory] = result.candidates[directory] = b""
        additions = (
            set()
            if m.template_version
            in {
                "0.6.8",
                "0.6.9",
                "0.7.0",
                "0.7.1",
                "0.7.2",
                "0.7.3",
                "0.7.4",
                "0.7.5",
                "0.7.6",
                "0.7.7",
                "0.7.9",
                "0.7.13",
            }
            else set(config.LAYOUT_FILES)
        )
        if m.template_version not in {
            "0.6.6",
            "0.6.7",
            "0.6.8",
            "0.6.9",
            "0.7.0",
            "0.7.1",
            "0.7.2",
            "0.7.3",
            "0.7.4",
            "0.7.5",
            "0.7.6",
            "0.7.7",
            "0.7.9",
            "0.7.13",
        }:
            additions.update(config.EDITOR_FILES)
        if m.template_version not in {
            "0.6.5",
            "0.6.6",
            "0.6.7",
            "0.6.8",
            "0.6.9",
            "0.7.0",
            "0.7.1",
            "0.7.2",
            "0.7.3",
            "0.7.4",
            "0.7.5",
            "0.7.6",
            "0.7.7",
            "0.7.9",
            "0.7.13",
        }:
            additions.update(config.WIDGET_FILES)
        if m.template_version not in {"0.7.4", "0.7.5", "0.7.6", "0.7.7", "0.7.9", "0.7.13"}:
            additions.update(config.DESIGN_FILES)
        if m.template_version not in {"0.7.5", "0.7.6", "0.7.7", "0.7.9", "0.7.13"}:
            additions.update(config.UI_FILES)
        if m.template_version not in {"0.7.6", "0.7.7", "0.7.9", "0.7.13"}:
            additions.update(config.CATALOG_FILES)
        if m.template_version != "0.7.13":
            additions.update(config.METRIC_FILES)
        additions.update(config.WORKSPACE_FILES)
        if legacy:
            additions.update(NEW)
        for rel in sorted(additions):
            key = "django_labb/" + rel
            body = (
                env.loader.get_source(env, key)[0]
                if rel.startswith("static/")
                else env.get_template(key).render(context)
            )
            result.compare(rel, None, body, keep)
            paths.add(rel)
        # Compare only the affected module templates. Preserve local migration history.
        for key, model in modules.items():
            if themes_only:
                continue
            if m.template_version in {
                "0.7.0",
                "0.7.1",
                "0.7.2",
                "0.7.3",
                "0.7.4",
                "0.7.5",
                "0.7.6",
            }:
                custom = data.get("modules", {}).get(key, {}).get("schema")
                values = module_context(key, model, validate(custom) if custom else STANDARD)
                updates = [(f"apps/{key}/views.py", "views")]
                for page in ("list", "detail"):
                    updates.append((f"apps/{key}/templates/{key}/{page}.html", f"{page}.html"))
                if m.tests_enabled and not custom:
                    updates.append((f"tests/test_crud_{key}.py", "tests"))
                for rel, template in updates:
                    name = f"crud/{template}.j2"
                    result.compare(
                        rel,
                        oldenv.get_template(name).render(values),
                        env.get_template(name).render(values),
                        keep,
                    )
                continue
            old = render_module(key, model, m.tests_enabled, oldenv, legacy=legacy)
            folder = checked(root, f"apps/{key}/migrations")
            initial = f"apps/{key}/migrations/0001_initial.py"
            result.originals[initial] = read(root, initial)
            extra = [
                f
                for f in folder.glob("*.py")
                if f.name not in {"__init__.py", "0001_initial.py", "0002_export.py"}
            ]
            for extra_path in extra:
                rel = extra_path.relative_to(root).as_posix()
                result.originals[rel] = read(root, rel)
                if rel not in keep or legacy:
                    result.conflicts.append(rel)
                    result.candidates[rel] = result.originals[rel] or b""
                    result.reasons[rel] = (
                        "custom migration history, preserve applied migrations and review dependencies"
                    )
            if not result.originals[initial]:
                result.conflicts.append(initial)
                result.candidates[initial] = old[initial].encode()
                result.reasons[initial] = "missing initial migration"
            for rel, new in render_module(
                key, model, m.tests_enabled, env, schema=STANDARD
            ).items():
                if "/migrations/" in rel and rel in old:
                    original = read(root, rel)
                    result.originals[rel] = original
                    if original is not None and rel in keep:
                        continue
                    normalized = original.replace(b"\r\n", b"\n") if original is not None else None
                    if normalized != old[rel].encode() and rel not in result.conflicts:
                        result.conflicts.append(rel)
                        result.candidates[rel] = old[rel].encode()
                        result.reasons[rel] = (
                            "divergent migration, review history and preserve applied migrations"
                        )
                    continue
                result.compare(rel, old.get(rel), new, keep)
                paths.add(rel)
    data["files"]["scaffold"] = sorted(paths)
    data["generator"]["version"] = __version__
    data["template"]["version"] = target
    if m.dashboard:
        data["options"].setdefault("preset", "standard")
        data["options"].setdefault("page_version", 1)
    if m.ai_docs:
        data["files"]["documentation"] = sorted(
            set(m.documentation_files) | set(documentation_files_for(True, m.dashboard))
        )
    updated = replace(
        m,
        template_version=target,
        documentation_files=tuple(data["files"]["documentation"]),
        generator_version=__version__,
        scaffold_files=tuple(sorted(paths)),
    )
    facts = inspect_project(root, updated)
    models_path = "apps/accounts/models.py"
    if models_path in result.updates:
        from .inspection import _model_classes_from_source

        models = _model_classes_from_source(
            result.updates[models_path].decode(), models_path, "accounts"
        )
        facts = replace(
            facts,
            models=tuple(models) + facts.models,
            apps=tuple(
                replace(app, has_models=True) if app.label == "accounts" else app
                for app in facts.apps
            ),
        )
    from .inspection import _model_classes_from_source

    projected = []
    for model in facts.models:
        if model.file in result.updates:
            classes = _model_classes_from_source(
                result.updates[model.file].decode(), model.file, model.app
            )
            model = next((item for item in classes if item.name == model.name), model)
        projected.append(model)
    facts = replace(facts, models=tuple(projected), planned_sources=result.updates.copy())
    added = [rel for rel in result.updates if "/migrations/" in rel]
    facts = replace(
        facts,
        migration_files=tuple(sorted(set(facts.migration_files + tuple(added)))),
        files_present={**facts.files_present, **{r: True for r in NEW if m.dashboard}},
    )
    for entry in plan_docs(root, updated, facts).entries:
        rel = entry.spec.path
        if m.ai_docs and rel not in m.documentation_files:
            if entry.new_text is None or entry.old_text is not None:
                raise GenerationError(f"Review existing {rel} before upgrading.")
            result.compare(rel, None, entry.new_text, ())
            continue
        if rel not in m.documentation_files:
            continue
        if entry.status == STATUS_CONFLICT or entry.old_text is None or entry.new_text is None:
            result.originals[rel] = read(root, rel)
            result.candidates[rel] = result.originals[rel] or b""
            result.conflicts.append(rel)
        elif entry.new_text != entry.old_text:
            result.compare(rel, entry.old_text.replace("\r\n", "\n"), entry.new_text, ())
    result.updates[MANIFEST] = json.dumps(data, indent=2, ensure_ascii=False).encode() + b"\n"
    return result
