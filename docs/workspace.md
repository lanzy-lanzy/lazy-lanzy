# Adaptive Workspace

A single shell aligns the heading, filters and content inside the visible navigation rail. In Settings → Appearance → Workspace, choose Adaptive to follow the current page, or a fixed cap of 1120, 1480 or 1600 px. Fluid retains side gutters. Custom accepts 880–1600 px in steps of 40. Save applies the preview to this account, style and color mode in this browser. Cancel restores saved choices. Reset workspace stages the project defaults for review. The advanced editor remains opt-in. Its numeric width shares the current profile. Named presets and widget layouts are independent.

![Workspace preferences](assets/workspace-settings.png)

## Choosing a layout

Extend `layouts/dashboard.html` and set one block before `{% block content %}`. The view may also supply `page_type`. Personal overrides take priority over an explicit `workspace_width` block or existing `data-workspace-width` attribute, then the page type and finally the project default.

| Intent | Template declaration | Default |
| --- | --- | --- |
| Overview | `{% block page_type %}dashboard{% endblock %}` | Adaptive |
| Analytics | `{% block page_type %}analytics{% endblock %}` | Wide |
| CRUD list | `{% block page_type %}list{% endblock %}` | Wide |
| Dense report | `{% block page_type %}report{% endblock %}` | Extra wide |
| Create or edit | `{% block page_type %}form{% endblock %}` | Standard with a 720 px reading width |
| Settings or detail | `{% block page_type %}detail{% endblock %}` | Standard |

Keep short summaries in the existing dialog. Keep complex edits on a page. Use a labeled, focusable `grid-scroll` region for wide tables. Keep totals and identifiers intact and use `metric-grid` with `c-dashboard.metric_card` for values.

## Responsive review

The development Components page uses synthetic examples. With a 224 px expanded rail, the 1366 px laptop has 1073 px of usable content and three cards above two. At 1920 and 2560 px the same five values fit on one row. The 375 px mobile overlay leaves 343 px of content.

![Laptop](assets/workspace-1366.png)
![Desktop](assets/workspace-1920.png)
![Ultrawide](assets/workspace-2560.png)
![Mobile](assets/workspace-375.png)

See [upgrades](upgrades.md) to opt in on existing projects.
