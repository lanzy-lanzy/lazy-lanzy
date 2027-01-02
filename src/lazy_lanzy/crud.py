"""Add independent Django apps without rewriting existing application code."""

import json
import keyword
import re
from importlib.resources import files as resources
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import DictLoader, TemplateError

from lazy_lanzy.config import BASELINES, GENERATOR_VERSION, MANIFEST_FILENAME, SCAFFOLD_VERSION
from lazy_lanzy.errors import CollisionError, GenerationError, UsageError
from lazy_lanzy.generator import scaffold_environment
from lazy_lanzy.inspection import load_manifest
from lazy_lanzy.schema import STANDARD, context_for

RESERVED = set(
    "pages widgets admin auth accounts common core contenttypes sessions messages staticfiles static media "
    "analytics settings components health dashboard users login register logout reset "
    "django_cotton labb django_browser_reload config tests apps".split()
)
REGISTRY = "config/crud.json"


def model_name(key: str, model: str | None) -> str:
    if (
        not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z][a-z0-9]*)*", key)
        or len(key) > 32
        or key in RESERVED
        or keyword.iskeyword(key)
        or re.fullmatch(r"con|aux|prn|nul|com[1-9]|lpt[1-9]", key)
    ):
        raise UsageError("Use an available lowercase module name such as products or stock_items.")
    if model is None:
        stem = key
        if key.endswith("ies") and len(key) > 3:
            stem = key[:-3] + "y"
        elif key.endswith(("sses", "ches", "shes", "xes", "zes")):
            stem = key[:-2]
        elif key.endswith("s") and not key.endswith(("ss", "us", "is")):
            stem = key[:-1]
        model = stem.title().replace("_", "")
    if (
        not re.fullmatch(r"[A-Z][A-Za-z0-9]{0,31}", model)
        or keyword.iskeyword(model)
        or model in {"TimeStampedModel", "Meta"}
    ):
        raise UsageError("Choose a singular model with --model, e.g. --model Product.")
    return model


def read_registry(root: Path) -> dict[str, str]:
    try:
        modules = json.loads((root / REGISTRY).read_text(encoding="utf8"))
        if not isinstance(modules, dict):
            raise ValueError
        for name, model in modules.items():
            if not isinstance(model, str):
                raise ValueError
            model_name(name, model)
    except (OSError, ValueError, UsageError) as exc:
        raise GenerationError(
            "Missing or invalid config/crud.json. Check the dashboard upgrade guide."
        ) from exc
    return modules


def _check_path(root: Path, rel: str) -> Path:
    path = root / rel
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise GenerationError(f"Unsafe project path: {rel}")
    return path


def add_crud(root: Path, key: str, model: str | None, dry_run: bool, *, schema=None) -> list[str]:
    root = root.resolve()
    if schema:
        if model and schema.get("model", model) != model:
            raise UsageError("Match --model to schema.model")
        model = schema.get("model", model)
    model = model_name(key, model)
    manifest = load_manifest(root)
    if manifest.template_id != "django-labb" or not manifest.dashboard:
        raise UsageError("CRUD modules require a django-labb dashboard project.")
    if manifest.template_version == "0.6.0":
        raise GenerationError("Run lazy-lanzy upgrade before adding modules with modal forms.")
    for dependency in ("apps/core/tables.py", "templates/core/table.html"):
        if not _check_path(root, dependency).is_file():
            raise GenerationError(f"Missing {dependency}. Run lazy-lanzy upgrade first.")
    registry = _check_path(root, REGISTRY)
    metadata = _check_path(root, MANIFEST_FILENAME)
    modules = read_registry(root)
    for rel in ("config/settings/base.py", "config/urls.py", "apps/core/navigation.py"):
        if "CRUD_MODULES" not in _check_path(root, rel).read_text(encoding="utf8"):
            raise GenerationError(f"Missing CRUD integration in {rel}. Check the upgrade guide.")
    app = f"apps/{key}"
    test = f"tests/test_crud_{key}.py"
    targets = [app, f"templates/{key}"]
    if manifest.tests_enabled:
        targets.append(test)
    if key in modules or any(_check_path(root, name).exists() for name in targets):
        raise CollisionError(
            f"Module {key} conflicts with existing files or registration. No changes made."
        )

    supports_schema = manifest.template_version in {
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
        SCAFFOLD_VERSION,
    }
    if schema and not supports_schema:
        raise UsageError("Run lazy-lanzy upgrade before using --schema.")
    definition = (schema or STANDARD) if supports_schema else None
    env = scaffold_environment()
    if definition is None:
        # Keep new default modules compatible with the host project's table API.
        baseline = BASELINES.get(manifest.template_version)
        if not baseline or manifest.template_version == "0.5.0":
            raise GenerationError("Run lazy-lanzy upgrade before adding modules.")
        ref = resources("lazy_lanzy").joinpath(f"reference_{baseline}.json")
        env = env.overlay(loader=DictLoader(json.loads(ref.read_text(encoding="utf8"))))
    if definition and manifest.template_version not in {
        "0.7.7",
        "0.7.9",
        "0.7.13",
        SCAFFOLD_VERSION,
    }:
        from jinja2 import ChoiceLoader

        previous = resources("lazy_lanzy").joinpath("reference_076.json")
        env = env.overlay(
            loader=ChoiceLoader(
                [DictLoader(json.loads(previous.read_text(encoding="utf8"))), env.loader]
            )
        )
    files = render_module(key, model, manifest.tests_enabled, env, schema=definition)
    modules[key] = model
    data = manifest.raw
    if definition:
        data.setdefault("modules", {})[key] = {
            "model": model,
            "version": 1,
            "schema": schema,
            "generator": GENERATOR_VERSION,
        }
    data["files"]["scaffold"] = sorted(set(manifest.scaffold_files) | set(files) | {REGISTRY})
    if not dry_run:
        _install(root, root / app, files, {registry: modules, metadata: data})
    return [*files, REGISTRY, MANIFEST_FILENAME]


def module_context(key, model, schema):
    return dict(
        **context_for(schema),
        key=key,
        model=model,
        title=key.replace("_", " ").title(),
        label=re.sub(r"(?<!^)(?=[A-Z])", " ", model).lower(),
    )


def render_module(key, model, tests_enabled, env, *, legacy=False, schema=None):
    app = f"apps/{key}"
    test = f"tests/test_crud_{key}.py"
    context = module_context(key, model, schema)
    files = {f"{app}/__init__.py": "", f"{app}/migrations/__init__.py": ""}
    if schema:
        files[f"{app}/table_config.py"] = context["config_source"]
    templates = {
        f"{app}/{part}.py": part for part in ("apps", "models", "forms", "views", "urls", "admin")
    }
    templates[f"{app}/migrations/0001_initial.py"] = "migration"
    if not legacy:
        templates[f"{app}/migrations/0002_export.py"] = "export"
    for page in ("list", "detail", "form", "delete"):
        templates[f"{app}/templates/{key}/{page}.html"] = page + ".html"
    if tests_enabled:
        templates[test] = "schema_tests" if context["custom"] else "tests"
    try:
        for rel, template in templates.items():
            files[rel] = env.get_template(f"crud/{template}.j2").render(context)
    except TemplateError as exc:
        raise GenerationError(f"Cannot render CRUD templates: {exc}") from exc

    return files


def _install(root, app, files, updates):
    # Exclusive creation prevents an existing app or test from being overwritten.
    created = []
    directories = []
    backups = {}
    with TemporaryDirectory(dir=root) as tmp:
        try:
            app.mkdir()
            directories.append(app)
            for rel, source in files.items():
                path = root / rel
                for parent in reversed(path.relative_to(root).parents):
                    folder = root / parent
                    if not folder.exists():
                        folder.mkdir()
                        directories.append(folder)
                with path.open("x", encoding="utf8", newline="\n") as stream:
                    created.append(path)
                    stream.write(source)
            for path, data in updates.items():
                replacement = Path(tmp) / path.name
                replacement.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf8",
                    newline="\n",
                )
                backup = Path(tmp) / (path.name + ".bak")
                backup.write_bytes(path.read_bytes())
                replacement.replace(path)
                backups[path] = backup
        except BaseException:
            for path, backup in backups.items():
                backup.replace(path)
            for path in reversed(created):
                path.unlink(missing_ok=True)
            for folder in reversed(directories):
                folder.rmdir()
            raise
