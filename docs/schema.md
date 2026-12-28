# Generate a module from JSON

Use a v0.7.0 django-labb dashboard. From the project root, copy [tickets.json](../src/lazy_lanzy/examples/tickets.json) locally, then run

~~~sh
lazy-lanzy add crud tickets --schema tickets.json --dry-run
lazy-lanzy add crud tickets --schema tickets.json
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py migrate --plan
uv run python manage.py migrate
lazy-lanzy docs
lazy-lanzy check --strict
uv run pytest
~~~

Skip docs or tests if disabled. Grant tickets.view_ticket to list records. Each write also needs its own add, change or delete permission. CSV needs tickets.export_ticket alongside View. The shared visible function scopes records for tables, details, reports and downloads. Add a data-table widget with `lazy-lanzy add widget data-table --module tickets`.

## Version 1

Supply integer `version` 1, a `fields` object containing 1–40 fields and a required textual `display` field name. Use unique lowercase Python names up to 48 characters. Django owns id, pk, created_at and updated_at. An optional singular `model` must agree with --model. Choose a non-null boolean for `active_field` only if activation makes sense. [Teams](../src/lazy_lanzy/examples/teams.json) demonstrates this with enabled.

Every field accepts a printable label, a typed default and required (true by default). Optional dates and numbers allow null, optional text stores the empty string. A required boolean is a two-state checkbox. An unchecked box means false. Optional booleans support unknown.

| Type | Constraints |
| --- | --- |
| string | max_length from 1 to 4000, default 150 |
| text | Multiline text |
| integer | Signed 32-bit default |
| decimal | Supply max_digits up to 18 and nonnegative decimal_places below max_digits. Quote fractional defaults such as "12.50". |
| date | ISO date such as "2026-10-31" |
| boolean | JSON true or false |
| choice | choices contains 1–100 unique printable strings of up to 100 characters |

Use lists of field names under table. columns controls visibility, search matches strings, text and choices, filters accepts choices, dates and booleans, and sort lists allowed sort keys. The first sort key is the default. Equal values use primary key order. Omitted columns, search and sort each use the display field. Omitted filters and top-level export_fields are empty. The standard command without --schema keeps its existing status controls and export policy.

## After generation

Remove the input JSON if desired. The manifest stores the generation settings, including defaults. Keep secrets out of schemas. Review the Python in apps/tickets, especially models.py, forms.py and table_config.py. Change VERSION when revising the column layout. Run makemigrations and review new migrations before applying them. The generator refuses to overwrite an existing module.

For example, add follow_up as a nullable DateField with blank=True, expose it on the form and add it to FILTERS. Leave EXPORT_FIELDS unchanged. Test the date range and assert that a direct request for follow_up in CSV returns 403. Refresh the module guide with lazy-lanzy docs.
