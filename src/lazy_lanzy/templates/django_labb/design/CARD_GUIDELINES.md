# Metric cards

Use <c-dashboard.metric_card> inside .metric-grid. Supply title and value. Use format number, percentage (50.68 means 50.68%), currency (Decimal in major units with three-letter currency) or status. Precision 0–12 is a minimum. Use variant standard, compact or financial. The optional percentage drives a bounded progress bar and an unbounded text rate. Omit it for a zero denominator. Supply caption, change, direction and comparison only with real context. State loading, error or unavailable must never expose a restricted value. Filter before aggregation.

Use one heading row with an optional icon. Give the entire next row to the value. Keep ₱14,700,000.00 together. An extreme value must remain fully readable by keyboard, touch and assistive technology. Preserve zero and negatives. Keep legacy stat_card calls or migrate to the example in COMPONENTS.md.

Measure the actual container after changing alignment, density and sidebar. Preserve widget spans and full digits.
