"""Project previews derived from the same package resources as generation."""

from . import config, generator
from .crud import STANDARD, render_module
from .docs_generator import documentation_files_for


def preview(options, plan):
    paths = set(
        generator.expected_scaffold_files(
            options.tests_enabled, options.dashboard, options.template_id
        )
    )
    if options.standalone_auth:
        paths.update(
            p for p in generator.SIGNIN_FILES if options.tests_enabled or not p.startswith("tests/")
        )
    paths.update(documentation_files_for(options.ai_docs, options.dashboard))
    paths.add(config.MANIFEST_FILENAME)
    paths.update(f"config/pages/{name}.json" for name in options.setup.pages)
    for key, model, schema in options.setup.modules:
        paths.update(
            render_module(
                key,
                model,
                options.tests_enabled,
                generator.scaffold_environment(),
                schema=schema or STANDARD,
            )
        )
    steps = []
    if options.lock:
        steps.append("uv lock")
    if options.install:
        steps.append("uv sync")
        if "package.json" in paths:
            steps.extend(["npm install", "uv run labb build"])
            paths.add("package-lock.json")
    if steps:
        paths.add("uv.lock")
    return {
        **plan.as_dict(),
        "project": options.project.slug,
        "dry_run": True,
        "dashboard": options.dashboard,
        "python": options.python_version,
        "database": options.database,
        "dashboard_theme": options.dashboard_theme if options.dashboard else None,
        "public_landing": options.setup.public_landing,
        "layouts": options.setup.layouts if options.dashboard else None,
        "modules": [key for key, _, _ in options.setup.modules],
        "preset": options.preset if options.dashboard else None,
        "files": sorted(paths),
        "install_steps": steps,
    }


def feature_choices(
    template,
    components,
    feature_preset,
    modules,
    public_landing,
    preset,
    dashboard_theme,
    layouts,
    flags,
    lock,
):
    """Bind explicit flags once so the picker and automated path validate identically."""
    from .components import BASES, layout_for, parse, preset_keys, resolve
    from .registry import registry

    requested = parse(components or [])
    for base in template or []:
        requested.extend(parse([registry.get(base).id]))
    if feature_preset:
        requested.extend(
            preset_keys(feature_preset, next((k for k in requested if k in BASES), "django-labb"))
        )
    if modules:
        requested.append("crud")
    if public_landing:
        requested.append("public-landing")
    if (
        flags["dashboard"]
        or preset is not None
        or dashboard_theme is not None
        or layouts is not None
    ):
        requested.append("dashboard")
    disabled = [key for key, value in flags.items() if value is False]
    requested.extend(k for k, v in flags.items() if v is True)
    if lock:
        requested.append("lock")

    def select(keys):
        choices = parse([*requested, *keys])
        return resolve(choices, disabled=disabled, layout=layout_for(choices, layouts))

    return select
