# Workspace layout

Extend layouts/dashboard.html and set one page_type block before block content. Use the following declarations with the shared shell.

[% for kind, width in workspace.pages.items() %]
- [[ kind ]] uses [[ width ]][% if kind != "auth" %]. Use {% block page_type %}[[ kind ]]{% endblock %}[% else %] in layouts/auth.html[% endif %].
[% endfor %]

Personal width takes priority over a workspace_width block or a single data-workspace-width attribute, then page type and project default. For example {% block workspace_width %}wide{% endblock %}. Adaptive follows the registry. Legacy projects keep Standard until opted in. Preserve one aligned header and content grid. Use .metric-grid, .metric-filters and .metric-report. Preserve spans, semantic tokens and reading order.
