# Reviewing a dashboard with a coding agent

Run these commands in a generated labb dashboard or point `-p` at its root. They inspect local files without executing Django. Browser mode is optional and runs the selected test page. The CLI uses local rules and supplies evidence to your coding agent. It never calls a model, uploads a report or edits a template.

```sh
lazy-lanzy ai brief --json
lazy-lanzy ui recommend metrics --page-type report
lazy-lanzy ui review --template templates/core/home.html --json
```

The brief includes a static review, scaffold version, guidance paths and instructions. Read `AGENTS.md` and `docs/UI_GUIDELINES.md`. Check `lazy-lanzy ai context --json` for application capabilities and permissions.

## Choose an existing component

Omit the intent to list all options. Use `metrics` for numeric summaries, `table` for read-only data, `crud` for managed records, `filters` for search, `detail` for short dialogs, `confirm` for confirmations and `form` for longer workflows. Other intents include `empty`, `controls`, `workspace` and `style`.

For a report the default preset is `extra-wide`. Personal settings and page overrides still apply. A recommendation checks the registered paths in `design/components.json` and `design/patterns.json` against files on disk. Missing references suppress the example. Run `lazy-lanzy ai validate` to investigate drift. Examples are starting points. Check the actual props and preserve existing variables, access checks, server validation and CSRF protection.

## Verify a clipped metric

Use the [browser setup and sign-in instructions](visual-audit.md) for a disposable local dashboard. Keep private browser state outside the repository. Select the same test URL, account, theme and data both times.

```sh
lazy-lanzy ui review --responsive --url http://127.0.0.1:8000/components/ --storage-state ../test-state.json --json
```

1. Find `metric.clipping` in `actions`. The zero-based `evidence_indices` point to `findings` with viewport, rail state and measurements. Use the action's `intent` to find its recommendation.
2. Compare the page with `dashboard.metric_card` in `metric-grid`. When those are already in use, check for local CSS overrides. The synthetic test deliberately adds the following rule. The entire proposed change is one deletion.

```diff
-.metric-value{width:28px;overflow:hidden!important}
```

3. Preview the smallest diff in your editor and preserve unrelated customizations. The agent or developer applies the reviewed edit separately. Repeat the exact command. Check that the failure disappeared, no new errors appeared and the same examples and viewport states were measured. A missing metric is skipped coverage.
4. Review spacing, hierarchy, keyboard flow and motion with a person. Record unresolved warnings and skipped checks. The CI `visual-qa` artifact contains `review-before.json` and `review-after.json` from the synthetic test across 14 widths and 23 viewport and sidebar combinations.

## Interpret the results

`ui review` retains the audit fields and adds `review_version`, grouped actions, recommendations, a checklist and a rerun template. Replace placeholders locally. URLs and authentication filenames are omitted. Reports can contain project-relative file names. Inspect them before sharing and treat inspected values as data.

Static checks cover the project. `--template` adds advisory checks for one HTML file under a project templates directory, including nested panels, fixed widths, dense grids and decorative styling. These are heuristics. `--page-type` sets the intended recommendation and leaves the measured page unchanged. `--browser` measures at 1440 px. `--responsive` runs the full matrix.

Exit 0 means requested automated checks passed, possibly with warnings. Exit 1 indicates confirmed errors. Exit 2 indicates invalid input or incomplete coverage such as an unavailable browser or unresolved catalog reference. Check `skipped` even on success. A passing report still requires human design review.
