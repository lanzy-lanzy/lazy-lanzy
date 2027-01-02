# Dashboard component library

Extend layouts/dashboard.html and fill block content. It provides the sidebar, breadcrumbs and Ctrl/Cmd+K command palette from permission-filtered navigation. Keep a single shell. Use core/table.html and core/confirm.html for CRUD, core/widget.html for charts, activity feeds and shortcuts, core/settings.html for preferences, accounts/form.html for profile forms and core/report.html for onboarding. Keep direct URLs for complex edits.

The default slot is the content between tags. Use native Tab order, visible labels and a single primary action. On small screens use one column. Keep error messages near fields and announce saves without moving focus. Never rely on motion or color alone. For examples sign in at /components/ in development.

## grid

Use variant split for a narrow first column or omit for equal columns. Child elements stack on phones.

```html
<c-ui.grid variant="split"><strong>Workspace</strong><span>Details</span></c-ui.grid>
```

## navigation

Set label and supply links for breadcrumbs, route tabs or pagination. Use aria-current on the active link. Links wrap and follow Tab order.

```html
<c-ui.navigation label="Sections"><a aria-current="location" href="#library">Library</a><a href="#examples">Examples</a></c-ui.navigation>
```

## button

Use default, primary or danger. Supply a text slot. Flags submit, loading and disabled are optional. Keep a status region outside disabled controls.

```html
<c-ui.button variant="primary" loading>Save</c-ui.button>
```

## menu

Set label and supply links or buttons. Native disclosure opens inline and Escape returns focus.

```html
<c-ui.menu label="Options"><a href="#examples">View examples</a></c-ui.menu>
```

## field

Use a unique name, label and kind text, search, date, file or select. Supply option children for select or a unique choices datalist ID for autocomplete. Set disabled or error as needed. Validate uploads on the server and use multipart forms. Fields fill their column.

```html
<c-ui.field label="Search" name="lookup" kind="search" choices="names"><option value="Overview"></option></c-ui.field>
```

## feedback

Use default for save status or empty results, error for alerts and success for confirmations. Add dismiss for a toast. Keep text visible until dismissed and avoid stealing focus.

```html
<c-ui.feedback variant="success" dismiss>Changes saved.</c-ui.feedback>
```

## progress

Set label and optional value from 0 to 100. Omit value for unknown progress. Use dashboard.loading_state for delayed loading.

```html
<c-ui.progress label="Import" value="60" />
```

## overlay

Set label and dialog (default), drawer or sheet variant. Use the slot for content or a confirmation form. Focus starts on Close. Escape restores focus. Use the protected CRUD confirmation endpoint for real mutations.

```html
<c-ui.overlay label="Review changes" variant="sheet"><p>Check the selected records before saving.</p></c-ui.overlay>
```

## popover

Supply a unique target, label and help text slot. Escape dismisses the native popover.

```html
<c-ui.popover label="Help" target="field-help">Use a descriptive name.</c-ui.popover>
```

## summary

Pass title and a slot with a record summary, profile, settings or onboarding action. Wrap long text and omit unauthorized actions.

```html
<c-ui.summary title="Profile"><p>Account preferences</p></c-ui.summary>
```

## badge

Use active or neutral (default). Always include the status as visible text.

```html
<c-ui.badge variant="active">Active</c-ui.badge>
```

## timeline

Use label and chronological list items with time elements. Provide a textual empty state when there are no events.

```html
<c-ui.timeline label="Activity"><li>Created</li><li>Reviewed</li></c-ui.timeline>
```

## bar

Use label, numeric value and positive maximum. Retain the text equivalent at narrow widths. State missing data instead of charting zero.

```html
<c-ui.bar label="Completed" value="7" maximum="10" />
```

## page_header

Set title, optional description and a primary action slot. Use once at the start of the page.

```html
<c-dashboard.page_header title="Projects" description="Shared workspace" />
```

## panel

Set title and optional description. Place related controls in the default slot.

```html
<c-dashboard.panel title="Preferences">Choose an option</c-dashboard.panel>
```

## stat_card

Supply title and value. Optional icon. Show a meaningful empty message if the metric is unavailable.

```html
<c-dashboard.stat_card title="Records" value="12" />
```

## data_table

Set caption and supply semantic table sections. Use grid-scroll for wide data or core/table.html for mobile records.

```html
<c-dashboard.data_table caption="Projects"><tbody><tr><th scope="row">Workspace</th><td>12</td></tr></tbody></c-dashboard.data_table>
```

## empty_state

Supply a message and optional recovery link. The status is announced politely.

```html
<c-dashboard.empty_state>No matches. Clear filters.</c-dashboard.empty_state>
```

## loading_state

No props. Appears after a delayed request. Keep the surrounding layout stable.

```html
<c-dashboard.loading_state />
```

## filter_bar

Supply labeled GET controls. Allow wrapping and preserve unrelated query keys.

```html
<c-dashboard.filter_bar><label>Search<input name="q" type="search"></label></c-dashboard.filter_bar>
```

## Validation

Provide a descriptive error and move focus to the first invalid control after submit.

```html
<c-ui.field name="title" label="Title" error="Enter a title." />
```

## Form controls

Use multipart encoding and validate both file type and size on the server.

```html
<c-ui.grid><c-ui.field name="due" kind="date" label="Due date" /><c-ui.field name="attachment" kind="file" label="Attachment" /><c-ui.field kind="select" name="state" label="Status"><option>Active</option><option>Inactive</option></c-ui.field></c-ui.grid>
```

## Drawer

Use a drawer for secondary settings. Keep primary actions within reach.

```html
<c-ui.overlay label="Preferences" variant="drawer"><c-ui.field name="display" label="Display name" /></c-ui.overlay>
```

## Confirmation

Preview only. Use a CSRF-protected POST form for real changes.

```html
<c-ui.overlay label="Confirm change"><form method="dialog"><p>Apply this example?</p><c-ui.button submit variant="primary">Confirm</c-ui.button></form></c-ui.overlay>
```

## Shortcuts

Pass only links the signed-in user is authorized to use.

```html
<c-ui.navigation label="Shortcuts"><a href="#library">Browse components</a><a href="#examples">Try examples</a></c-ui.navigation>
```

## Record summary

Pair a name with a plain-language state. Keep complex changes on a dedicated form.

```html
<c-ui.summary title="Community space"><c-ui.badge variant="active">Active</c-ui.badge></c-ui.summary>
```

## Onboarding

Offer one permitted first action and explain the empty state.

```html
<c-dashboard.empty_state>No records yet. <a href="#examples">See an example</a></c-dashboard.empty_state>
```

## Save status

Use a polite status for success and an alert for errors. Retain entered data.

```html
<c-ui.feedback variant="error">Changes could not be saved. Try again.</c-ui.feedback>
```

## Adaptive metrics

See CARD_GUIDELINES.md. Place related cards inside a metric-grid container.

```html
<c-dashboard.metric_card title="Net obligations" value="7450000" format="currency" currency="PHP" percentage="50.68" caption="of authorized budget" variant="financial" icon="receipt" />
```
