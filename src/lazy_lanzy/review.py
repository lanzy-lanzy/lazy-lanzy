"""Read-only design guidance. Only package-owned examples become agent instructions."""

import json
import re

from . import audit, config
from .design_catalog import PATTERNS
from .workspace import PAGES, REGISTRY

# Intent -> component, reference pattern, guide, guidance, minimal example.
INTENTS = {
    "metrics": (
        "dashboard.metric_card",
        "overview",
        "CARD_GUIDELINES",
        "Let metric-grid wrap cards. Keep icons above values and pass raw numbers.",
        '<div class="metric-grid"><c-dashboard.metric_card :title="label" :value="amount" format="currency" :currency="currency_code" /></div>',
    ),
    "table": (
        "dashboard.data_table",
        "record_list",
        "TABLE_GUIDELINES",
        "Keep the table in a named, keyboard-scrollable region. Check long rows.",
        '<div role="region" aria-label="{{ title }}" tabindex="0" style="overflow-x:auto"><c-dashboard.data_table :caption="title"><tbody>{% for row in rows %}<tr><th scope="row">{{ row.label }}</th><td>{{ row.value }}</td></tr>{% endfor %}</tbody></c-dashboard.data_table></div>',
    ),
    "crud": (
        "dashboard.data_table",
        "record_list",
        "TABLE_GUIDELINES",
        "Use generated CRUD for permission-aware actions, search and pagination. Preserve queryset scope and export allowlists.",
        "",
    ),
    "filters": (
        "dashboard.filter_bar",
        "record_list",
        "RESPONSIVE_RULES",
        "Wrap complete label and input pairs. Keep existing GET parameters.",
        '<c-dashboard.filter_bar><label>Search<input type="search" name="q"></label></c-dashboard.filter_bar>',
    ),
    "detail": (
        "ui.overlay",
        "record_list",
        "DESIGN_SYSTEM",
        "Use a dialog for brief details. Keep a link to the full record for complex content.",
        '<c-ui.overlay label="Details">{{ summary }}</c-ui.overlay>',
    ),
    "confirm": (
        "ui.overlay",
        "confirmation",
        "DESIGN_SYSTEM",
        "Confirm the exact action with a named dialog, cancel and focus return. Retain POST, CSRF and server checks.",
        "",
    ),
    "form": (
        "ui.field",
        "account",
        "LAYOUT_RULES",
        "Use a full page with a constrained editor for complex forms. Preserve labels and validation errors.",
        '<div class="record-editor">{{ form.as_div }}</div>',
    ),
    "empty": (
        "dashboard.empty_state",
        "overview",
        "DESIGN_SYSTEM",
        "Explain the empty result and offer one permitted next action.",
        "<c-dashboard.empty_state>No matches. Clear filters.</c-dashboard.empty_state>",
    ),
    "controls": (
        "ui.button",
        "shell",
        "DESIGN_SYSTEM",
        "Use a visible action label and test keyboard reachability.",
        "<c-ui.button>Review</c-ui.button>",
    ),
    "workspace": (
        "dashboard.page_header",
        "shell",
        "LAYOUT_RULES",
        "Use the shared shell and page preset. Remove redundant width constraints and respect personal settings.",
        "",
    ),
    "style": (
        "dashboard.panel",
        "overview",
        "ANTI_PATTERNS",
        "Prefer existing tokens and a clear heading. Check decorative layers against the active theme.",
        "",
    ),
}
RULES = {
    "workspace": "page.overflow workspace.header workspace.width workspace.alignment workspace.whitespace static.workspace static.dynamic",
    "metrics": "metric.overlap metric.clipping metric.currency static.metric",
    "table": "table.compression table.scroll",
    "controls": "control.name control.unreachable",
    "filters": "filters.alignment",
    "form": "form.width",
    "style": "static.convention static.asset",
}
CHECKLIST = [
    "Review hierarchy, whitespace, contrast, focus order and reduced motion with a person.",
    "Keep the active labb style. Avoid nested cards, decorative icons, redundant subtitles and invented metrics.",
    "Preserve local edits, permissions, field allowlists and CSRF. Preview the smallest change before editing.",
    "Repeat the same fixture, account, data, theme and viewport matrix. Compare rule IDs and skipped checks before claiming a fix.",
]
# Conditional previews are independent of project text. A measured symptom does
# not establish which stylesheet or template caused it.
PREVIEWS = {
    "metric.clipping": "If a local .metric-value rule fixes width and hides overflow, remove just those declarations. Keep the existing card and formatter.",
    "metric.overlap": "Move only the icon into the card header and retest the longest value.",
    "metric.currency": "Pass the raw amount and currency code to the card instead of adding a separate currency line.",
    "page.overflow": "If the page sets a fixed minimum width, remove it and keep horizontal scrolling local to wide content.",
    "workspace.width": "Check the saved width first. If the page adds a second max-width, remove that wrapper constraint only.",
    "workspace.header": "Place the header and main under the same workspace without changing navigation.",
    "control.name": "Add a visible label to the affected control or an aria-label to the icon button.",
    "table.scroll": "Wrap the existing table in a named focusable region. Keep all rows and action checks.",
    "static.asset": "Compare the named resource to its scaffold version. Restore only missing files after reviewing local changes.",
}

# Subjective source hints never fail a build.
HINTS = {
    "design.decoration": (
        r"gradient\(|shadow-(?:xl|2xl)|rounded-(?:2xl|3xl)|text-[4-9]xl|box-shadow\s*:",
        "Check whether the decoration competes with the content.",
    ),
    "design.color": (
        r"(?:color|background)\s*:\s*#[\da-f]{3,8}\b",
        "Check this literal color in both modes against theme tokens.",
    ),
    "design.width": (
        r"(?:min-)?width\s*:\s*\d{3,}px|w-\[\d+px\]",
        "Check this pixel width at narrow viewports.",
    ),
    "design.grid": (
        r"grid-cols-[4-9]\b|repeat\(\s*[4-9]\s*,",
        "Check long values before fixing the number of columns.",
    ),
    "design.nesting": (
        r"<c-dashboard\.panel\b(?:(?!</c-dashboard\.panel>).)*?<c-dashboard\.panel\b",
        "Check whether a heading can replace the inner panel.",
    ),
}


def catalog(root, kind):
    try:
        path = (root / f"design/{kind}.json").resolve()
        if path.is_relative_to(root):
            data = json.loads(path.read_text(encoding="utf8"))
            if isinstance(data, dict) and isinstance(data.get(kind), dict):
                return data[kind]
    except (OSError, ValueError, RuntimeError, RecursionError):
        pass
    return {}


def available(root, entries, name, path):
    entry = entries.get(name)
    try:
        file = (root / path).resolve()
        return (
            isinstance(entry, dict)
            and entry.get("path") == path
            and file.is_relative_to(root)
            and file.is_file()
        )
    except (OSError, RuntimeError):
        return False


def recommend(root, intents, page=None):
    components, patterns = catalog(root, "components"), catalog(root, "patterns")
    results = []
    for intent in dict.fromkeys(intents):
        name, pattern, guide, advice, snippet = INTENTS[intent]
        component_path = "templates/cotton/" + name.replace(".", "/") + ".html"
        pattern_path = f"templates/{PATTERNS[pattern]}.html"
        missing = []
        if not available(root, components, name, component_path):
            missing.append(name)
        if not available(root, patterns, pattern, pattern_path):
            missing.append(pattern)
        guide_path = f"design/{guide}.md"
        if not (root / guide_path).is_file():
            missing.append(guide_path)
        if intent == "workspace" and not page:
            advice += " Select the intended layout with --page-type before changing a preset."
        if intent == "workspace" and page:
            snippet = REGISTRY["examples"].get(page, "")
        results.append(
            dict(
                intent=intent,
                component=name,
                pattern=pattern,
                component_path=component_path if name not in missing else None,
                pattern_path=pattern_path if pattern not in missing else None,
                guide=guide_path if guide_path not in missing else None,
                advice=advice,
                preview=snippet if not missing else "",
                unavailable=missing,
            )
        )
    return results


def hints(root, template):
    path = (root / template).resolve()
    if (
        not path.is_relative_to(root)
        or path.suffix != ".html"
        or "templates" not in path.relative_to(root).parts
    ):
        raise ValueError
    source = path.read_text(encoding="utf8")
    for rule, (regex, fix) in HINTS.items():
        match = re.search(regex, source, re.I | re.S)
        if match:
            yield audit.record(
                rule,
                "selected template",
                {"line": source.count("\n", 0, match.start()) + 1},
                fix,
                "warning",
            )


def intent_for(rule):
    if rule == "design.width":
        return "workspace"
    if rule == "design.grid":
        return "metrics"
    return next((key for key, rules in RULES.items() if rule in rules.split()), "style")


def review(root, *, template=None, page=None, **options):
    report = audit.run(root, **options)
    if template and report["status"] != "incomplete":
        extra = list(hints(root, template))
        report["findings"].extend(extra)
        report["summary"]["warnings"] += len(extra)
    requested_page = page
    if not page and report["measurements"]:
        observed = report["measurements"][0]["page_type"]
        if observed in PAGES:
            page = observed
    groups = {}
    for index, finding in enumerate(report["findings"]):
        rule = finding["rule_id"]
        if finding["evidence"].get("check", "").startswith("rebuild tokens.css for "):
            finding["evidence"]["check"] = "rebuild tokens.css from the registered tokens"
        intent = None if rule == "static.asset" else intent_for(rule)
        if rule == "static.convention" and "accessible name" in finding["evidence"].get(
            "check", ""
        ):
            intent = "controls"
        key = (rule, finding["severity"], intent)
        group = groups.setdefault(
            key,
            dict(
                rule_id=rule,
                intent=intent,
                manual=finding["severity"] != "error",
                action=finding["fix"],
                change_preview=PREVIEWS.get(rule, finding["fix"]),
                evidence_indices=[],
            ),
        )
        group["evidence_indices"].append(index)
    intents = [item["intent"] for item in groups.values() if item["intent"]]
    if page:
        intents.append("workspace")
    recommendations = recommend(root, intents, page)
    if any(item["unavailable"] for item in recommendations):
        report["skipped"].append(
            dict(
                check="catalog",
                reason="Incomplete component references. Run lazy-lanzy ai validate.",
            )
        )
        if report["ok"]:
            report.update(ok=False, status="incomplete")
    report.update(
        review_version=1,
        page_type=page,
        preset=PAGES.get(page),
        actions=list(groups.values()),
        recommendations=recommendations,
        human_review_required=True,
        checklist=CHECKLIST,
        guides=sorted(p for p in config.METRIC_GUIDES if (root / p).is_file()),
        rerun="lazy-lanzy ui review --json"
        + ("" if report["mode"] == "static" else " --" + report["mode"] + " --url <same-local-url>")
        + (" --storage-state <private-file>" if options.get("storage_state") else "")
        + (" --template <same-template>" if template else "")
        + (" --page-type " + requested_page if requested_page else ""),
    )
    return report


def render(report):
    lines = []
    if "findings" in report:
        lines.append(audit.render(report))
        for item in report["actions"]:
            label = "Review manually" if item["manual"] else "Investigate"
            target = item["intent"] or "project resources"
            lines.append(f"{label} {item['rule_id']} -> {target}")
            if item["change_preview"] != item["action"]:
                lines.append(item["change_preview"])
    if report.get("page_type"):
        lines.append(f"Page {report['page_type']} / {report['preset']}")
    for item in report["recommendations"]:
        lines.append(f"{item['intent']} / {item['component']} / {item['pattern']}")
        lines.append(item["advice"])
        lines.extend(item[key] for key in ("component_path", "pattern_path", "guide") if item[key])
        if item["unavailable"]:
            lines.append(
                "Check missing or mismatched resources with lazy-lanzy ai validate: "
                + ", ".join(item["unavailable"])
            )
        if item["preview"]:
            lines.append("Preview only\n" + item["preview"])
    lines.extend(report.get("checklist", []))
    if "rerun" in report:
        lines.append("Verify from project root with " + report["rerun"])
    return "\n".join(lines)
