# Dashboard tokens v1

Edit design/tokens.json, then run python design/build.py from the project root.
Use var(--ink) for primary text, --muted for context and --accent for actions.
Use --panel for distinct surfaces and --canvas for the workspace background.
Keep one primary action per task. Use spacing and type before adding containers.
Verify compact and comfortable modes, keyboard focus and both color schemes at 200% zoom.

## Base

| Variable | Value |
| --- | --- |
| --type-label | 13px |
| --type-body | 14px |
| --type-section | 16px |
| --type-title | 24px |
| --space-1 | 4px |
| --space-2 | 8px |
| --space-3 | 16px |
| --space-4 | 24px |
| --space-5 | 32px |
| --radius-control | 6px |
| --radius | 10px |
| --radius-dialog | 14px |
| --brand | var(--ink) |
| --accent | var(--ink) |
| --focus | var(--accent) |
| --rail | 14rem |
| --motion-press | 80ms |
| --motion-hover | 120ms |
| --motion-menu | 140ms |
| --motion-page | 150ms |
| --motion-rail | 180ms |
| --motion-dialog | 180ms |
| --motion-feedback | 180ms |
| --motion-drawer | 220ms |
| --motion-reorder | 200ms |
| --motion-delay | 300ms |
| --ease-out | cubic-bezier(.2,0,0,1) |

## Light

| Variable | Value |
| --- | --- |
| --canvas | #f9fafb |
| --panel | #ffffff |
| --line | #e1e4e8 |
| --soft | #eff2f5 |
| --ink | #171b21 |
| --muted | #5b6573 |
| --good | #15744b |
| --bad | #b32b3b |
| --blue | #2459b9 |
| --teal | #08766e |
| --violet | #7044b7 |
| --rust | #a54122 |

## Dark

| Variable | Value |
| --- | --- |
| --canvas | #101215 |
| --panel | #191d22 |
| --line | #343a41 |
| --soft | #252b32 |
| --ink | #f5f6f7 |
| --muted | #b0bac5 |
| --good | #72dba1 |
| --bad | #ff909a |
| --blue | #8bbaff |
| --teal | #62dac9 |
| --violet | #c5a5ff |
| --rust | #ffa78b |
