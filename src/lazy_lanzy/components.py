"""Resolve requested components into a single supported Django project."""

from dataclasses import dataclass

from .config import DEFAULT_TEMPLATE, TEMPLATE_DJANGO_PORTFOLIO, TEMPLATE_DJANGO_REST_API
from .errors import UsageError
from .registry import registry


@dataclass(frozen=True)
class Component:
    label: str
    requires: tuple[str, ...] = ()


CATALOG = {
    "django-labb": Component("Django + labb"),
    "portfolio": Component("Django Portfolio", ("contact-inbox",)),
    "rest-api": Component("Django REST API", ("jwt", "openapi")),
    "dashboard": Component("Dashboard", ("django-labb", "analytics", "users", "widgets")),
    "public-landing": Component("Public homepage", ("dashboard",)),
    "crud": Component("CRUD modules", ("dashboard", "permissions")),
    "widget-editor": Component("Shared widget editor", ("dashboard",)),
    "role-defaults": Component("Role layouts", ("widget-editor", "roles")),
    "personal-layouts": Component("Personal layouts", ("role-defaults",)),
    "analytics": Component("Analytics", ("permissions",)),
    "users": Component("User management", ("roles",)),
    "roles": Component("Roles", ("permissions",)),
    "permissions": Component("Permissions", ("authentication",)),
    "authentication": Component("Django authentication"),
    "widgets": Component("Dashboard widgets", ("permissions",)),
    "contact-inbox": Component("Portfolio contact inbox"),
    "jwt": Component("JWT authentication"),
    "openapi": Component("OpenAPI documentation"),
    "docs": Component("AI documentation"),
    "tests": Component("Tests and lint configuration"),
    "lock": Component("Dependency lock"),
    "install": Component("Install dependencies"),
}
BASES = {
    "django-labb": DEFAULT_TEMPLATE,
    "portfolio": TEMPLATE_DJANGO_PORTFOLIO,
    "rest-api": TEMPLATE_DJANGO_REST_API,
}
ALIASES = {v: k for k, v in BASES.items()}
MODES = {
    "fixed": (),
    "shared": ("widget-editor",),
    "roles": ("role-defaults",),
    "personal": ("personal-layouts",),
}
# Capabilities bundled with a starter need that host when requested directly.
HOSTS = {
    k: "dashboard"
    for k in ("analytics", "users", "roles", "permissions", "authentication", "widgets")
}
HOSTS.update({"contact-inbox": "portfolio", "jwt": "rest-api", "openapi": "rest-api"})


@dataclass(frozen=True)
class Plan:
    template: str
    requested: tuple[str, ...]
    resolved: tuple[str, ...]

    @property
    def automatic(self):
        return tuple(k for k in self.resolved if k not in self.requested)

    def as_dict(self):
        return dict(
            template=self.template,
            requested=list(self.requested),
            resolved=list(self.resolved),
            automatic=list(self.automatic),
        )


def parse(values):
    result = []
    for value in values:
        for part in value.split(","):
            key = part.strip().lower()
            key = ALIASES.get(key, key)
            if key not in CATALOG:
                if key in {s.id for s in registry.planned()}:
                    registry.get(key)
                raise UsageError(f"Unknown component {part!r}. Run lazy-lanzy components.")
            if key not in result:
                result.append(key)
    return result


def resolve(values, *, template=None, disabled=(), layout=None):
    requested = parse(values)
    layout = layout_for(requested, layout)
    if template:
        base = ALIASES[registry.get(template).id]
        if base not in requested:
            requested.append(base)
    if layout is not None and layout not in MODES:
        raise UsageError("Choose --layouts personal, roles, shared or fixed.")
    resolved = []
    visiting = set()

    def include(key):
        if key in resolved:
            return
        if key in visiting:
            raise UsageError(f"Circular component dependency at {key}.")
        visiting.add(key)
        for dep in CATALOG[key].requires:
            include(dep)
        visiting.remove(key)
        resolved.append(key)

    for key in requested:
        include(HOSTS.get(key, key))
        include(key)
    if layout is not None:
        include("dashboard")
    if "dashboard" in resolved:
        mode = layout or "personal"
        for dep in MODES[mode]:
            include(dep)
        for level, keys in MODES.items():
            if keys and keys[0] in resolved and list(MODES).index(level) > list(MODES).index(mode):
                raise UsageError(
                    f"{keys[0]} conflicts with --layouts {mode}. Choose {level} or remove the layout restriction."
                )
    bases = [k for k in BASES if k in resolved]
    if not bases:
        include("django-labb")
        bases = ["django-labb"]
    if len(bases) > 1:
        if "dashboard" in resolved:
            other = next(BASES[k] for k in bases if k != "django-labb")
            raise UsageError(
                f"Template {other!r} does not support --dashboard or dashboard components. Choose django-labb for a protected workspace, or remove the dashboard selection."
            )
        raise UsageError(
            "Incompatible starters: "
            + ", ".join(BASES[k] for k in bases)
            + ". Choose one starter. Dashboard and public-landing can share django-labb. Portfolio and REST API require separate projects in this release."
        )
    for key in disabled:
        if key in resolved:
            raise UsageError(
                f"The selected components require {key}. Remove --no-{key} or change your selection."
            )
    return Plan(BASES[bases[0]], tuple(requested), tuple(resolved))


def layout_for(selected, explicit):
    if explicit:
        return explicit
    for mode in reversed(MODES):
        if any(key in selected for key in MODES[mode]):
            return mode
    return None


def pick(ui, validate):
    from .ui.prompts import SelectChoice, select_many

    labels = [
        ("django-labb", "Clean site or dashboard"),
        ("portfolio", "Standalone site and contact inbox"),
        ("rest-api", "Standalone API with JWT and OpenAPI"),
        ("dashboard", "Accounts, permissions, analytics and widgets"),
        ("public-landing", "Public site with /dashboard/"),
        ("crud", "Design a module in the builder"),
        ("widget-editor", "One shared layout"),
        ("role-defaults", "Role and shared layouts"),
        ("personal-layouts", "Personal, role and shared layouts"),
    ]
    return select_many(
        ui,
        "Template and components",
        [SelectChoice(k, CATALOG[k].label, help_text) for k, help_text in labels],
        validate=validate,
    )


def initial_components(options):
    """Canonical generation record shared by Python and CLI callers."""
    keys = [options.template_id]
    for key, enabled in (
        ("dashboard", options.dashboard),
        ("public-landing", options.setup.public_landing),
        ("crud", options.setup.modules),
        ("docs", options.ai_docs),
        ("tests", options.tests_enabled),
        ("lock", options.lock),
        ("install", options.install),
    ):
        if enabled:
            keys.append(key)
    plan = resolve(keys, layout=options.setup.layouts if options.dashboard else None)
    return {"template": plan.template, "resolved": sorted(plan.resolved)}
