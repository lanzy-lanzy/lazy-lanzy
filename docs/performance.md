# Dashboard query budgets

These regression limits measure SQL statements on SQLite in a generated dashboard with one default CRUD module. They exclude HTTP session loading, templates outside the measured function and initial permission loading. Run `uv run pytest -k "query_budget or widget_scope"` after adding a module and migrating.

| Scope | Statements |
| --- | ---: |
| Resolve personal, role and shared layout for one page | 1 |
| Widget data on a blank page or a denied module | 0 |
| Two counts for the same module | 1 |
| Two recent lists of different lengths and a matching count | 2 |
| Default CRUD table context with 10 rows | 2 |
| Default CRUD table context with 100 rows | 2 |

Layout lookup uses one query with group membership as a subquery. Recent lists share the largest requested slice. The record table counts the result and fetches one page. Adding related objects requires measuring again. The Users table has separate group and permission prefetches and is outside this budget. Do not share cached results across requests or users.
