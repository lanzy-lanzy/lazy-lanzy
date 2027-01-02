"""AI-facing documentation rendering with safe, marker-based refreshes.

Every generated Markdown file contains two regions:

* a managed block (between the managed markers) that ``lazy-lanzy docs`` owns
  and refreshes from the packaged templates, and
* a user-maintained block (between the user markers) that the command never
  edits.

If markers are missing or malformed the file is never rewritten. Existing
files that were not created by Lazy-Lanzy are skipped and reported.
"""

from __future__ import annotations

import dataclasses
import difflib
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined

from lazy_lanzy import config
from lazy_lanzy.errors import DocsError
from lazy_lanzy.inspection import Manifest, ProjectFacts, dump_manifest

MANAGED_BEGIN = "<!-- lazy-lanzy:managed:begin -->"
MANAGED_END = "<!-- lazy-lanzy:managed:end -->"
USER_BEGIN = "<!-- lazy-lanzy:user:begin -->"
USER_END = "<!-- lazy-lanzy:user:end -->"

USER_PLACEHOLDER = (
    "## Project-specific notes\n"
    "\n"
    "_Add project-specific decisions, context, and conventions here. This section is "
    "outside the generated block; `lazy-lanzy docs` preserves it exactly._"
)

STATUS_CREATE = "create"
STATUS_UPDATE = "update"
STATUS_UNCHANGED = "unchanged"
STATUS_SKIP = "skip"
STATUS_CONFLICT = "conflict"


@dataclass(frozen=True)
class DocSpec:
    """One managed Markdown document."""

    path: str
    template: str
    title: str
    description: str
    ai_doc: bool = True


WIDGET_GUIDE = "docs/WIDGET_GUIDE.md"
DASHBOARD_GUIDE = "docs/DASHBOARD_GUIDE.md"
AI_GUIDE = "docs/AI_DEVELOPMENT.md"
DESIGN_GUIDES = (
    "docs/DESIGN_SYSTEM.md",
    "docs/UX_PATTERNS.md",
    "docs/COMPONENT_CATALOG.md",
    "docs/ACCESSIBILITY.md",
    "docs/MOTION_GUIDELINES.md",
)
DOC_SPECS: tuple[DocSpec, ...] = (
    *(
        DocSpec(
            path,
            path + ".j2",
            Path(path).stem.replace("_", " ").title(),
            "Project conventions and verification steps.",
        )
        for path in (AI_GUIDE, *DESIGN_GUIDES)
    ),
    DocSpec(
        WIDGET_GUIDE,
        WIDGET_GUIDE + ".j2",
        "Widget guide",
        "Compose permission-aware dashboard pages.",
    ),
    DocSpec(
        DASHBOARD_GUIDE,
        DASHBOARD_GUIDE + ".j2",
        "Dashboard Guide",
        "Extend dashboard views and navigation.",
    ),
    DocSpec(
        "README.md",
        "README.md.j2",
        "README",
        "Human-oriented quick start and feature list.",
        ai_doc=False,
    ),
    DocSpec(
        "AGENTS.md",
        "AGENTS.md.j2",
        "AGENTS",
        "Main cross-agent instruction document.",
    ),
    DocSpec(
        "GEMINI.md",
        "GEMINI.md.j2",
        "GEMINI",
        "Pointer to AGENTS.md for Gemini-based agents.",
    ),
    DocSpec(
        "CLAUDE.md",
        "CLAUDE.md.j2",
        "CLAUDE",
        "Pointer to AGENTS.md for Claude-based agents.",
    ),
    DocSpec(
        "ARCHITECTURE.md",
        "ARCHITECTURE.md.j2",
        "Architecture",
        "Module map, dependencies, boundaries, request lifecycle, rationale.",
    ),
    DocSpec(
        "DEVELOPMENT.md",
        "DEVELOPMENT.md.j2",
        "Development",
        "uv commands, environment setup, migrations, server, CSS watcher, tests.",
    ),
    DocSpec(
        "CONTRIBUTING.md",
        "CONTRIBUTING.md.j2",
        "Contributing",
        "Local development, tests, and change-review conventions.",
    ),
    DocSpec(
        "docs/PROJECT_OVERVIEW.md",
        "docs/PROJECT_OVERVIEW.md.j2",
        "Project overview",
        "Purpose, scope, and currently implemented features.",
    ),
    DocSpec(
        "docs/SYSTEM_ARCHITECTURE.md",
        "docs/SYSTEM_ARCHITECTURE.md.j2",
        "System architecture",
        "Components, request flow, and CSS build pipeline.",
    ),
    DocSpec(
        "docs/DATABASE_DESIGN.md",
        "docs/DATABASE_DESIGN.md.j2",
        "Database design",
        "Actual models, framework tables, and clearly labeled future proposals.",
    ),
    DocSpec(
        "docs/CODING_STANDARDS.md",
        "docs/CODING_STANDARDS.md.j2",
        "Coding standards",
        "Django, Python, template, service, naming, validation, and testing conventions.",
    ),
    DocSpec(
        "docs/UI_GUIDELINES.md",
        "docs/UI_GUIDELINES.md.j2",
        "UI guidelines",
        "labb, Tailwind CSS, daisyUI, accessibility, responsiveness, and theming.",
    ),
    DocSpec(
        "docs/SECURITY.md",
        "docs/SECURITY.md.j2",
        "Security",
        "Authentication, permissions, CSRF, secrets, and secure defaults.",
    ),
    DocSpec(
        "docs/TESTING.md",
        "docs/TESTING.md.j2",
        "Testing",
        "Test layout, commands, coverage expectations, and acceptance criteria.",
    ),
    DocSpec(
        "docs/DEPLOYMENT.md",
        "docs/DEPLOYMENT.md.j2",
        "Deployment",
        "Environment settings, static assets, migrations, hosts, SQLite cautions.",
    ),
)

DOC_SPECS_BY_PATH = {spec.path: spec for spec in DOC_SPECS}
ALL_DOC_PATHS: tuple[str, ...] = tuple(spec.path for spec in DOC_SPECS)
AI_DOC_PATHS: tuple[str, ...] = tuple(spec.path for spec in DOC_SPECS if spec.ai_doc)


def documentation_files_for(
    ai_docs: bool, dashboard: bool = False, version: str = config.SCAFFOLD_VERSION
) -> list[str]:
    """Return the documentation paths produced for the given option."""
    if ai_docs:
        return [
            path
            for path in ALL_DOC_PATHS
            if (dashboard or path not in (DASHBOARD_GUIDE, WIDGET_GUIDE, *DESIGN_GUIDES))
            and (
                version in ("0.7.6", "0.7.7", "0.7.9", "0.7.13", config.SCAFFOLD_VERSION)
                or path not in (AI_GUIDE, *DESIGN_GUIDES)
            )
        ]
    return ["README.md"]


def _build_environment() -> Environment:
    # Custom delimiters keep Django template syntax ({% ... %}, {{ ... }}) in
    # scaffold and documentation templates untouched.
    return Environment(
        loader=PackageLoader("lazy_lanzy", "documentation"),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        autoescape=False,
        variable_start_string="[[",
        variable_end_string="]]",
        block_start_string="[%",
        block_end_string="%]",
        comment_start_string="[#",
        comment_end_string="#]",
    )


_ENV: Environment | None = None


def _environment() -> Environment:
    global _ENV
    if _ENV is None:
        _ENV = _build_environment()
    return _ENV


def _module_guide(facts):
    import ast
    import re

    from .crud import read_registry
    from .errors import GenerationError

    def tree(key, part):
        rel = f"apps/{key}/{part}.py"
        path = facts.root / rel
        if not path.resolve().is_relative_to(facts.root.resolve()):
            raise ValueError
        source = facts.planned_sources.get(rel)
        return ast.parse(source.decode() if source else path.read_text(encoding="utf8"))

    lines = []
    try:
        modules = read_registry(facts.root)
    except GenerationError:
        return "Review config/crud.json before editing modules."
    for key, model in modules.items():
        permissions = ", ".join(
            f"`{key}.{a}_{model.lower()}`" for a in ("view", "add", "change", "delete", "export")
        )
        lines.append(f"### {model} in `apps/{key}/`\n\nCheck {permissions}.")
        try:
            cls = next(
                node
                for node in tree(key, "models").body
                if isinstance(node, ast.ClassDef) and node.name == model
            )
            names = [
                target.id
                for node in cls.body
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                for target in node.targets
                if isinstance(target, ast.Name)
            ]
            lines.append("Declared fields include " + ", ".join(names) + ".")
            cfg = tree(key, "table_config")
            for attr in (
                "DISPLAY",
                "ACTIVE_FIELD",
                "COLUMNS",
                "SEARCH",
                "SORT",
                "FILTERS",
                "EXPORT_FIELDS",
            ):
                value = ast.literal_eval(
                    next(
                        n.value
                        for n in cfg.body
                        if isinstance(n, ast.Assign)
                        and isinstance(n.targets[0], ast.Name)
                        and n.targets[0].id == attr
                    )
                )
                values = [value] if isinstance(value, str) else value or []
                if not isinstance(values, (list, tuple)) or not all(
                    isinstance(v, str) and re.fullmatch("[a-z0-9_]+", v) for v in values
                ):
                    raise ValueError
                lines.append(f"- `{attr}` — " + (", ".join(values) or "none"))
        except (ValueError, TypeError, StopIteration, SyntaxError, OSError, RecursionError):
            lines.append(
                "Incomplete static inspection. Review the model, views and table configuration manually."
            )
        lines.append("")
    return "\n".join(lines)


def _template_context(facts: ProjectFacts) -> dict[str, object]:
    context: dict[str, object] = {
        field.name: getattr(facts, field.name) for field in dataclasses.fields(facts)
    }
    context["standalone_auth"] = (
        not facts.dashboard and "authentication" in facts.initial_components
    )
    context["crud"] = facts.dashboard and facts.files_present.get("config/crud.json", False)
    context["module_guide"] = _module_guide(facts) if context["crud"] else ""
    context["roles"] = facts.dashboard and facts.files_present.get("apps/accounts/roles.py", False)
    context["authentication"] = facts.dashboard and facts.files_present.get(
        "apps/accounts/urls.py", False
    )
    context["is_portfolio"] = facts.template_id == config.TEMPLATE_DJANGO_PORTFOLIO
    context["is_rest_api"] = facts.template_id == config.TEMPLATE_DJANGO_REST_API
    context["has_frontend"] = facts.template_id != config.TEMPLATE_DJANGO_REST_API
    context["root"] = facts.root
    context["output_css_display"] = facts.output_css_display
    context["concrete_models"] = facts.concrete_models
    context["abstract_models"] = facts.abstract_models
    return context


def render_managed_block(spec: DocSpec, facts: ProjectFacts) -> str:
    """Render the managed marker block for one document."""
    specialized = facts.template_id in (
        config.TEMPLATE_DJANGO_PORTFOLIO,
        config.TEMPLATE_DJANGO_REST_API,
    ) and spec.path not in ("CLAUDE.md", "GEMINI.md", AI_GUIDE)
    template = _environment().get_template("specialized.md.j2" if specialized else spec.template)
    body = template.render(
        **_template_context(facts), document=spec.path, doc_title=spec.title
    ).rstrip("\n")
    body = re.sub(r"\n{3,}", "\n\n", body)
    note = (
        f"<!-- Generated by {config.GENERATOR_NAME} {facts.generator_version} from template "
        f"{facts.template_id} {facts.template_version}. This block is refreshed by "
        "`lazy-lanzy docs`; add project notes in the user-maintained block below. "
        "Do not edit inside the managed markers. -->"
    )
    return f"{MANAGED_BEGIN}\n{note}\n\n{body}\n{MANAGED_END}"


def new_document_text(spec: DocSpec, facts: ProjectFacts) -> str:
    """Render a complete new document including the user-maintained block."""
    managed = render_managed_block(spec, facts)
    return f"{managed}\n\n{USER_BEGIN}\n{USER_PLACEHOLDER}\n{USER_END}\n"


class MarkerIssue(Exception):
    """Existing content cannot be safely refreshed."""

    def __init__(self, message: str, *, unmanaged: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.unmanaged = unmanaged


@dataclass(frozen=True)
class MarkerLayout:
    managed_start: int
    managed_end: int


def locate_markers(text: str) -> MarkerLayout:
    """Locate and validate the managed and user marker lines in a document.

    Raises :class:`MarkerIssue` when the file has no markers (an unmanaged
    file) or when markers are duplicated, missing, or overlapping.
    """
    lines = text.splitlines(keepends=True)
    wanted = {MANAGED_BEGIN, MANAGED_END, USER_BEGIN, USER_END}
    positions: dict[str, list[tuple[int, int]]] = {marker: [] for marker in wanted}
    offset = 0
    for line in lines:
        marker = line.rstrip("\r\n")
        if marker in wanted:
            positions[marker].append((offset, offset + len(line)))
        offset += len(line)

    if not any(positions.values()):
        raise MarkerIssue(
            "existing file is not managed by lazy-lanzy docs (no managed/user markers); "
            "left untouched",
            unmanaged=True,
        )

    labels = {
        MANAGED_BEGIN: "managed begin",
        MANAGED_END: "managed end",
        USER_BEGIN: "user begin",
        USER_END: "user end",
    }
    for marker, spans in positions.items():
        if len(spans) != 1:
            if len(spans) == 0:
                raise MarkerIssue(
                    f"marker issue: missing the {labels[marker]} marker "
                    f"({len(spans)} found); left untouched"
                )
            raise MarkerIssue(
                f"marker issue: {len(spans)} {labels[marker]} markers found "
                "(expected exactly 1); left untouched"
            )

    mb = positions[MANAGED_BEGIN][0][0]
    me = positions[MANAGED_END][0][0]
    ub = positions[USER_BEGIN][0][0]
    ue = positions[USER_END][0][0]
    if mb > me:
        raise MarkerIssue("marker issue: managed end appears before managed begin; left untouched")
    if ub > ue:
        raise MarkerIssue("marker issue: user end appears before user begin; left untouched")
    managed_overlaps_user = (mb < ub < me) or (ub < mb < ue)
    if managed_overlaps_user:
        raise MarkerIssue("marker issue: managed and user blocks overlap; left untouched")

    return MarkerLayout(
        managed_start=mb,
        managed_end=positions[MANAGED_END][0][1],
    )


@dataclass
class DocPlanEntry:
    spec: DocSpec
    status: str
    path: Path
    old_text: str | None
    new_text: str | None
    message: str = ""

    def unified_diff(self) -> str:
        if self.old_text is None or self.new_text is None or self.old_text == self.new_text:
            return ""
        old_lines = self.old_text.splitlines(keepends=True)
        new_lines = self.new_text.splitlines(keepends=True)
        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{self.spec.path}",
            tofile=f"b/{self.spec.path}",
        )
        return "".join(diff)


@dataclass
class DocsPlan:
    root: Path
    manifest: Manifest
    entries: list[DocPlanEntry]

    @property
    def pending(self) -> list[DocPlanEntry]:
        return [e for e in self.entries if e.status in (STATUS_CREATE, STATUS_UPDATE)]

    @property
    def conflicts(self) -> list[DocPlanEntry]:
        return [e for e in self.entries if e.status == STATUS_CONFLICT]

    @property
    def skipped(self) -> list[DocPlanEntry]:
        return [e for e in self.entries if e.status == STATUS_SKIP]

    @property
    def unchanged(self) -> list[DocPlanEntry]:
        return [e for e in self.entries if e.status == STATUS_UNCHANGED]


def _read_text_preserving_newlines(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return handle.read()


def atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 text (LF line endings) atomically via a sibling temp file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.replace(temp_path, path)
    except OSError as exc:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise DocsError(
            f"Could not write {path}: {exc}",
            hint="Check that the file is not read-only and that you have write permission.",
        ) from exc


def plan_docs(root: Path, manifest: Manifest, facts: ProjectFacts) -> DocsPlan:
    """Compute deterministic per-file documentation actions without writing."""
    root = Path(root)
    entries: list[DocPlanEntry] = []
    for rel in documentation_files_for(True, manifest.dashboard, manifest.template_version):
        if rel == WIDGET_GUIDE and not manifest.raw["options"].get("page_version"):
            continue
        spec = DOC_SPECS_BY_PATH[rel]
        path = root / spec.path
        managed = render_managed_block(spec, facts)
        if not path.exists():
            entries.append(
                DocPlanEntry(
                    spec=spec,
                    status=STATUS_CREATE,
                    path=path,
                    old_text=None,
                    new_text=f"{managed}\n\n{USER_BEGIN}\n{USER_PLACEHOLDER}\n{USER_END}\n",
                    message="file does not exist yet",
                )
            )
            continue
        if not path.is_file():
            entries.append(
                DocPlanEntry(
                    spec=spec,
                    status=STATUS_CONFLICT,
                    path=path,
                    old_text=None,
                    new_text=None,
                    message="path exists but is not a regular file; left untouched",
                )
            )
            continue
        try:
            old_text = _read_text_preserving_newlines(path)
        except (OSError, UnicodeDecodeError) as exc:
            entries.append(
                DocPlanEntry(
                    spec=spec,
                    status=STATUS_CONFLICT,
                    path=path,
                    old_text=None,
                    new_text=None,
                    message=f"could not read file as UTF-8 text ({exc}); left untouched",
                )
            )
            continue
        try:
            layout = locate_markers(old_text)
        except MarkerIssue as issue:
            entries.append(
                DocPlanEntry(
                    spec=spec,
                    status=STATUS_SKIP if issue.unmanaged else STATUS_CONFLICT,
                    path=path,
                    old_text=old_text,
                    new_text=None,
                    message=issue.message,
                )
            )
            continue
        # ``managed_end`` points just past the newline that terminates the
        # managed end-marker line, so re-add exactly that one newline after the
        # rendered block (which itself has no trailing newline). Everything
        # after it (blank line, user block, trailing notes) is preserved
        # byte-for-byte, which keeps this replacement idempotent.
        new_text = (
            old_text[: layout.managed_start] + managed + "\n" + old_text[layout.managed_end :]
        )
        status = STATUS_UNCHANGED if new_text == old_text else STATUS_UPDATE
        entries.append(
            DocPlanEntry(
                spec=spec,
                status=status,
                path=path,
                old_text=old_text,
                new_text=new_text,
                message="managed block is current" if status == STATUS_UNCHANGED else "",
            )
        )
    return DocsPlan(root=root, manifest=manifest, entries=entries)


def plan_project_docs(root: Path, manifest: Manifest) -> DocsPlan:
    """Plan documentation actions from the manifest plus read-only inspection.

    When AI documentation is currently disabled, running ``docs`` enables the
    full layout-specific document set and synchronizes the manifest. Blocks are rendered
    against the post-refresh ``ai_docs=True`` facts so the very first ``docs``
    run produces final, idempotent content (including a refreshed README).
    ``plan.manifest`` intentionally keeps the on-disk manifest so
    :func:`apply_docs_plan` knows to write the updated manifest.
    """
    root = Path(root)
    effective = manifest
    if not manifest.ai_docs:
        effective = manifest.with_documentation(
            documentation_files_for(True, manifest.dashboard, manifest.template_version),
            ai_docs=True,
        )
    from lazy_lanzy.inspection import inspect_project

    facts = inspect_project(root, effective)
    return plan_docs(root, manifest, facts)


def apply_docs_plan(plan: DocsPlan) -> list[DocPlanEntry]:
    """Write all create/update entries and sync the manifest.

    Conflict and skipped entries are never written. Returns the entries that
    were written.
    """
    written: list[DocPlanEntry] = []
    for entry in plan.entries:
        if entry.status in (STATUS_CREATE, STATUS_UPDATE) and entry.new_text is not None:
            try:
                atomic_write_text(entry.path, entry.new_text)
            except DocsError:
                raise
            written.append(entry)

    if not written:
        # Nothing was created or refreshed (for example, every file is
        # unmanaged); leave the manifest untouched so check keeps reporting
        # the real state.
        return written

    manifest = plan.manifest
    desired_docs = [entry.spec.path for entry in plan.entries]
    if not manifest.ai_docs or sorted(manifest.documentation_files) != sorted(desired_docs):
        updated = manifest.with_documentation(desired_docs, ai_docs=True)
        atomic_write_text(
            plan.root / config.MANIFEST_FILENAME,
            dump_manifest(updated),
        )
    return written
