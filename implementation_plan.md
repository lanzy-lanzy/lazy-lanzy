# Lazy-Lanzy implementation plan and release roadmap

**Current release** — [v0.7.16 AI-Assisted Design Review and Component Recommendations](CHANGELOG.md). See [adaptive metrics](README.md#adaptive-dashboard-metrics) and [upgrade guidance](docs/upgrades.md).

**Recommended next release** — v0.8.0 API-ready application architecture. Share permission policies between web and optional REST interfaces. Preserve the [design review workflow](docs/design-review.md).

## Product direction

Keep Lazy-Lanzy a general-purpose Django builder. A developer should be able to start with sign-in alone, add a workspace, then expose selected resources to a mobile client without rewriting business rules. An AI agent should be able to discover the same choices, preview changes and verify the result using the CLI.

The v0.7.3–v0.7.7 design notes below record original intentions. Use the [changelog](CHANGELOG.md) for shipped scope and the [README](README.md) for available commands. Everything from v0.8.0 onward is proposed.

## Revised release roadmap

| Target | Outcome | Release gate |
| --- | --- | --- |
| v0.7.3–v0.7.7 · released | Builder, dashboard design, mobile workflows, AI guidance and hardening. | Historical requirements below. |
| v0.7.8 · released | Django command shortcuts. | `uvd` lists the shortcuts and accepts Django commands. |
| v0.7.9 · released | Eight dashboard styles. | Project defaults and personal style selection. |
| v0.7.10 · released | Optional Custom Theme Editor. | Explicit installation, browser-local profiles and live preview. |
| **v0.7.11 · released** | Dashboard usability, safe previews and CLI diagnostics. | Detect broken installations, preserve drafts and pass the release checks below. |
| **v0.7.12 · released** | Reusable theme presets and safe editor updates. | Round-trip a validated preset and update an unchanged v0.7.10 installation without losing local edits or preferences. |
| **v0.7.13 · released** | Adaptive dashboard, reusable metric cards and AI design guardrails. | The five-card stress case passes browser checks and visual review. Generated guidance and the component catalog agree. |
| **v0.7.14 · released** | Adaptive Workspace, page-aware layouts, Appearance controls, advanced tables, forms and filters. | Pass the width and upgrade matrix below. Complete permission-aware workflows by touch and keyboard without losing focus or selections. |
| **v0.7.15** | Automated visual QA and responsive validation. | The audit CLI catches seeded overflow, misaligned headers and incorrect page widths. Report skipped checks and publish reproducible CI evidence. |
| **v0.7.16 · current** | AI-assisted design review and component recommendations. | An agent explains a layout failure, proposes a shared page preset or component and verifies the correction without overwriting local work. |
| **v0.8.0 · next** | API-ready application architecture. | Web-only installs work without DRF. Enabling REST reuses the same application policies and services. |
| **v0.8.1** | API-aware CRUD generation. | Dashboard and API enforce equivalent access. Only permitted fields can be read or written. |
| **v0.8.2** | Composable public sites, dashboards and APIs. | Verify all supported combinations, route ownership, dependencies, migration order and upgrades. |
| **v0.8.3** | Versioned application blueprints. | Reapplying an unchanged blueprint produces an empty diff. Invalid input writes nothing. |
| **v0.8.4** | Safe extensions for existing applications. | Add a feature to a customized app and demonstrate recovery from an interrupted change. |
| **v0.9.0** | Audit history, notifications and file services. | Test redaction, retention, private downloads and delivery after transaction commit. |
| **v0.9.1** | Related data, imports and workflows. | Enforce record visibility across forms, reports, APIs, exports and bulk actions. |
| **v0.9.2** | Deployment readiness. | Deploy a generated project using PostgreSQL and verify health, migrations and restore instructions. |
| **v0.9.3** | Quality and compatibility. | Meet published performance budgets, accessibility checks and upgrade coverage across supported configurations. |
| **v1.0.0** | Stable application builder. | Publish supported versions, stable interfaces, deprecation policy and tested migration paths. |

## v0.7.14 — Adaptive Workspace and Accessible Workflows

### Goal and compatibility

Keep intentional margins while giving dense pages enough room for full amounts, column headings and actions. A centered overview should feel balanced on a laptop and on an ultrawide display. A short form should remain easy to scan on both. Keep the feature generic across applications.

The [v0.7.13 layout rules](src/lazy_lanzy/templates/django_labb/static/css/metrics.css) use 92% of the workspace with a 1120 px Standard cap, a 1480 px Wide cap or no fixed cap for Fluid. The optional [theme editor](src/lazy_lanzy/customizer/theme.js) already saves a per-profile width from 880 to 1600 px in 40 px steps. Preserve these choices and existing page attributes. See the [v0.7.14 examples](docs/workspace.md) and [upgrade instructions](docs/upgrades.md).

### 1. Adaptive Workspace

Measure the usable space **after subtracting the visible sidebar**. A mobile overlay consumes no layout width. Use one shared container for the header, breadcrumbs, page heading, filters and main grid. Center it within the workspace by default. Recompute on rail collapse, sidebar resizing, navigation, viewport changes and zoom. Never apply a second percentage gutter inside an already constrained container.

| Reference viewport | Adaptive dashboard target | Typical metric columns |
| --- | --- | --- |
| 375 px phone | Available width minus 16 px gutters on each side | 1 |
| 768 px tablet | 92% of available workspace | 2 |
| 1366 px laptop | 94% of available workspace | 3–4 |
| 1440 px desktop | 94% of available workspace | 4 |
| 1920 px desktop | Centered, capped at 1440 px | 5 |
| 2560 px desktop | Centered, capped at 1600 px | 5–6 |
| 3440 px and wider | Centered, capped at 1800 px | 5–6 |

Use these as design and test anchors. Interpolate caps between desktop anchors to avoid sudden jumps. At every size, use the smaller of the available width after gutters and the applicable cap. For example, a 1920 px screen with a 240 px rail leaves 1680 px. A 1440 px centered dashboard leaves 120 px on each side inside that workspace. At 1366 px with the same rail, 94% gives approximately 1058 px.

Keep the v0.7.13 metric grid responsible for column count. Measure formatted values and actual parent width, preserve widget spans and drop columns when needed. Never force a target count by clipping digits or squeezing icons. A five-card row can become three above two, then two columns or a single stack. Keep DOM order and keyboard order consistent.

### 2. Page-aware defaults

Put page intent in a shared layout registry and expose it through the dashboard shell. Use a stable page type supplied by the view or template. Avoid matching URL strings or inferring layout from page titles. Apply the same choice on direct loads, Unpoly fragment navigation, back and forward. Opening a dialog must not change the underlying page width.

| Page type | Default | Content behavior |
| --- | --- | --- |
| Dashboard / Overview | Adaptive | Balance metrics, activity and actions using the available grid width. |
| Analytics | Wide | Give charts and legends space. Stack secondary panels on smaller screens. |
| Financial and other dense reports | Extra wide | Prioritize numeric tables. Move alerts below them before compressing figures. |
| CRUD lists | Wide | Align toolbar, table and pagination. Keep row actions reachable. |
| Create and edit forms | Constrained | Limit the inner field group to about 720 px. Stack paired fields when labels or controls no longer fit. |
| Settings | Standard | Keep labels and controls together. Preserve the optional theme preview and save bar. |
| Sign-in and account recovery | Narrow | Center a standalone form of about 440 px without dashboard chrome or signed-in preferences. |
| Detail pages | Standard | Use a dialog for short summaries and a full page for complex records. |

Treat Constrained and Narrow as inner reading widths. A wider shell must not stretch text inputs or authentication forms across the screen. Unknown page types inherit the project default. Keep a single page heading and clear primary action, restrained borders and compact alert rows. Avoid decorative panels that consume usable space.

### 3. Settings → Appearance → Workspace

Offer the following controls in the standard dashboard Appearance settings. Keep the advanced theme editor, preset library and file import opt-in. Use one width preference shared with the editor so two independent controls cannot silently override each other.

| Setting | Choices and behavior |
| --- | --- |
| Workspace width | **Adaptive** follows page defaults. Standard caps at 1120 px, Wide at 1480 px and Extra wide at 1600 px. Fluid follows the available width with gutters. Custom uses a validated pixel cap and shrinks safely on narrower screens. |
| Content alignment | **Centered** or Left aligned. Keep a minimum leading gutter in both modes and align header and content edges. Left alignment applies inside the workspace. |
| Content density | Compact, **Comfortable** or Spacious. Adjust row height, control spacing, panel padding and grid gaps through tokens. Preserve readable text, visible focus and usable touch targets. |

- Default new dashboards to Adaptive, Centered and Comfortable. Show a small live layout preview with the effective width and its source, for example “Wide · Analytics default · 1480 px maximum”. Explain when the current screen limits a wider selection.
- Resolve explicit personal width first, then an explicit page width, then the page-type preset and finally the project default. Choosing Adaptive clears a fixed personal override and resumes page-aware behavior. Resolve alignment and density independently. Always enforce safe gutters and inner reading widths.
- For upgraded applications, retain their legacy default until the owner opts into Adaptive. Preserve existing Wide and Fluid declarations, collapsed sidebar state, custom width profiles, density, saved layouts and named presets. Read existing browser keys without rewriting them on first load. Do not change appearance when merely upgrading the CLI.
- Preview changes immediately. Save changes persists only the intended preferences. Cancel restores the last saved view. Reset workspace restores project defaults without deleting theme presets, widget arrangements or unrelated settings. Respect existing project, account and profile scope. Explain failed saves and keep drafts editable if storage is unavailable.
- Validate stored values, ignore unsupported options safely and keep existing version 1 preset files importable. If portable settings change, version the schema explicitly and test round trips. Do not export account IDs, URLs or application records.

### 4. Tables, forms, filters and accessible workflows

1. Group related filters with visible labels and consistent heights. Align desktop actions with the controls. Wrap complete label/control pairs together and use a mobile filter sheet with Apply, Clear and Cancel. Show active filters and the result count.
2. Right-align numeric columns using tabular figures. Preserve semantic headers, full monetary amounts and important identifiers. Prioritize essential columns and expose secondary information through accessible details. Confine unavoidable horizontal scrolling to a named, keyboard-focusable table region.
3. Preserve query, filters, ordering, pagination, scroll position and still-valid selections after viewing or editing a record. Clear stale selections when the result scope changes. Restore focus to the initiating row or a predictable fallback when the row disappears. Keep validation messages associated with fields and focus the first error.
4. Test the journey from empty Overview to the first permitted record, search, filtered list, detail dialog, edit and return. Cover touch, keyboard, Escape, mobile navigation, focus return, reduced motion and widget ordering without dragging. Ensure sticky bars never cover focused controls.
5. Recheck permissions and record scope on every server action. Test empty, loading, denied, revoked and stale-record states. Keep dedicated export permissions, field allowlists and all-or-nothing bulk confirmation. A layout preference must never expose a restricted control or value.

### 5. AI design guidelines and tooling

- Update generated `AGENTS.md`, `docs/UI_GUIDELINES.md`, `design/LAYOUT_RULES.md`, `RESPONSIVE_RULES.md`, `CARD_GUIDELINES.md`, `TABLE_GUIDELINES.md`, `ANTI_PATTERNS.md` and `VISUAL_QA.md`. Keep preset definitions in the shared registry. Generate the page mapping, examples and component catalog from that source and preserve user-maintained notes.
- Require agents to identify the page purpose, inspect `lazy-lanzy ai context --json`, select the shared preset and justify exceptions. Include working examples for an adaptive dashboard, a wide CRUD list, an extra-wide report and a constrained form. Use the shared grid and Cotton components before adding local CSS.
- Prohibit arbitrary per-page maximum widths, hardcoded sidebar offsets, nested percentage wrappers, fixed KPI counts and hiding overflow to disguise clipping. Preserve intentional whitespace, semantic theme tokens and the labb-inspired hierarchy. Keep domain-specific logic in the application.
- Expose supported page types, width options, precedence, project defaults and relevant guide paths in AI context. Do not infer a browser user's saved settings during static inspection. Extend `ui check` and `ai validate` to catch invalid literal presets, missing references and conflicting declarations. Flag dynamic choices for browser verification.
- Require agents to report tested viewports, effective workspace widths, sidebar states, longest values, screenshots reviewed and skipped checks. Separate measurable failures from human judgments about balance and whitespace. Use existing browser tests in v0.7.14. See the [v0.7.15 audit guide](docs/visual-audit.md).

### 6. Implementation sequence and release gates

1. Capture the v0.7.13 baseline and add failing fixtures for the narrow financial report, an overstretched form, conflicting width preferences and lost filter state. Use synthetic data, including five long currency values, seven table columns, a date filter and an alerts panel.
2. Implement shared width tokens, page metadata and shell alignment. Add Appearance controls and backward-compatible preference handling. Migrate the built-in pages and CRUD generator, then update the AI guides and validators.
3. Measure the reference widths above plus 320 px and 1024 px, both sides of layout transitions, expanded and collapsed rails, custom rail widths, mobile overlays and 200% zoom. Test all eight styles in light and dark, all three densities and both alignments. Exercise saved custom widths with the editor enabled and disabled.
4. Assert header and grid edges agree within one CSS pixel, centered gutters are equal within rounding, no page-level horizontal overflow occurs and no metric overlaps its icon. Verify form caps, usable table scrolling, visible focus, keyboard order, saved preferences after reload and correct resizing after navigation. Review laptop, desktop, ultrawide and mobile screenshots manually.
5. Verify a fresh dashboard and a customized v0.7.13 upgrade. Preserve existing CSS, layouts, editor assets, profiles, preset imports and managed documentation notes. Confirm a second upgrade is empty, conflicts write nothing and non-dashboard starters remain unchanged. Run [repository verification](#repository-verification) and [checks for every release](#checks-for-every-release). Publish screenshots, migration instructions and accessibility results.

## v0.7.13 — Adaptive Dashboard, Smart Components and AI Design Guardrails

### Problem and release boundary

The budget dashboard screenshot shows five narrow cards, currency codes stranded above amounts, icons crowding digits and percentages competing with labels. The table and filter controls are compressed despite unused space around the workspace. Use this as a regression scenario with synthetic data. Keep financial terminology, calculations and currency choices in the consuming application.

The screenshot alone cannot establish whether an agent ignored instructions. The framework currently encourages reuse of [stat_card.html](src/lazy_lanzy/templates/django_labb/templates/cotton/dashboard/stat_card.html), which shares one flex row between the value and icon and hardcodes “vs May”. [Dashboard CSS](src/lazy_lanzy/templates/django_labb/static/css/dashboard.css) caps the workspace at 1120 px and sizes values without measuring their content. The [component library](src/lazy_lanzy/templates/django_labb/templates/core/library.html) demonstrates a short count. [UI checks](src/lazy_lanzy/ui_commands.py) inspect static conventions and cannot establish whether the rendered digits fit.

Ship the shared components, guidance, realistic fixtures and automated browser assertions in v0.7.13. Expand the workflow coverage in v0.7.14 and expose reusable audit commands in v0.7.15. See the [design review guide](docs/design-review.md) for the v0.7.16 workflow.

### 1. Size the dashboard around usable space

- Keep one aligned header and content grid. Offer standard, wide and fluid workspace widths through shared tokens. Use wider space for data-heavy pages while keeping forms and prose readable. Respect the existing content-width override and saved widget spans. Recalculate available space after sidebar collapse, zoom and layout changes.
- Implement a responsive metric grid with CSS Grid, container queries and a minimum track size based on the content. Measure the **available grid width** after rail, gutters and parent panels. Treat the following as starting targets. Drop a column whenever the longest formatted value cannot fit.

| Available grid width | Starting arrangement | Fallback |
| --- | --- | --- |
| Below 480 px | 1 card | Full-width value and wrapping caption |
| 480–767 px | Up to 2 | Stack large values |
| 768–1023 px | Up to 3 | Use two wider tracks |
| 1024–1279 px | Up to 4 | For five long values, test three above two balanced cards |
| 1280 px and above | 5–6 only when content fits | Reduce columns before shrinking text |

- At 1120 px, five equal cards with 16 px gaps have about 211 px each **before** padding. Reproduce that case. Give the value its own row, move optional icons to the heading and omit decorative icons at narrow widths. Keep reading order consistent with DOM order. Avoid forcing five columns, clipping digits or reducing the entire dashboard font.
- Preserve the labb-inspired hierarchy with restrained borders, shared radii, consistent gutters, one primary action and meaningful whitespace. Use shadow sparingly. Avoid nested decorative cards, repeated badges and gratuitous animation. Respect reduced and disabled motion.
- Align labeled filters and actions along a common baseline. Let complete controls wrap together. Give wide tables priority over secondary alerts and stack the alert list below when needed. Use compact rows with text severity and subtle separators. Keep numeric columns right-aligned with tabular figures. Allow horizontal scrolling inside a labeled, keyboard-accessible table region only when necessary.

### 2. Introduce a reusable metric card

Use one Cotton component and one formatting path for overview widgets, custom modules and the component preview. Keep `<c-dashboard.stat_card />` as a compatible wrapper. Preserve existing title, value, icon, change and direction arguments. Display comparison text only when a real period or reference is supplied.

```html
<c-dashboard.metric_card
    title="Net obligations"
    :value="net_obligations"
    format="currency"
    currency="PHP"
    :percentage="utilization_rate"
    caption="of authorized budget"
    icon="receipt"
/>
```

| Concern | Contract |
| --- | --- |
| Value formatting | Support `number`, `currency`, `percentage` and `status`. Use locale-aware decimal formatting, explicit currency and precision. Preserve zeros, negatives and exact monetary values. Define percentages in percentage points, so 50.68 displays as 50.68%. |
| Presentation | Support standard, compact and financial layouts. Keep progress and comparison optional and independent of formatting. Show a clear label, primary value and optional secondary line. Avoid repeating a percentage in the title. |
| Currency | Show `₱7,450,000.00` with `50.68% of authorized budget` below. Keep symbol and amount together. A required currency code uses secondary type. Never abbreviate, round away significant digits or truncate silently. |
| Extreme values | Reflow tracks first, then use bounded type scaling. If a value still cannot fit, provide an explicit, keyboard-accessible full-value view with the exact value available to assistive technology. Never rely on hover alone. |
| States and access | Distinguish zero, unavailable, loading and error. Render only authorized aggregates. Do not include restricted figures in hidden markup, tooltips or accessibility labels. Expose progress and changes in text. Handle missing denominators and values above 100% explicitly. |

### 3. Give AI agents actionable design rules

Update [generated AGENTS.md](src/lazy_lanzy/documentation/AGENTS.md.j2) and [UI guidelines](src/lazy_lanzy/documentation/docs/UI_GUIDELINES.md.j2) to point to the following generated resources. Keep one source for each rule and link from the other guides. Preserve developer-maintained sections when refreshing documentation.

| Generated resource | Required guidance |
| --- | --- |
| `design/DESIGN_SYSTEM.md` and `design/tokens.json` | Semantic color, type, spacing, density, radius, focus and motion choices across all supported styles |
| `design/COMPONENTS.md` and `design/CARD_GUIDELINES.md` | Metric props, valid combinations, realistic examples, long-value fallbacks and migration from legacy cards |
| `design/LAYOUT_RULES.md` and `design/RESPONSIVE_RULES.md` | Workspace sizing, grid constraints, sidebar states, tablet reflow, zoom and mobile controls |
| `design/TABLE_GUIDELINES.md` | Numeric alignment, column priorities, filter labels, scroll boundaries and accessible alternatives |
| `design/ANTI_PATTERNS.md` and `design/VISUAL_QA.md` | Paired failing and corrected examples, fixture sizes, browser checks and manual review criteria |

Require agents to inspect `ai context --json` and the component catalog, reuse a suitable component, exercise maximum-length content and review desktop and mobile screenshots. Include the metric contract and relevant guide paths in AI context. Extend `ai validate` and `ui check` to flag missing references, unsupported static variants and incompatible literal options. Mark dynamic values as requiring runtime verification. Report exactly what was rendered, tested or skipped before declaring UI work complete.

### 4. Automated visual validation

Extend [browser_dashboard.py](tests/browser_dashboard.py) and [generated-project integration tests](tests/test_integration.py) in v0.7.13. Use deterministic fixtures and wait for fonts and layout to settle. Capture screenshots without transitions and exercise motion separately.

1. Render one through six cards. Include `128`, `98.5%`, `₱14,700,000.00`, `₱1,250,000,000.00`, long translations, negative amounts, zero, missing data and restricted roles. Include a five-card page with filters, a seven-column table and alerts. Add a non-financial example to prove reuse.
2. Exercise 320, 360, 768, 1024, 1440 and 1920 px viewports, including a constrained 1120 px workspace on a wide screen. Cover all eight styles, light and dark modes, both densities, expanded and collapsed navigation, 200% zoom and a saved custom theme. Include an editor-disabled control.
3. Assert that visible text fits its region, icon and value rectangles do not intersect, monetary values remain complete, controls remain reachable and the document has no horizontal overflow. Verify the accessible full value, focus visibility, keyboard order, touch behavior and table scroll boundary. Test long labels and values after theme changes and partial navigation.
4. Seed broken fixtures for overlap, clipping, isolated currency codes and page overflow. Require each to fail its corresponding check and pass after correction. Capture the component, viewport, expected and measured bounds, and a screenshot on failure. Keep screenshots local to synthetic fixtures and exclude private application data.
5. Review hierarchy, excessive whitespace, awkward wrapping, visual balance and unnecessary shadows manually. Record the decision for changed baselines. A clean static report alone cannot establish visual quality.

**Release gate.** Run [repository verification](#repository-verification) and [checks for every release](#checks-for-every-release). Test a fresh dashboard and an upgrade from the v0.7.12 CLI with the v0.7.9 scaffold, custom CSS, saved widget layouts and editor presets. Preserve local edits and optional editor behavior. Verify an unchanged second upgrade, legacy card rendering, installed wheel and source archive, and unchanged non-dashboard starters. Publish the corrected five-card screenshots and agent instructions.

### Follow-up deliverables

**v0.7.14 — Adaptive Workspace and Accessible Workflows.** See the [current release plan](#v0714--adaptive-workspace-and-accessible-workflows) for layout, preference, workflow and upgrade requirements.

**v0.7.15 — Visual audit CLI.** Reuse the v0.7.13 browser assertions. Keep static inspection read-only and require explicit browser execution against a local test application. The [audit guide](docs/visual-audit.md) describes local authentication, evidence and exit codes.

```sh
lazy-lanzy ui audit
lazy-lanzy ui audit --browser
lazy-lanzy ui audit --responsive
lazy-lanzy ui audit --browser --responsive --json
```

The base command runs static checks. `--browser` measures the rendered page. `--responsive` runs the browser viewport matrix. `--json` emits stable rule IDs, component references, viewport, severity, evidence, suggested fixes and skipped checks. Fail on confirmed overlap, clipping, broken currency grouping or inaccessible controls. Warn on suspected whitespace, filter alignment and table compression. Distinguish an unavailable browser from a passing audit. Verify plain, narrow-terminal and CI output.

**v0.7.16 — AI-assisted design review.** Use `ai brief`, `ui review` and `ui recommend` to connect audit evidence with project components and generated guidance. The [fixture walkthrough](docs/design-review.md) demonstrates a clipping failure, a minimal change preview and a rerun of the same 23 samples. Human review remains required for visual judgments. The CLI preserves developer changes. Carry the same permission and design contracts into v0.8.0.

## v0.7.11 — Dashboard and Theme Editor Reliability

### Review of v0.7.10

Reviewed commit `a86622a`. Only the missing-script and repeat-install cases below were reproduced in a disposable project during this review. The remaining findings come from reading the implementation and tests.

| Priority | Evidence | Consequence |
| --- | --- | --- |
| P0 | With the editor enabled on Paper, deleting `static/js/custom-theme.js` left [ui check](src/lazy_lanzy/ui_commands.py) reporting success and strict validation passing all 42 checks. The customize dry run correctly proposed restoring one file. | A deployment can pass validation while the hidden editor never opens. |
| P0 | [The editor](src/lazy_lanzy/customizer/theme.js) reconstructs the draft on profile changes and panel replacement. The standard reset click removes the active storage entry immediately. [The custom reset](src/lazy_lanzy/customizer/editor.html) waits for Save. | A style switch, system color change or navigation can discard work. Two similar reset actions have different consequences. |
| P1 | [Settings](src/lazy_lanzy/templates/django_labb/templates/core/settings.html) places the editor below the entire [preset switcher](src/lazy_lanzy/templates/django_labb/templates/cotton/components/theme_switcher.html). Actions follow all expanded controls. | On small screens the preview, active profile and Save action can be several scrolls apart. Preset accent changes can appear ineffective under a custom override. |
| P1 | [Editor CSS](src/lazy_lanzy/customizer/theme.css) exposes independent surface and accent values. The script chooses black or white for specific backgrounds and uses fixed range defaults when a setting is Auto. | A readable button alone cannot guarantee readable links or focus indicators. Slider positions can disagree with the selected style or density. |
| P1 | Repeating `ui customize` reported “Custom themes enabled” again. [Installation](src/lazy_lanzy/theme_editor.py) relies on exact template text and compares assets with no previous version. | Users cannot distinguish a no-op from a change. A future bundled asset update can look identical to a local edit. |

### 1. Make editor state inspectable and repairable

- Implement one read-only inspector for both template hooks, the two partials, CSS and JavaScript. Share it across `ui customize`, `ui check`, strict validation and `ai context --json`. Detect actual files without executing Django or reading browser storage. Report the CLI and scaffold versions separately.
- Distinguish absent, enabled, disabled with retained assets, incomplete and conflicting states. Track locally modified assets separately. A valid disabled project passes. Missing required files, duplicate hooks and one-sided installation fail validation with paths and a suggested command. Never assume a modified asset is broken solely because its bytes differ.
- Add proposed `ui customize --status` and `--json`. Support JSON on status, preview, enable and disable. Return a stable object with state, requested operation, changed paths, conflicts and next steps. Keep JSON free of banners, colors, prompts and absolute user paths. Use exit 0 for successful inspection or no-op, 1 for a blocked operation or broken installation and 2 for invalid arguments.
- Keep the existing explicit command as the only way to install. Show “Already enabled” or “Already disabled” for no changes. Print a short hint after dashboard generation and in generated guidance. Avoid another setup prompt. Leave sign-in, portfolio and REST projects untouched.
- Reuse the staged upgrade transaction. A dry run must list exactly the paths a real run would change. Restore missing managed assets on explicit enable when safe. Stop on ambiguous hooks or edited files and preserve every byte. Before shipping changed assets, recognize pristine v0.7.10 files by a pinned baseline, including CRLF variants. Never require users to delete customized assets to upgrade.

### 2. Make preview, save and reset predictable

- Keep preset preferences immediate and custom edits staged. Label the distinction on screen. Display the effective style, resolved light/dark mode, browser scope and an unsaved indicator. Show which preset values are overridden and offer a per-field “Use theme default”.
- Keep drafts in memory per project, account, style and resolved mode. Restore a draft when returning from another style, system mode or in-app page. Before a full unload warn only when dirty, where supported. Never persist a draft as saved or carry it into another account.
- Save only the active profile. Cancel restores its last saved values. Reset this theme stages removal for that profile and remains reversible until saved. Separate “Restore dashboard defaults” from custom profile deletion and remove the immediate storage deletion. Explain scope before changing anything. Leave other profiles, sidebar permissions and widget layouts intact.
- Keep Save available after a storage failure. Announce the error and keep the draft editable. Handle malformed values safely. Use the actual computed preset values for Auto or display an explicit Auto state without implying a false measurement.

### 3. Improve the dashboard and Appearance workflow

- Reuse the existing typography, thin separators, component tokens and restrained motion. Keep Overview focused on permitted actions and real application data. Keep the sidebar stable during edits. Avoid decorative KPI tiles, extra navigation entries and duplicate theme selectors.
- Desktop: keep one Settings heading, a compact style selector and grouped controls beside a sticky preview of the sidebar, active link, action, field and table row. Reuse real components with neutral labels and no private records. Keep the live dashboard preview. Show a width preview even when navigation is collapsed.
- Mobile: stack the preview and controls, allow the preview to collapse and keep dirty actions visible above the safe area. Reserve space so the action bar never covers the final input, keyboard focus or a dialog. Keep expanded groups and scroll position on save and cancel.
- Support direct hex entry alongside native swatches, visible current values and named restore buttons. Check text, link, focus and selected-state contrast on the effective background. Warn inline and offer an accessible alternative before saving. Target 4.5:1 for normal text and 3:1 for large text and essential non-text controls.
- Keep icons bound to permitted navigation links. Generate icon names and SVG choices from one registry instead of matching two ordered lists. Preserve accessible names when collapsed, indicate the active route without relying on color and keep keyboard focus visible after Unpoly navigation. Respect reduced and disabled motion.

### Acceptance and release order

1. Add failing regression cases first. Test absent, enabled, disabled, missing JavaScript, missing partial, duplicate hook, modified asset, CRLF, unsupported starter and rollback after a write failure. Test repeated runs, paths with spaces, plain output, JSON and narrow Windows terminals.
2. Implement installation checks and baseline handling before changing editor files. Exercise a real v0.7.9 project and an enabled v0.7.10 project with saved preferences. Demonstrate a clean second run and byte-for-byte preservation on conflict. No database migration or automatic opt-in.
3. Extend [browser coverage](tests/browser_dashboard.py) and [integration fixtures](tests/test_integration.py). Today only Grove enables the editor in this suite. Exercise all eight styles in light and dark at 360 and 1440 px, plus tablet, 200% zoom and system-mode transitions on representative styles. Retain an editor-off control. Verify keyboard use, storage failure, reload, back/forward, reset scope, collapsed navigation and permission changes. Capture light, dark and mobile screenshots for manual review.
4. Run [repository verification](#repository-verification), including installed wheel and source archive checks. Confirm `ui check`, strict validation and AI guidance agree with the observed editor state. Update README, changelog, generated guidance and upgrade instructions. Require green CI before tagging.

### Follow-up scope

**v0.7.12 — Presets and updates.** Add named local presets, copy between profiles with a preview, and versioned JSON import/export. Allow only validated design settings and known icon IDs. Exclude executable markup, arbitrary CSS, URLs, user identifiers and application data. Add a diff and rollback for managed editor updates. Keep account sync and organization-wide enforcement out of this release.

## Phase 1 — Historical application experience requirements

### v0.7.3 — Intelligent Application Builder

In v0.7.2, `init demo --component authentication --json` resolves 13 entries including analytics, widgets and personal layouts. The [resolver](src/lazy_lanzy/components.py) maps authentication to a dashboard host. Separate a capability's actual prerequisites from features normally included in a preset.

1. **Create one capability catalog.** Record IDs, labels, compatible starters, required, recommended, optional and conflicting features, packages, generated files, permissions, validators, upgrade instructions and AI guidance. Resolve required dependencies only. Explain each automatic inclusion and how to resolve conflicts. Reject missing, circular and explicitly disabled prerequisites before any writes.
2. **Support minimal generation end to end.** Extract authentication from the dashboard shell, including routes, forms, templates and tests. Omit disabled navigation, queries, assets, packages and documentation. Keep existing installed dashboards intact. Document the change for scripts that implicitly relied on authentication enabling a dashboard and provide an explicit equivalent preset.
3. **Separate wizard choices.** Choose a starter (Django + labb, Portfolio or standalone REST), then a feature preset (Minimal, Standard, Advanced workspace or Custom), features, appearance and review. Keep the existing dashboard content preset separate. Offer Web + API and Public site + dashboard combinations only when supported.
4. **Improve terminal navigation.** Show one searchable list grouped by Core, Dashboard, Data and Developer tools. Mark required items, explain locked choices, show selected counts and expand dependency details on demand. Support arrows, Space, numbers, Enter, Back, Esc, undo and conflict recovery without duplicate menus. Preserve selections across resize and backtracking. Keep plain text, narrow terminal, noninteractive and no-color modes.
5. **Preview changes.** Show the starter, enabled features, automatically selected dependencies, modules, database, design choices, generated files, install steps and conflicts. Use one planner for the wizard, repeatable flags, dry runs and JSON. Keep structured stdout free of prompts and decoration. Preserve existing command names, flags and documented defaults.
6. **Add diagnostics.** `doctor` checks environment and dependencies, `inspect --json` describes the current project and `features` compares installed and available capabilities. Provide stable error codes and actionable fixes. Distinguish unavailable inspection from an empty project.

Gradually split [cli.py](src/lazy_lanzy/cli.py) into thin command handlers, planning, generation and validation modules behind one public entry point. Keep file generation separate from input and rendering. Test the same choices through a Windows terminal, plain input, CI flags and the installed wheel. Cover cancellations, conflicting flags, repeated choices, minimal sign-in and existing v0.7.2 scripts.

### v0.7.4 — Design system and dashboard UX

Preserve Django templates, labb, Cotton, Tailwind, daisyUI, Alpine.js and Unpoly. Keep the familiar compact sidebar and layout editor. Make the primary user task more prominent than dashboard configuration.

| Surface | Intended behavior |
| --- | --- |
| Application shell | Show the project identity once. Use breadcrumbs, a contextual title and one primary action. Give each module a distinct configurable icon, an accessible label, a tooltip and a visible active state. Keep system links at the bottom. Keep development components, health and Django admin out of the main navigation. |
| Navigation | Provide permission-filtered search and a command palette with Ctrl+K or Cmd+K, a visible trigger, keyboard selection and focus return. Preserve collapsed state and use a drawer on mobile. |
| Overview | Prioritize recent permitted records, frequently used modules, shortcuts and meaningful activity. Group Personalize, Role defaults and shared editing in one Customize menu with clear scope and only authorized actions. |
| Analytics | Focus on trends, comparisons, date filters and aggregation. Explain unavailable history. Hide meaningless distributions and charts with insufficient data. Keep useful zero counts when they answer a real question. |
| First use | Offer a dismissible setup checklist and the next permitted action, such as creating the first record. Replace it with real activity as records arrive. Keep configuration hints away from ordinary users. |
| Blank and restricted pages | Preserve deliberately blank layouts and zero report queries. Distinguish an empty collection, no matching results, denied access and an unavailable service. Never reveal hidden module names or counts. |

**Design contract.** Generate CSS variables and reference documentation from a versioned source in `design/`. Define semantic colors for surfaces, text, borders, brand, actions, focus and feedback. Start with 13/14/16/24px label, body, section and title sizes, a 4/8/16/24/32px spacing scale and 6/10/14px control, surface and dialog radii. Validate readability at zoom and in both densities. Keep light, dark and system themes, Minimalist, Glass and Neumorphic styles, accent choice and opaque fallbacks. Preserve saved preferences.

Use whitespace, alignment and typography to group content. Reserve cards for independent surfaces. Avoid nested boxes, decorative gradients, random accents, oversized greetings, repeated icons, fake statistics and invented activity. Use actual module labels and domain-appropriate actions. Review reference screenshots with a human for hierarchy and clarity.

### v0.7.5 — Component library, mobile workflows and motion

Build on existing Cotton components. Document properties, slots, examples, permitted variants, responsive behavior, focus handling and loading, empty, disabled, error and success states. Provide a development-only `ui preview` explorer with copyable examples and a `ui check` command for detectable violations. Verify the explorer is unavailable in production.

- **Layout and navigation** — Shell, page header, section, split view, responsive grid, breadcrumbs, tabs, pagination, sidebar and command palette.
- **Actions and forms** — Buttons, menus, search, autocomplete, select, date input, file upload and inline validation.
- **Feedback and overlays** — Toasts, alerts, save status, delayed skeletons, progress, popovers, dialogs, confirmations, drawers and bottom sheets.
- **Data and workflows** — Tables, record summaries, status badges, timelines, metrics, charts, activity feeds, shortcuts, CRUD, settings, profile and onboarding patterns.

On mobile, keep search and the primary action visible. Move advanced filters, columns and sorting into sheets with active filter counts and a clear action. Offer a record list or horizontally scrollable table as appropriate. Preserve query state, selection across pages and strict bulk confirmation. Use a sticky selection toolbar that does not obscure content. Use dialogs for short details and simple changes, full pages for complex forms and a full-screen editor on small screens. Preserve direct links, browser Back, unsaved changes, Escape, focus return and keyboard alternatives to dragging.

| Interaction | Initial motion budget |
| --- | --- |
| Press, hover and dropdown | 80ms press, 120ms hover, 140ms menu fade |
| Navigation, sidebar and dialog | 150ms content change, 180ms rail and subtle dialog transition |
| Feedback | 180ms toast or save confirmation. Delay skeletons to avoid flashing on fast requests. |
| Drawer and widgets | 220ms drawer, 200ms reorder, immediate resize feedback |

Use CSS, Alpine transitions and Unpoly lifecycle hooks first. Use native Web Animations or View Transitions only as progressive enhancements. Define duration and easing tokens. Prefer opacity and transforms and avoid layout shifts. Offer System, Reduced and Off. Respect OS reduced motion, avoid blocking input and retain state feedback without animation. Test interrupted transitions, repeated partial navigation, focus and screen-reader announcements.

### v0.7.6 — AI-assisted development

Make AI support provider-independent and usable without an external account. Keep `AGENTS.md` as the primary entry point. Have `CLAUDE.md` and `GEMINI.md` reference it. Refresh managed sections only and preserve developer notes.

| Proposed artifact | Purpose |
| --- | --- |
| `design/{tokens,components,patterns,motion,themes}.json` | Supply versioned tokens and discoverable component choices. Derive catalogs from the actual library and validate examples. |
| `docs/DESIGN_SYSTEM.md`, `UI_GUIDELINES.md`, `UX_PATTERNS.md`, `COMPONENT_CATALOG.md` | Show reference pages, hierarchy, supported components, responsive examples and visual review criteria. |
| `docs/ACCESSIBILITY.md`, `MOTION_GUIDELINES.md`, `AI_DEVELOPMENT.md` | Describe keyboard behavior, animation preferences, safe extension workflows and required checks. |
| `ai context --json` | Describe project and generator versions, installed features, modules, routes, permission names, UI components, API exposure, managed files and relevant documentation. |
| `ai validate` | Report stale guidance, invalid references, unsupported components, missing policies and drift between declarations and generated output. |

Derive context from the current manifest, validated project metadata and registries. Separate initial selections from detected state and flag uncertainty. Optional snapshots in `.lazy-lanzy/` are regenerable views. Avoid executing arbitrary project code for passive inspection. Exclude credentials, environment values, database records, uploaded content and tokens. Treat external text as data. Test redaction with synthetic secrets.

**Agent workflow.** Read project guidance, inspect context, find an existing pattern, preview the change, generate the scaffold, implement domain logic, then test permissions, design, accessibility and documentation. Require one clear primary action, existing components and tokens, real data and intentional states. Verify desktop and mobile renders. Explain any added frontend dependency. Keep destructive migration decisions explicit.

**Acceptance exercise.** Add a Documents module with categories, approval state and protected attachments to a customized app. Verify the agent can discover the supported schema, identify unsupported steps, reuse table and modal patterns, preserve existing code and describe remaining manual decisions. Repeat with REST endpoints after v0.8.1.

### v0.7.7 — Security and application hardening

- Centralize action permissions and record visibility. Apply the same scope to navigation, search, counts, widgets, related choices, direct URLs, downloads, bulk operations and exports. Preserve dedicated module export grants and field allowlists. Recheck authorization and record versions at confirmation. Abort the entire operation on stale selections.
- Keep session authentication and CSRF protection for browser writes. Make public signup explicit for internal apps. Add login throttling and monitoring. Protect role, ownership and privilege changes, self-lockout and the last administrator. Keep credentials out of logs, reports and generated guidance.
- Validate production secrets, debug settings, allowed hosts, HTTPS, secure cookies and trusted proxy configuration. Add dependency scanning, update checks and review workflow runtime warnings. Define redaction and sensitive-event requirements ahead of audit history.
- Add `security check`, `security check --production`, `security permissions` and `security report --json`. Separate blocking failures, recommendations and checks that could not run. Describe scope and limitations. Configuration checks cannot certify application security.

Test anonymous, ordinary, privileged and revoked users, including direct requests and cross-user records. Verify no hidden data appears in responses or aggregate counts. Include denied writes, unchanged records after failure and account-specific safeguards.

## Phase 2 — API-ready applications

### v0.8.0 — Shared architecture and optional REST

Default new web applications to shared business services and visibility policies without opening endpoints. Keep existing installations unchanged until an explicit upgrade. Extract shared settings, environment configuration, authentication, security middleware, tests, production defaults and documentation where starters agree.

| Mode | Generated behavior |
| --- | --- |
| Web only | Server-rendered application without REST packages or URLs. |
| API-ready (default) | Web application with explicit service, selector and policy extension points for future clients. No REST dependencies or public API routes. |
| Web + REST | Add Django REST Framework, versioned routes and OpenAPI for explicitly enabled modules. |
| API only | Preserve the standalone headless starter and document its example visibility separately. |

Keep HTML views and forms in the existing module. Put business validation and transactional writes in `services.py`, scoped reads in `selectors.py` and action rules in `policies.py`. Both transports call these functions directly. Avoid internal HTTP requests and duplicated rules. Generate `api/{serializers,views,permissions,urls}.py` only when selected.

Use sessions with CSRF for same-origin browser clients. Offer JWT explicitly for external clients. Document token lifetime, refresh and revocation. Require authentication by default, restrict production schema and documentation access, allowlist CORS origins and set pagination and rate limits. Review the standalone public-read Items example and its owner fields before reuse. Do not inherit public reads, open registration or owner identifiers in business modules.

### v0.8.1 — API-aware CRUD

Add `add api` for infrastructure and `add api projects` for a selected module. Support versioned endpoints under `/api/v1/`, validated search, filtering, ordering, pagination, consistent validation errors and an OpenAPI contract. Keep fields private until listed. Require explicit review of public endpoints.

Proposed module schema fragment:

```json
{
  "name": "projects",
  "permissions": {
    "view": "projects.view_project",
    "create": "projects.add_project",
    "update": "projects.change_project",
    "delete": "projects.delete_project",
    "export": "projects.export_project"
  },
  "api": {
    "enabled": true,
    "public": false,
    "version": "v1",
    "read_fields": ["id", "name", "status", "created_at"],
    "write_fields": ["name", "status"]
  }
}
```

Validate names against the model and permission registry. Assign ownership on the server. Keep read, write, filter, sort and CSV field lists independent. Scope list queries before counting or paginating and enforce action and object checks on detail routes. Generate paired service, HTML and API tests for allowed and denied actions, hidden records, protected fields and schema drift.

### v0.8.2 — Composable starters

Support a public portfolio at `/`, a protected workspace at `/dashboard/` and selected APIs under `/api/v1/`. Preserve the three standalone starters and existing public landing option. Define one owner per URL and namespace. Distinguish public viewing, editing and publishing permissions. Reuse one identity model and compatible settings. Check dependencies, assets, migration order, routes and upgrade conflicts before writing files.

### v0.8.3 — Application blueprints

Support `init --from application.yaml`, `plan --from application.yaml`, `diff` and `apply --from application.yaml` using the same resolver as the wizard. Accept strict versioned JSON or safe YAML data. Reject unknown fields, unsupported versions, unsafe paths, executable tags and conflicting selections. Never run arbitrary commands from a blueprint. Keep secrets outside the file.

Illustrative blueprint:

```yaml
version: 1
project: {name: workspace, database: postgresql}
features: {authentication: true, dashboard: true, roles: true, analytics: false}
dashboard: {preset: blank, style: minimalist, navigation: collapsible, density: comfortable, motion: subtle}
api: {enabled: true, version: v1, authentication: [session, jwt]}
modules:
  - name: projects
    fields:
      - {name: title, type: string, required: true}
      - {name: status, type: choice, choices: [active, archived]}
    api: {enabled: true, public: false, read_fields: [title, status], write_fields: [title, status]}
    export: {fields: [title, status]}
ai: {documentation: true, design_system: true}
```

Verify equivalent wizard, flag and blueprint input produces the same normalized plan. Show file, permission, dependency and migration changes before application. Test round trips, deterministic ordering and idempotence.

### v0.8.4 — Existing application extensions

Introduce `add feature` for supported capabilities. Inspect current state, plan, validate, stage, apply and verify. Recheck file hashes before applying. Preserve custom code, local settings, records and user-maintained docs. An unresolved conflict stops all writes and produces a migration report with suggested resolutions. Roll back failed managed file changes. Isolate database migrations and external installs from file updates, document backup and recovery and require explicit decisions for destructive changes. Test interrupted runs, repeat execution and real applications generated by earlier releases.

## Phase 3 — Production readiness

- **v0.9.0** — Add optional activity history for record, role and export changes from activation onward. Record successful operations after commit with actor, time and redacted details. Define retention and viewer permissions. Separate failed security events from business history. Add notification preferences, retry-safe delivery and reusable private file storage with upload limits and authorized downloads.
- **v0.9.1** — Add relationships, imports, advanced validation and configurable workflow transitions. Verify related choices, links, widgets, counts and exports use the same visibility rules. Preview imports, report row errors and define transaction behavior. Authorize each transition.
- **v0.9.2** — Provide PostgreSQL deployment profiles, optional Docker configuration, environment documentation, production diagnostics, migration and static asset checks, health probes and a tested backup and restore walkthrough.
- **v0.9.3** — Establish measured query and latency budgets, including blank dashboards. Review keyboard access, contrast, zoom, touch, reduced motion and visual regressions. Publish supported combinations and verify customized upgrades from released packages.
- **v1.0.0** — Stabilize CLI flags, exit codes, JSON output, blueprints, manifest and page formats, API versioning and component extension points. Publish a supported-version matrix, deprecation windows, migration guides and installed-package examples.

## Checks for every release

1. Run [repository verification](#repository-verification) and test the installed wheel and source distribution in clean environments. Cover supported Python versions, starters, generated app lint, Django checks, migrations and generated tests.
2. Test relevant Windows and CI terminal flows, interactive and plain modes, narrow widths, automation, preview accuracy, cancel and failure paths. Verify unsupported combinations leave no partial project.
3. For UI changes, capture deterministic empty, populated and restricted fixtures at mobile, tablet, laptop and desktop widths. Fix timestamps, fonts and fixture data and disable animations for screenshot comparison. Exercise transitions separately. Review visual hierarchy manually alongside contrast, keyboard, focus, touch targets and screen-reader feedback.
4. Run the relevant role, record visibility and API parity matrix. Check production settings, dependencies, logs and AI context for accidental disclosure. Validate generated guidance and ensure user notes survive refresh.
5. Upgrade real prior projects with custom code and data. Verify conflict recovery, migration status and a clean second run. Update the changelog, README, compatibility notes, screenshots, AI guidance and migration instructions. Verify the published package against the release artifacts.

## Historical release milestones

| Target | Outcome | Release gate |
| --- | --- | --- |
| **v0.6.5** | Fix template quality and upgrade gaps. Ship blank and standard dashboards on one widget renderer, eight widgets, CLI composition and AI guidance. | A fresh blank page runs zero report queries. An upgraded standard dashboard retains its data, permissions and layout. |
| **v0.6.6** | Add an authorized widget editor with live preview, save and cancel. | The editor and CLI validate and render the same page format. Decide how to store edits in read-only deployments. |
| **v0.6.7** | Add drag-and-drop ordering and resizing with keyboard alternatives. | Layouts survive reloads and remain usable on mobile without a pointer. |
| **v0.6.8** | Add personal layouts, role defaults and reset controls. | Preferences never grant data access. Test permission revocation and isolation between users. |
| **v0.6.9** | Stabilize accessibility, performance and upgrade behavior. | Publish measured query budgets and test upgrades using real earlier releases. |
| **v0.7.0** | Generate configurable CRUD modules with custom fields and matching widget data sources. | Default and custom modules coexist without changes to shared views or templates. |
| **v0.7.1** | Interactive application builder and guided additions. | Verify keyboard navigation, undo, previews and layout access. |
| **v0.7.2** | Select multiple components and resolve dependencies within one starter. | Test keyboard and plain input, conflict recovery, previews, automation, upgrades and installed packages. |

## v0.6.7 dashboard layout controls

Superusers can drag widgets by their grips in the list or live preview and resize them in the preview. One shared order determines reading order. Each widget stores independent mobile, tablet and desktop widths in page format 1. Keyboard users can focus a handle and use arrows, Home and End. Escape cancels a drag. The existing buttons and number inputs remain available on touch devices and small screens.

Verify ordering and widths after save and reload, keyboard focus, cancellation, touch interruption and narrow layouts. Preserve existing JSON on upgrade and keep the editor permission checks and stale-save protection.

## v0.6.6 visual widget editor

Superusers can change shared layouts on Overview, Analytics and custom pages. Live preview renders a draft with the same providers and validation used on saved pages. Cancel leaves storage untouched. Saving detects stale drafts and uses atomic replacement in `config/pages/`. Use a shared writable volume or enable preview only with `DJANGO_WIDGET_READ_ONLY=1`. The editor supports keyboard-accessible reorder buttons and numeric widths.

## v0.6.5 release goal

A developer should be able to start with an empty, signed-in workspace, add one real metric and a recent-records list, then rearrange them without editing shared Python, HTML or JavaScript. The standard dashboard should demonstrate the same system. Every page content block is a widget. Navigation, authentication, access checks, themes and the page heading remain shared infrastructure.

### 1. Fix the v0.6.4 issues first

The [published v0.6.4 package](https://pypi.org/project/lazy-lanzy/0.6.4/) passed 71 strict checks and 64 generated Django tests across the Labb dashboard, Portfolio and REST API in the baseline review. The following gaps survived those checks.

| Finding | Required change and verification |
| --- | --- |
| REST API guidance contradicts the generated application | Split [documentation templates](src/lazy_lanzy/documentation) into shared sections and template-specific content. Correct `AGENTS.md`, README, architecture, security, development and deployment guides. Verify JWT, DRF, CORS and real routes. Reject references to absent labb builds, placeholder accounts and claims that the API has no endpoints. Check Portfolio models, pages and seeding the same way. |
| v0.6.3 is recognized by validation but rejected by `upgrade --check` | Use one compatibility policy in [config](src/lazy_lanzy/config.py), [registry](src/lazy_lanzy/registry.py), [validation](src/lazy_lanzy/validator.py) and [upgrade planning](src/lazy_lanzy/upgrade.py). Track generator, template and page format versions independently. Distinguish stale managed docs from required source changes. Test an actual v0.6.3 project before and after refreshing docs. |
| Fresh projects fail Ruff | Fix six long lines in Portfolio’s `seed_portfolio.py` and `views.py` and the unused `Client` import in the API’s `tests/test_settings.py`. Run Ruff inside every generated project in [CI](.github/workflows/ci.yml). Keep the existing rules. |
| PyPI metadata and README disagree about available templates | Update [package metadata](pyproject.toml) and [README](README.md) to describe all three starters, correct the limitations and directory tree, and use “production-oriented” while the package is Alpha. Lead with installation, a template comparison and actual screenshots of the CLI, dashboard, blank workspace, Portfolio and API docs. Check absolute public image links on PyPI. Move historical upgrade detail to linked guides. |

### 2. Offer a blank starting point

Keep `django-labb` as the template and make page content a separate choice from theme and density. Preserve clean initialization by default and standard content for existing `--dashboard` users. Offer Standard and Blank in interactive dashboard setup. Reject incompatible preset flags before writing files, including on Portfolio and REST API projects.

| Starting point | Behavior |
| --- | --- |
| `lazy-lanzy init site --yes` | Existing clean starter without dashboard or widget files. |
| `lazy-lanzy init office --dashboard --yes` | Standard dashboard composed from widgets. Explicit `--preset standard` produces the same result. |
| `lazy-lanzy init studio --dashboard --preset blank --yes` | Shared labb shell with an empty Overview, no sample records, cards, charts or preconfigured reports. |

Blank keeps login, roles, Users, Settings, themes, navigation, modal CRUD and the optional public landing page. Preserve the named Analytics route and its permission guard. Start its page empty too. Adding a module makes its authorized navigation available without populating a blank page.

Show an authorized administrator a short CLI setup hint. Show ordinary users a neutral welcome without configuration details. Distinguish an empty page from a configured page where every widget is hidden. Avoid exposing hidden titles, counts or module names. Defer the browser editor and its Add widget button to v0.6.6.

### 3. Build one widget renderer for both presets

- Store ordered page definitions under `config/pages/`. Generate `overview.json` and `analytics.json` from the chosen preset once. Treat subsequent edits as project-owned. Preserve the manifest’s existing options and record the preset and format version.
- In the generated `apps/widgets/` package, register each widget’s stable type, allowed options, Cotton template, access checks and data provider. Keep custom providers in trusted project Python. Use shared definitions for CLI validation, runtime validation, the catalog and packaged JSON schemas.
- Extract [report queries](src/lazy_lanzy/templates/django_labb/apps/core/reports.py) into reusable providers. Replace the fixed [report markup](src/lazy_lanzy/templates/django_labb/templates/core/report.html) with ordered Cotton widgets. Update [dashboard views](src/lazy_lanzy/templates/django_labb/apps/core/views.py) to resolve the page and check access before requesting data.
- Use a responsive 12-column grid with source order as keyboard and reading order. Accept an integer span from 1 to 12 or separate mobile, tablet and desktop spans. Default mobile widgets to full width. Reuse existing labb styles, appearance controls, Alpine and Unpoly. Keep page content usable without JavaScript.
- Render a safe, local fallback for a failed provider so other widgets remain usable. Log the page and widget ID for diagnostics. Keep restricted widgets absent. Never substitute fabricated metrics or expose exception text.

| Initial widget | Purpose and acceptance example |
| --- | --- |
| `heading` | Add a section heading below the single page heading. |
| `text` | Show escaped plain text for instructions or a welcome message. |
| `stat-card` | Count records visible to the signed-in user. |
| `stat-group` | Group permitted metrics and show active counts only where supported. |
| `bar-chart` | Render creation trends or module distribution with accessible values. Label trends as current records by creation date. |
| `data-table` | Reuse permission-aware tables for module comparisons or records. Isolate filter, selection, form and pagination state when two tables share a page. |
| `recent-records` | Show bounded, permitted records with working detail links and empty states. |
| `quick-actions` | Resolve named routes and show only authorized actions, including create dialogs. |

### 4. Define the developer and AI workflow

Blank `config/pages/overview.json`

```json
{
  "version": 1,
  "title": "Workspace overview",
  "layout": {"type": "grid", "columns": 12, "gap": 16},
  "widgets": []
}
```

PowerShell walkthrough using the existing CRUD generator

```powershell
lazy-lanzy init studio --dashboard --preset blank --yes
Set-Location studio
lazy-lanzy add crud projects
uv sync
uv run python manage.py migrate
lazy-lanzy widgets
lazy-lanzy add widget stat-card --page overview --module projects --title "Total projects" --span 4 --dry-run
lazy-lanzy add widget stat-card --page overview --module projects --title "Total projects" --span 4
lazy-lanzy add widget recent-records --page overview --module projects --title "Recent projects" --span 8
lazy-lanzy docs
lazy-lanzy check --strict
```

Expected page after the two additions

```json
{
  "version": 1,
  "title": "Workspace overview",
  "layout": {"type": "grid", "columns": 12, "gap": 16},
  "widgets": [
    {
      "id": "total-projects",
      "type": "stat-card",
      "title": "Total projects",
      "span": 4,
      "source": {"module": "projects", "operation": "count"}
    },
    {
      "id": "recent-projects",
      "type": "recent-records",
      "title": "Recent projects",
      "span": 8,
      "source": {"module": "projects", "limit": 5}
    }
  ]
}
```

Support `widgets --json` for discovery, interactive `add widget` for guided setup and `add page reports --blank` for a new protected page. Derive stable IDs from titles on creation, allow explicit IDs and reject collisions. Preview the page, permissions and changed files. Keep existing output options, exit codes, cancellation and noninteractive behavior. Apply validated changes atomically.

Generate `docs/WIDGET_GUIDE.md` with a catalog, provider examples, permission rules, responsive settings and test instructions. Link it from `AGENTS.md` only when enabled. Explain how to add a widget to an existing page without regenerating the app. Preserve developer notes, `--no-docs` and `--no-tests`. Two consecutive documentation refreshes must produce identical files.

### 5. Enforce access, validation and performance

- Check page permissions first. Reuse [shared record visibility](src/lazy_lanzy/templates/django_labb/apps/core/tables.py) for every metric, chart, record and link. Require View plus each action grant. Keep CSV restricted to the module’s Export permission and approved field list. Recheck on the server even for direct requests.
- Allow only registered types, sources, fields, operations, bounded limits and named routes. Reject arbitrary imports, executable expressions, SQL, JavaScript and template paths. Validate duplicate JSON keys and IDs, invalid spans, unsupported versions, missing providers and unknown field or permission references. Report the page, widget and offending property in `check --strict` without executing project code.
- Resolve only visible widgets. Share equivalent queries within the request, scoped to the user and filters. Empty and unauthorized pages must issue zero widget data queries. Measure duplicate metrics and recent-record limits with query-count tests.

### 6. Upgrade and release checks for v0.6.5

1. Bundle a verified v0.6.4 baseline and reuse verified identical files where applicable. Test real v0.6.3 and v0.6.4 fixtures, plus supported older paths. For untouched dashboard projects, preserve standard content. Require explicit opt-in for blank content. Leave unrelated templates and custom pages intact.
2. Exercise `upgrade --check`, `--diff`, `--guide` and `--apply`. Flag customized reports, existing page definitions and package-name collisions. A conflict must block all writes. Simulate a failed final manifest write, compare the restored snapshot and confirm a second successful preview has no pending changes. Keep database changes separate.
3. Compare the standard widget dashboard against v0.6.4 using the same records and roles. Verify totals, filters, date ranges, module links, mobile layouts and Analytics access in both routing modes. Test zero records, denied access, revoked grants and one failed provider. Verify two tables on one page cannot share selection or submit each other’s actions.
4. Extend [integration tests](tests/test_integration.py), [packaging tests](tests/test_packaging.py) and [template tests](tests/test_templates_v064.py). Generate clean, standard, blank, Portfolio and API projects from installed distributions. Run strict validation, documentation refresh, Django checks, migration drift checks, migrations, pytest and Ruff inside each. Exercise Portfolio seeding twice and API authentication and owner isolation.
5. Test the three dashboard themes at 320, 360 and 1280 pixels in light and dark mode. Check keyboard order, contrast, blocked storage, JavaScript-disabled use and Unpoly updates. Run the [repository verification commands](#repository-verification) and verify a fresh PyPI install using the blank-to-two-widget walkthrough after publication.

## Recent releases

### v0.6.4 multi-template expansion

Added two new selectable templates alongside `django-labb`: `django-portfolio` (database-backed editorial portfolio with Alpine.js + Unpoly + `seed_portfolio`) and `django-rest-api` (DRF + OpenAPI 3 / Swagger / ReDoc + SimpleJWT + owner-scoped CRUD), backed by template-aware generation, validation, and AI documentation.

### v0.6.3 modern CLI experience

Refactored the CLI presentation layer under `src/lazy_lanzy/ui/` with semantic colors, Unicode/ASCII-safe status glyphs, a welcome screen, arrow-key interactive prompts, real-time task progress, grouped project health checks, highlighted diffs, global output flags (`--quiet`, `--verbose`, `--debug`, `--no-color`, `--plain`), and backward compatibility for `0.6.1`/`0.6.2` projects.

### v0.6.1–v0.6.2 dashboard refinements

Keep the icon-only desktop toggle on the sidebar divider. Pin Users and Settings below the workspace, keep admin in the staff account menu and preserve direct access to Health and the development gallery. Use Unpoly dialogs for short record details and common writes. Retain full pages for long details and JavaScript-disabled browsers. See the [release notes](CHANGELOG.md) for upgrade coverage.

## v0.7.0 design rationale

Let developers describe a record once and generate a working Django module around it. A developer building a ticket tracker should be able to choose a subject, priority and due date and immediately get a matching form, table, detail page, migration, permissions and tests.

Today [the generated model](src/lazy_lanzy/templates/crud/models.j2) and [form](src/lazy_lanzy/templates/crud/forms.j2) start with `name`, `description` and `active`. [Shared tables](src/lazy_lanzy/templates/django_labb/apps/core/tables.py) also rely on those names for searching, sorting and bulk actions. Changing a model alone can break the list. Removing this dependency would make the existing dashboard useful across more applications and give coding assistants a smaller, reviewable change to propose.

**Release goal** — Generate two working modules with different fields in the same dashboard, without editing shared Python, HTML or JavaScript. Keep the existing one-command starter and preserve developer ownership of generated code.

## v0.7.0 developer workflow

Run the existing initialization command and enter the generated project.

```powershell
lazy-lanzy init team-workspace --dashboard --yes
Set-Location team-workspace
```

Save this input as `tickets.json`. The filenames and field names are examples. No ticket-specific behavior belongs in the generator.

```json
{
  "version": 1,
  "model": "Ticket",
  "display": "subject",
  "fields": {
    "subject": {"type": "string", "max_length": 160},
    "priority": {"type": "choice", "choices": ["low", "normal", "high"], "default": "normal"},
    "due_date": {"type": "date", "required": false},
    "notes": {"type": "text", "required": false}
  },
  "table": {
    "columns": ["subject", "priority", "due_date"],
    "search": ["subject"],
    "filters": ["priority", "due_date"],
    "sort": ["due_date", "subject"]
  },
  "export_fields": ["subject", "priority"]
}
```

Use the `--schema` option to preview and generate the module. Only the two lines with that option require v0.7.0.

```powershell
lazy-lanzy add crud tickets --schema tickets.json --dry-run
lazy-lanzy add crud tickets --schema tickets.json
lazy-lanzy add crud projects
lazy-lanzy docs
lazy-lanzy check --strict
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py migrate --plan
uv run python manage.py migrate
uv run pytest
```

**Expected result** — Tickets shows Subject, Priority and Due date. Search uses Subject. Priority has a choice filter and Due date has a range filter. Notes appears on the form and detail page. CSV offers only Subject and Priority to a user with both View and Export. Projects retains the standard fields and active-state actions. Both modules contribute to permitted dashboard totals.

## v0.7.0 implementation sequence

### 1. Define and validate the module format

- Add an optional `--schema PATH` to [the CLI](src/lazy_lanzy/cli.py). Keep `add crud projects` and `--model` working. Reject conflicting model names with an actionable error before writing files.
- Start with string, text, integer, decimal, boolean, date and single-choice fields. Specify required and optional values, defaults, length limits, decimal precision and choice validation. Keep primary keys and timestamps generator-managed.
- Require a display field. Allow an optional `active_field` pointing to a boolean. No mapping means no activation controls. Default new schema exports to an empty allowlist. Keep the existing default module policy for the command without a schema.
- Reject duplicate keys, unknown versions, reserved Django names, invalid identifiers, incompatible defaults, unsupported lookups and references to absent fields. Report the file, field path and correction. Treat all input as data and escape labels and choices in generated code and HTML.
- Show proposed files, permissions, migration operations, searchable fields and CSV columns in the dry run. Failed validation and previews leave the project byte-for-byte unchanged.

### 2. Generate editable Django code

- In [crud.py](src/lazy_lanzy/crud.py), normalize the existing defaults and custom input into one validated representation. Render [CRUD templates](src/lazy_lanzy/templates/crud) from that representation, including model, migration, admin, form, detail, views, display label and realistic test fixtures.
- Generate a small module-local Python configuration for the shared table and reporting code. Keep `config/crud.json` compatible with the existing module-to-model mapping. The app must run after the original JSON input is removed.
- Treat generation as a one-time operation. Record the format version and original generation metadata in the manifest for upgrades. Refuse to overwrite an existing app. Subsequent changes belong in Django code and new migrations. Never rewrite an applied migration.
- Keep installation atomic across the app, tests, registry and manifest. Simulate failure on the final write and verify restoration of every original file.

### 3. Reuse the dashboard and enforce permissions

- Extend [tables.py](src/lazy_lanzy/templates/django_labb/apps/core/tables.py), [the shared table](src/lazy_lanzy/templates/django_labb/templates/core/table.html) and [reports.py](src/lazy_lanzy/templates/django_labb/apps/core/reports.py) to consume declared fields. Keep the labb-inspired layout, all three styles, mobile cards, keyboard controls, drawers and full-page fallbacks.
- Apply only approved search, sort and filter fields on the server. Add a primary-key tie-breaker for stable pagination. Preserve query state across edits. Reset selection on filter changes and isolate stored column preferences by module and configuration version.
- Keep the shared visibility check on lists, details, writes, reports and exports. Require View plus the specific action permission. Enforce the export allowlist independently of visible columns. Reject forged fields and unsupported status actions on the server.
- Preserve signed selections and all-or-nothing confirmation. Retain Users as a separate account configuration with existing protected-account rules, individual role changes and no CSV or bulk deletion.
- Count accessible records and creation dates across modules. Show active and inactive counts only where mapped. Explain coverage when aggregating mixed modules. Keep current-record creation trends distinct from event history.

### 4. Upgrade existing projects safely

- Extend [upgrade.py](src/lazy_lanzy/upgrade.py) with a verified reference for the latest supported v0.6.x dashboard. Support preview, diff, local guide and explicit apply. Preserve a tested path from v0.5.0 through the v0.6.0 baseline. Document any required intermediate installation.
- Adapt existing default modules without requiring schema files or changing their data. Flag custom models, forms, table code and divergent migrations for review. Include the reason, affected files and verification steps in the guide.
- Block the entire upgrade on unresolved conflicts. Recheck originals before writing, update the manifest last and restore earlier writes on failure. Keep database migrations separate. Verify an immediate second preview reports zero pending changes.

### 5. Make each feature usable by coding assistants

- Update [generated guidance](src/lazy_lanzy/documentation) alongside each feature. Use `AGENTS.md` as a short index to a module guide with actual field names, permission names, extension points, examples and validation commands. Describe the live project after developer edits and flag anything inspection cannot establish.
- Include a worked request such as “Add an optional follow-up date to Tickets, make it filterable and leave it out of CSV.” Show separate steps for a new module and an existing module. For the latter, edit the model, form and table configuration, create a new migration and test the export boundary.
- Keep guidance local and optional. Preserve managed document boundaries, developer notes, `--no-docs` and `--no-tests`. Verify two consecutive documentation refreshes produce identical output.

## v0.7.0 acceptance and release checks

| Scenario | Required evidence |
| --- | --- |
| Default and custom modules coexist | Generate Projects and Tickets together. Create, edit, search, filter, sort, paginate and delete records. Test optional dates, invalid choices and stable ordering. Verify both URL modes. |
| Actions match the model | Tickets has no status action or fictitious active count. A second schema mapping a boolean with a different name supports activation. Direct unsupported POSTs change nothing. |
| Export access is explicit | Test View only, Export only, both and neither. Try page, filtered and selected CSV. Reject a requested Due date despite its visible column. Adding a field never grants export access. |
| Bulk changes stay consistent | Select across pages, change one selected record and add a new match. Confirmation changes zero rows. Repeat after revoking a grant and verify the review screen hides inaccessible data. |
| Invalid input is harmless | Submit invalid names, duplicate keys, unsupported types, bad defaults and conflicting paths. Compare complete project snapshots before and after. |
| Upgrades preserve work | Upgrade a v0.6.x widget dashboard with existing records, custom code and developer notes. Exercise conflicts, rollback, migration planning and repeated preview. Verify the older upgrade path. |
| Dashboard remains usable | Run browser checks at 320, 360 and 1280 pixels across Minimalist, Glass and Neumorphic. Cover keyboard focus, dark mode, no JavaScript and blocked browser storage. Compare list query counts at 10 and 100 rows to detect per-row queries. |
| Release artifacts work | Install the wheel and source distribution in fresh environments. Generate clean, default, custom and documentation-disabled projects. Verify strict checks, Django checks, migrations, generated tests and packaged examples. |

## Repository verification

Run the repository checks from the root with Chrome and the integration dependencies available.

```powershell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
$env:LAZY_LANZY_INTEGRATION = "1"
$env:LAZY_LANZY_BROWSER = "1"
$env:PLAYWRIGHT_CHANNEL = "chrome"
$env:LAZY_LANZY_PACKAGING = "1"
uv run pytest
uv build
```

Before tagging, confirm CI passes on supported Python versions, publish migration instructions and review the changelog against the installed CLI. After publishing, install the exact PyPI version in a fresh environment and repeat the walkthrough for the release being verified.

---

## Historical dashboard plan

The sections below preserve the original design and test notes. Their routes, public access assumptions and sample data describe earlier releases. Use the [current README](README.md) and [changelog](CHANGELOG.md) for shipped behavior.

| Release | Focus | Original scope |
| --- | --- | --- |
| **v0.2.0** | Dashboard foundation | Opt-in CLI, separate public and dashboard layouts, configurable navigation, responsive sidebar, reusable Cotton components, Minimalist and Glass styles, light/dark/system modes, local assets, validation and generated documentation. |
| **v0.2.1** | Appearance and component previews | Bento grid layout, experimental Neumorphic style, brand and accent colors, comfortable/compact density, reset to defaults and a development-only component showcase. |
| **v0.3.0** | Authentication | Login, logout, registration, password reset, user menu, authentication layout and protected dashboard views. Provide a migration path for projects that want a public landing page at `/` and dashboard at `/dashboard/`. |
| **v0.4.0** | Authorization | Roles, Django permissions, server-side access checks, permission-aware navigation and user management. Test direct URL access as well as menu visibility. |
| **v0.5.0** | Application scaffolding | CRUD generation with forms, tables, filtering, pagination and navigation registration. Preserve developer edits when adding modules. |
| **v0.6.0** | Application data and shared tables | Permission-aware reports, cross-page selection, bulk actions, CSV export and guided upgrades from v0.5.0. |

## v0.2.0 user experience

### Initialization

```powershell
# Existing clean starter
uv run lazy-lanzy init my-app --yes

# Dashboard with Minimalist styling and system color mode
uv run lazy-lanzy init inventory-system --dashboard --yes

# Selecting a style also enables the dashboard
uv run lazy-lanzy init sales-portal --dashboard-theme glass --yes
```

| Input | Expected behavior |
| --- | --- |
| Interactive initialization without dashboard flags | Ask “Include a sidebar dashboard? [y/N]”. Prompt for a style only when enabled and no style was supplied. |
| `--yes` without dashboard flags or explicit `--no-dashboard` | Generate the existing clean starter. |
| `--dashboard` | Offer `minimalist` and `glass` interactively. Use `minimalist` by default. |
| `--dashboard-theme <style>` | Enable the dashboard, normalize case and validate the style. Skip both dashboard prompts. |
| `--no-dashboard --dashboard-theme glass` or an unsupported style | Raise `UsageError` with exit code 2 and an actionable hint before creating files. |

Show the resolved layout, initial style and live switcher in the generation summary. Include the switcher in every dashboard project. Keep personal appearance choices in the browser so initialization stays short.

### Pages and navigation

| Path | Django URL name | Behavior |
| --- | --- | --- |
| `/` | `core:home` | Dashboard overview with a starter checklist, project facts and examples of reusable cards. Clean projects retain their current home page. |
| `/analytics/` | `core:analytics` | Dashboard-only example with a CSS bar chart, accessible data table and clearly labeled sample data. |
| `/settings/` | `core:settings` | Dashboard-only appearance preferences, style previews, color mode and sidebar controls. |
| `/health/` | `core:health` | Existing JSON endpoint. Use a regular link outside partial navigation. |
| `/admin/` | `admin:index` | Existing Django admin with its own access controls and full-page navigation. |

The v0.2.0 dashboard pages are public examples. Keep sensitive settings and environment details out of them. Show verified project facts or explicitly labeled examples. Avoid hard-coded uptime, online status and version badges.

## Implementation steps

### 1. Resolve options and preserve existing projects

- In [config.py](src/lazy_lanzy/config.py), extend `InitOptions` with `dashboard: bool = False` and `dashboard_theme: str = "minimalist"`. Define `DEFAULT_DASHBOARD`, `DEFAULT_DASHBOARD_THEME`, `SUPPORTED_DASHBOARD_THEMES = ("minimalist", "glass")` and `validate_dashboard_theme()`.
- In [cli.py](src/lazy_lanzy/cli.py), implement the flag and prompt rules above in `_run_init()`. Preserve the distinction between omitted and explicitly disabled flags. Update `_print_generation_plan()` and help text.
- In [inspection.py](src/lazy_lanzy/inspection.py), carry the resolved options through `Manifest`, `ProjectFacts`, `build_manifest()`, serialization and parsing. Read missing keys in v0.1.x manifests as disabled and Minimalist. Ignore the style when the dashboard is disabled. Track the files for the selected layout.
- In [generator.py](src/lazy_lanzy/generator.py), pass the options through `scaffold_context()`, `_included_template_files()`, `expected_scaffold_files()` and `_write_documentation()`. Use one shared list of dashboard-only paths for generation, inspection and validation. Preserve the existing tests and AI documentation switches.
- In [validator.py](src/lazy_lanzy/validator.py), update `_check_manifest()`, `_check_files()` and `_check_templates()`. Validate the selected layout, required components, stylesheet and script references. Report missing files by path. Keep clean and legacy projects valid without dashboard files.

### 2. Separate the layouts and centralize navigation

All scaffold paths below are relative to [the django-labb template](src/lazy_lanzy/templates/django_labb).

```text
apps/core/
    navigation.py
    urls.py
    views.py
templates/
    base.html
    layouts/
        public.html
        dashboard.html
    core/
        home.html
        analytics.html
        settings.html
    cotton/
        components/
            site_header.html
            site_footer.html
            dashboard_sidebar.html
            dashboard_topbar.html
            theme_switcher.html
            breadcrumbs.html
        dashboard/
            page_header.html
            stat_card.html
            panel.html
            data_table.html
            empty_state.html
            loading_state.html
            filter_bar.html
static/
    css/dashboard.css
    js/theme-init.js
    js/dashboard.js
    vendor/
```

- Keep the clean starter's existing base, home, header and footer intact. Exclude dashboard-only assets, layouts, navigation and example pages from clean projects.
- For dashboard projects, let `base.html` own shared HTML, labb dependencies, page title and extension blocks. Let `layouts/public.html` reuse the existing header and footer. **Retain both components in dashboard projects** so the public layout works without adding a public route.
- Let `layouts/dashboard.html` own the sidebar, topbar, breadcrumbs and `<main id="dashboard-main">`. Dashboard pages extend this layout. Add the authentication layout when authentication ships.
- Conditionally register Analytics and Settings in `apps/core/urls.py` and implement their views in `apps/core/views.py`. Preserve the existing home and health URL names.

Define navigation once in `apps/core/navigation.py`. For example,

```python
SIDEBAR_NAVIGATION = [
    {
        "label": "Main",
        "items": [
            {"label": "Overview", "icon": "home", "url_name": "core:home"},
            {"label": "Analytics", "icon": "chart", "url_name": "core:analytics"},
            {"label": "Settings", "icon": "settings", "url_name": "core:settings"},
        ],
    },
    {
        "label": "System",
        "items": [
            {"label": "Health", "icon": "pulse", "url_name": "core:health", "full_page": True},
            {"label": "Django Admin", "icon": "lock", "url_name": "admin:index", "full_page": True},
        ],
    },
]
```

Expose the groups to dashboard views through a shared context helper. Resolve named URLs with Django, derive the current item from `request.resolver_match.view_name` and map icon names to local SVGs. Adding a page should require no sidebar markup edits. Keep future permission checks on the server.

### 3. Build reusable, theme-aware Cotton components

Use labb primitives where available. Give each project component a small, documented interface and let it inherit appearance through CSS variables. Keep application queries and sample values in the view or page template.

| Component | Responsibility |
| --- | --- |
| `page_header`, `breadcrumbs` | Title, description, navigation trail and optional actions. |
| `stat_card`, `panel` | Labeled values, optional icons and reusable content slots. |
| `data_table`, `filter_bar` | Semantic table structure, captions, column headings and ordinary GET form controls. |
| `empty_state`, `loading_state` | Accessible feedback for empty results and pending navigation. |

Example usage in a downstream project

```html
<c-dashboard.page_header title="Inventory" description="Manage products and stock levels." />
<c-dashboard.stat_card title="Total products" value="{{ total_products }}" />
```

Exercise these components in the example pages and test their rendered HTML. Keep the examples replaceable without changing the shell.

### 4. Implement appearance and asset delivery

Keep visual style, color mode and grid layout independent. The CLI flag `--dashboard-theme` selects the initial visual style. A user’s browser preferences must never change the project manifest.

| Setting | Values in v0.2.0 | Storage and rendering |
| --- | --- | --- |
| Visual style | `minimalist` (default), `glass` | Store `ll_dashboard_style` and set `data-dashboard-style` on the root element. |
| Color mode | `system` (default), `light`, `dark` | Store `ll_color_mode` and resolve it to a light or dark daisyUI `data-theme`. Follow OS changes while in system mode. |
| Desktop sidebar | Expanded (default), collapsed | Store `ll_sidebar_collapsed`. Keep mobile drawer state transient. |

1. Inspect the rendered output of `{% labb_theme %}` and `<c-lb.m.dependencies />` before adding scripts. Reuse existing dependencies where compatible and establish one owner for theme initialization. Check for duplicate Alpine.js or Unpoly instances.
2. Ship any additional JavaScript and Unpoly CSS locally under `static/vendor/` with exact versions, license notices and update instructions. Include assets in the wheel and source distribution. Avoid runtime CDN requests.
3. Render the CLI-selected style in the HTML. Load a small local `theme-init.js` in the head before dashboard CSS to apply validated preferences before first paint. Handle blocked storage and invalid values gracefully. Static files are copied raw, so read defaults from HTML attributes.
4. In `dashboard.css`, define shared variables for surfaces, text, borders, spacing, shadows and focus rings. Minimalist uses flat surfaces and crisp borders. Glass uses translucent surfaces over a gradient with an opaque fallback. Check contrast in both color modes.
5. Rebuild and ship the required Tailwind utilities. Verify the packaged CSS covers every new template before the user runs npm. Keep the clean starter free of dashboard-specific scripts and stylesheets. Verify `uv run labb build` preserves the dashboard styling.

### 5. Make navigation and preferences work together

- In `dashboard.js`, use a shared Alpine component for the sidebar, topbar switcher and Settings controls. Keep both sets of controls synchronized after page swaps. Render a compact style preview and provide accessible names for every control.
- Support a desktop sidebar that collapses from 16rem to a 5rem icon rail. On mobile, provide a drawer with backdrop, Escape dismissal, keyboard focus containment and focus restoration. Close it after navigation. Keep links reachable without JavaScript.
- Use ordinary Django links enhanced with `up-follow` and `up-target="#dashboard-main"` for dashboard pages. After each swap or history change, synchronize the document title, breadcrumb, page heading, active link and `aria-current`. Keep the sidebar mounted and initialize new controls exactly once.
- Provide visible focus indicators, keyboard-operable menus, accessible icon labels and reduced-motion behavior. Disable optional transitions under `prefers-reduced-motion`. Verify normal full-page navigation when JavaScript is disabled.

### 6. Keep generated guidance accurate

Update [the documentation templates](src/lazy_lanzy/documentation) and [docs_generator.py](src/lazy_lanzy/docs_generator.py) together.

- Update `README.md.j2`, `AGENTS.md.j2`, `ARCHITECTURE.md.j2`, `docs/PROJECT_OVERVIEW.md.j2`, `docs/SYSTEM_ARCHITECTURE.md.j2`, `docs/CODING_STANDARDS.md.j2` and `docs/UI_GUIDELINES.md.j2` to describe the selected layout, actual components, routes and asset workflow.
- Register `docs/DASHBOARD_GUIDE.md.j2` and generate `docs/DASHBOARD_GUIDE.md` only for dashboard projects with AI documentation enabled. Walk through adding a named route, registering navigation, composing a page, customizing styles and testing partial navigation.
- Use the same document selection rules for initialization, validation and `lazy-lanzy docs` refresh. Only link to documents that are generated. Preserve user-maintained blocks and keep repeated refreshes idempotent.
- Update the package README, CLI examples and changelog when the release ships. Clearly distinguish available features from future releases.

## v0.2.0 verification and release criteria

### Automated coverage

| Area | Required checks |
| --- | --- |
| `tests/test_config_registry.py` and `tests/test_cli.py` | Help output, default values, case normalization, invalid and conflicting flags, implicit enablement, interactive prompts and prompt skipping. |
| `tests/test_generation.py` | Clean starter regression, both dashboard styles, generated file sets, optional tests and AI docs, manifest round trip and packaged assets. |
| `tests/test_validator.py` | Strict validation for both layouts, legacy manifests, missing dashboard assets, missing components and incorrect template wiring. |
| Documentation tests | Dashboard guide selection, valid links, accurate layout references, repeated refreshes and preserved user notes. |
| Generated Django tests | Retain existing clean assertions. For dashboards, render both layouts, verify named routes, initial style, active navigation, local assets, example pages and unchanged JSON health response. |
| Browser tests | Cover the interaction matrix below in a generated project. Run browser tooling in the generator's test workflow without adding it as a runtime dependency. |

Run from the repository root after implementation. Use a fresh temporary directory for each run.

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build

$output = Join-Path $env:TEMP ("lazy-lanzy-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $output | Out-Null

uv run lazy-lanzy init plain --no-dashboard --yes -o $output
uv run lazy-lanzy init minimal --dashboard --yes -o $output
uv run lazy-lanzy init glass-demo --dashboard-theme glass --yes -o $output

foreach ($name in @("plain", "minimal", "glass-demo")) {
    $project = Join-Path $output $name
    uv run lazy-lanzy check --strict $project
    Push-Location $project
    try {
        uv sync
        uv run python manage.py check
        uv run python manage.py migrate
        uv run pytest
    } finally {
        Pop-Location
    }
}
```

Repeat dashboard generation from the built wheel in a clean environment to catch missing packaged templates, scripts, stylesheets or license files.

### Browser interaction matrix

- [ ] Run each generated project before installing Node dependencies. Block external network requests and verify styling, icons, navigation and preferences still work.
- [ ] Check Minimalist and Glass in light and dark modes. Verify system mode follows OS changes and saved choices survive reloads without flashing the wrong style.
- [ ] Change preferences from the topbar and Settings page. Test invalid or unavailable browser storage.
- [ ] Navigate across Overview, Analytics and Settings, then use Back and Forward. Confirm titles, breadcrumbs, active links and controls stay synchronized. Verify Health and Admin use full-page navigation.
- [ ] Test the collapsed desktop sidebar and a 375px mobile viewport. Check keyboard focus, Escape, drawer dismissal and touch targets.
- [ ] Check contrast, reduced motion, unsupported backdrop blur and navigation without JavaScript.
- [ ] Rebuild CSS in a dashboard project and repeat the visual checks. Verify the clean starter retains its original presentation.

## Historical design notes for v0.2.1 through v0.5.0

### v0.2.1 appearance controls

- Introduce `data-dashboard-layout="bento"` as a grid option that can combine with either existing style. Keep the standard grid available.
- Add `neumorphic` as an experimental visual style with raised and inset surfaces. Require visible boundaries and focus indicators independent of shadows.
- Offer brand and accent colors, compact and comfortable density, and a reset action that restores the generated defaults without clearing unrelated browser storage.
- Serve `/components/` only in development. Demonstrate buttons, badges, forms, validation, tables, pagination, dialogs, dropdowns, notifications, cards, empty states, loading states and typography. Verify the route is absent in production.

### v0.3.0–v0.5.0 application features

Build authentication on the separate layouts. Introduce server-enforced permissions before filtering navigation by role. Reuse the same navigation configuration and Cotton components when generating CRUD modules. Document any URL changes and provide migration instructions for existing projects.
