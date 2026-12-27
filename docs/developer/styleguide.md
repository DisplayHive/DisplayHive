# Admin Panel Styleguide

The visual language of `frontends/admin` — colors, type scale, spacing, card
patterns, and icon usage — extracted from the Dashboard
(`src/views/DashboardView.vue`), which is the most visually complete page in
the app. New views should reuse these rather than inventing new values.

A companion rendered reference (live swatches, both themes side by side) is
linked from the PR that introduced this page — regenerate it with the same
values below if the palette changes.

## Color

### Status colors

Used consistently for "is this thing okay" signaling — stat card top
borders, detail-line text, warning icons.

| Role | Token | Fallback |
|---|---|---|
| OK / positive | `--p-green-500` | `#22c55e` |
| Warning | `--p-amber-400` (icons/detail text) / `--p-amber-500` (larger icons) | `#f59e0b` |
| Primary accent (stat values) | `--p-primary-color` | `#667eea` |

### Text

Always use the semantic pair below, never a hardcoded gray — see
[Dark mode](#dark-mode) for why.

| Role | Token | Light fallback |
|---|---|---|
| Body text | `--p-text-color` | `#111827` |
| Muted / secondary text | `--p-text-muted-color` | `#6b7280` (also seen as `#9ca3af` for lighter-weight muted text) |

### Link-card accent colors

Each `link-card--<name>` variant pairs a left-border color with a matching
icon color (see `.link-card--web`, `.link-card--github`, etc. in
`DashboardView.vue`). Pick a new, distinct hue for a new card rather than
reusing one — there are currently 16 in use spanning cyan, slate, blue,
purple, red, amber, yellow, green, teal, orange, and indigo. Keep border and
icon color identical for a given variant.

## Typography scale

| Size | Used for |
|---|---|
| `0.75rem` | Stat detail sub-line, link-card arrow icon |
| `0.8rem` | Community section heading, demo-hint footer description |
| `0.85rem` | Stat label (uppercase, `letter-spacing: 0.04em`), welcome text, support intro (italic) |
| `0.9rem` | Link-card title (`font-weight: 600`), welcome headline body |
| `1rem` | Card icon size baseline |
| `1.15rem` | Welcome headline (`font-weight: 600`) |
| `1.4rem` | Link-card icon, demo-hint icon (`1.4rem` / `1.4rem`) |
| `1.75rem` | Page `<h1>` (set globally in `assets/shell/page.css`) |
| `2.75rem` | Stat card big number (`font-weight: 700`) |

Uppercase + letter-spacing (`text-transform: uppercase; letter-spacing:
0.04–0.08em`) marks a section label (`.stat-label`, `.community-heading`) —
don't apply it to anything else.

## Spacing scale

Gaps and padding are drawn from a small set: `0.25rem, 0.4rem, 0.5rem,
0.75rem, 1rem, 1.25rem, 1.5rem`. The page-level container
(`.dashboard`) uses `gap: 1.5rem` between major sections; cards use
`gap: 0.75rem–1rem` internally.

## Border radius

| Radius | Used for |
|---|---|
| `0.65rem` | Link cards |
| `0.75rem` | Stat cards |
| `8px` | Smaller inline elements (e.g. tag clouds elsewhere in the app) |

## Utility classes

A small set of reusable spacing/layout utilities in `assets/views.css`,
named after their rem value (quarters of `1rem`) rather than a full
utility-CSS framework:

| Class | Value |
|---|---|
| `.w-full` | `width: 100%` |
| `.flex-1` | `flex: 1` |
| `.d-block` | `display: block` |
| `.mt-1` / `.mt-2` / `.mt-4` | `margin-top: 0.25rem / 0.5rem / 1rem` |
| `.mb-4` | `margin-bottom: 1rem` |
| `.ml-1` / `.ml-2` | `margin-left: 0.25rem / 0.5rem` |
| `.mr-1` | `margin-right: 0.25rem` |
| `.thin-progress` | `height: 6px` (a compact `<ProgressBar>`) |
| `.empty-state--compact` | `1.5rem` icon on an `.empty-state`, for a smaller nested placeholder (e.g. a `<DataTable>`'s own "no rows" message) next to a page-level `.empty-state` that still wants the full `3rem` icon |

**Never reach for an inline `style="..."` for a value one of these already
covers.** Note `.ml-2`/`flex`/`align-items-center`/`gap-2`-style bare class
names appear in a couple of older templates (`DesignsView.vue`,
`SettingsView.vue`) as leftover PrimeFlex-convention class names — this app
does **not** ship PrimeFlex, so `flex`/`align-items-center`/`gap-2` are
still no-ops today (`.ml-2` now works, since it's one of the utilities
above). Don't assume a bare utility-looking class name actually does
anything — check it's defined in `views.css` first, the same way you'd
check a CSS variable is a real PrimeVue token before trusting it.

Genuinely one-off styling (used exactly once, unlikely to recur) still
gets a real named class in the component's own `<style>` block — not
`style="..."` — so it can inherit `--p-*` tokens and dark-mode overrides
the way every other class in this document does. `<Column style="width:
...">` is the one standing exception: PrimeVue's `Column` has no dedicated
width prop, so `style` is its documented, idiomatic way to size a column,
same as the handful of `display: none` hidden `<input type="file">`
elements that follow a universal web convention.

## Card patterns

Two patterns, both built on PrimeVue's `<Card>`:

1. **Plain Card** (welcome card, stat cards) — no custom `background`, so it
   inherits PrimeVue's own theme-aware surface. This is what makes
   `.dark-mode` work automatically for `background`/text — see below for why
   it still needed an explicit override.
2. **Custom link card** (`.link-card`, plain `<a>`/`<div>`, not a `<Card>`) —
   icon + title/subtitle + trailing arrow, `border-left: 4px` in the
   variant's accent color, `box-shadow` + `translateY(-2px)` on hover.
   `.link-card--static` variants (no href) suppress the hover effect
   entirely (`cursor: default`, no shadow/transform).

`:deep(.p-card-body)` is the standard way to override a `<Card>`'s internal
padding from a scoped `<style>` block (see `.stat-card :deep(.p-card-body)`,
`.welcome-card :deep(.p-card-body)`).

### Card headline structure

A `<Card>`'s `#title` slot follows one of two shapes, both using global
classes from `assets/views.css`:

```html
<!-- Title text + icon, no actions -->
<template #title>
  <div class="card-header">
    <i class="pi pi-send card-header-icon" />
    <span>Telegram</span>
  </div>
</template>

<!-- Title text + icon, with actions -->
<template #title>
  <div class="card-header">
    <div class="card-header-title">
      <i class="pi pi-clone card-header-icon" />
      <span>Screen Groups</span>
    </div>
    <div class="header-actions">
      <Button ... />
    </div>
  </div>
</template>

<!-- Actions only, no title text -->
<template #title>
  <div class="card-header">
    <div class="header-actions">
      <Button ... />
    </div>
  </div>
</template>
```

- **Every headline that has an icon uses `.card-header-icon`** (DH yellow,
  `#facc15` — the same fixed brand accent as the page-header icon (`assets/shell/page.css`),
  not a semantic token, since it's a brand mark meant to look identical in
  both themes). Never color a headline icon any other way.
- Icon + title text together need the `.card-header-title` wrapper *only*
  when `.header-actions` sits in the same row — `.card-header`'s
  `justify-content: space-between` needs exactly two flex children (title
  group, actions group) or the icon and title end up pulled to opposite
  ends of the row. With no actions, icon and `<span>` can sit directly in
  `.card-header` as-is.
- A card's title is **not** where a list page's own actions go any more: see
  "Page header and page actions" below. (The `.card-header` shapes above still
  apply to cards that are sections *within* a page — Settings, Pretalx, Alerting.)

### Page header and page actions

Every page has one header, built by `components/ui/PageHeader.vue` from the route: icon badge, the page
title (`<h1>`) with the help question mark next to it, and under the title a **one-line
description** — the first sentence of the page's help text (`page.<route>` in the help
topics), at most 140 characters; the whole text stays behind the question mark. The
description's colour is `--p-text-muted-color`, which follows the theme, so it needs no
`.dark-mode` override. On narrow screens the header wraps and the actions drop under the
title.

The page's **actions** sit at the right of that row, in the element `#page-header-actions`.
Views put theirs there with the `PageActions` component (`components/ui/PageActions.vue`) —
never with their own buttons in the card header:

```html
<div v-else data-tour="screens-page" class="screens-view">
  <PageActions
    :primary="canCreate ? { label: 'Add Screen', icon: 'pi pi-plus', tour: 'screens-new', onClick: openCreateDialog } : null"
    :secondary="[canReloadAll && { label: 'Reload All', icon: 'pi pi-refresh', tour: 'screens-reload-all', onClick: reloadAllScreens }]"
  />
  <Card>…</Card>
</div>
```

- **One primary action** (the "New X"/"Add X"/"Upload" button, a filled small button), or
  none. **Rarely needed actions** — Reload All, Sync Previews — are *secondary* and go into the
  "More actions" menu (`⋮`, an outlined small button). There is **no Refresh action**: the server
  pushes every change to all admins over the socket, and a `fetch()` right behind a change can be
  answered first and put the old state back — so don't add one, and don't call `fetch()` after a
  mutation the server already broadcasts. Actions the user has no right for are
  passed as `null`/`false` and are left out; without secondary actions there is no menu.
- `tour` sets the element's `data-tour`. Menu entries only exist while the menu is open, so a
  guided-tour step cannot highlight one: point it at `[data-tour="page-more-actions"]`
  and describe what is inside (see the Screens and Media tours).
- Place `<PageActions>` only in the branch that shows the page, not in the "no access" branch.
- Put it as the first child of the view's root element; it renders nothing in place (it teleports),
  and waits for the header to exist on a fresh page load.
- In E2E tests, open the menu first: `getByRole('button', { name: 'More actions' })`, then
  `getByRole('menuitem', { name: 'Reload All' })`.
- Pages whose actions belong to a tab or card (Users, Pretalx, Alerting) keep them there; a single
  header button would be ambiguous.

### Header bar: the search field

The search field in the middle of the header (`.palette-trigger` in `assets/shell/header.css`, opens the command
palette with Ctrl+K) sits on the header bar, which is `#0b0b0b` in **both** themes — so its colours
are fixed light-on-dark values (translucent white fill and border, `#cbd5e1` text, `#94a3b8` icon
like the other header icons) and need no `.dark-mode` override. Below 1550px wide it shrinks to the
magnifier only (label and key hint hidden); the button keeps `data-testid="palette-button"`.

The icon buttons on the right of the bar — theme (`.theme-toggle-button`) and logout
(`.logout-button`) — share one look in `assets/shell/header.css`: white text, a `#94a3b8` icon and a
translucent white hover. PrimeVue's default text-button colour is unreadable on the dark bar, so a new
icon button there needs its class added to those selector lists, otherwise it is on the page but
invisible. The signed-in name (`.current-user`) is a link to the My account page and gets the same
translucent white hover (and while that page is open).

## Tables

### Filter placement

A `<DataTable>`'s search/status filters go in its own `#header` slot,
wrapped in `.dt-header`/`.dt-left`/`.dt-right` (global classes, also in
`assets/views.css`) — never as a standalone `<div>` placed before the
`<DataTable>` in the Card's `#content`. The table's own `#header` slot
renders inside PrimeVue's `.p-datatable-header`, which carries a themed
panel background; a filter row placed outside it has no such background and
looks visually disconnected from the table (and, before the
`.dark-mode .p-card` fix above existed, could look outright blank against
the page).

```html
<DataTable ...>
  <template #header>
    <div class="dt-header">
      <div class="dt-left">
        <InputText v-model="filterText" placeholder="Filter…" class="filter-input" />
      </div>
      <div class="dt-right">
        <!-- status filter Tags, if any -->
      </div>
    </div>
  </template>
  <Column ... />
</DataTable>
```

A grid of custom cards (not a `<DataTable>` at all — e.g. `MediaView.vue`'s
media grid) has no equivalent slot; its filter row sits directly in the
Card's `#content` and relies on the Card's own background instead.

When `.dt-right` holds more than one filter group (e.g. `ScreensView.vue`'s
Windowed/Fullscreen and Online/Offline `Tag` pairs), lay the groups out
horizontally with a wider gap between groups than within one
(`.dt-right { gap: 1.5rem }`, each `.filter-row` keeping its own `gap:
0.5rem`) — don't stack them vertically with `flex-direction: column`, and
put the more specific/situational filter group (Windowed/Fullscreen) to the
left of the more general one (Online/Offline).

A raw hand-built `<table>` (not a PrimeVue `<DataTable>` — e.g.
`MatrixView.vue`'s screen/screengroup assignment grid) still has to source
every color from the same semantic tokens as everywhere else: header row
background, cell borders, hover state, and body text all need
`--p-content-*`/`--p-text-*` (plus a `.dark-mode` override on the header
row's `--p-surface-100`, same shape as the Alerting/Pretalx matrix tables)
— it doesn't get a pass just because it isn't a `<DataTable>`.

### Striped-row background

PrimeVue's `stripedRows` alternate-row background is a fixed ramp token
(`--p-surface-950` in dark mode) with no relation at all to whatever
background the surrounding `<Card>` actually uses — so once the Card got
its own explicit `--p-surface-800` (see [Card-vs-page
contrast](#card-vs-page-contrast) below), the striped rows stopped
matching it. Pinned globally in `assets/shell/`:

```css
.dark-mode .p-datatable {
  --p-datatable-row-striped-background: var(--p-surface-800, #1e293b);
}
```

If the Card background override above ever changes, update this value to
match — the two are meant to always be identical.

### Standard props

The dominant convention, followed by most list pages (`ContentTypesView`,
`DesignsView`, `DevicesView`, `LayoutsView`, `ScreenGroupsView`,
`ScreensView`, `PretalxView`, `AlertingView`):

```html
<DataTable
  :value="filteredItems"
  :loading="store.loading"
  sortField="name"
  :sortOrder="1"
  stripedRows
  size="small"
  :paginator="filteredItems.length > 10"
  :rows="10"
>
```

- **Always** `stripedRows` and `size="small"` — a table without either reads
  as a different, heavier component next to every other list page.
- Paginate only past 10 rows (`:paginator="items.length > 10"`, `:rows="10"`)
  — a short list doesn't need pager UI taking up space.
- `sortField`/`:sortOrder="1"` on the natural default column (usually
  `name`) when the data supports sorting.

A pre-ordered hierarchical tree (e.g. `UsersView.vue`'s groups table,
indented by `depth`) is the one legitimate exception to pagination/sorting:
adding `sortField`/`:paginator` would re-sort it alphabetically or split
parent/child rows across pages. It still gets `stripedRows`/`size="small"`
for visual consistency, just not the data-ordering props.

## Modals

Every modal is a PrimeVue `<Dialog>` with `modal` and a `#header` slot —
never the plain `header="..."` string prop. Width is the object-binding
`px` form:

```html
<Dialog v-model:visible="showX" modal :style="{ width: '400px' }">
  <template #header>
    <div class="dialog-title">
      <span class="dialog-title-icon-badge"><i class="pi pi-pencil dialog-title-icon"></i></span>
      <span class="p-dialog-title">Do Thing</span>
    </div>
  </template>
  ...
</Dialog>
```

- **Every Dialog headline carries an icon**, styled with the
  `.dialog-title`/`.dialog-title-icon-badge`/`.dialog-title-icon` global
  classes (`assets/views.css`) — a small circular black badge holding a
  DH-yellow icon, the same treatment as the page-level `<h1>` headline
  (`assets/shell/page.css`'s `.page-title-icon-badge`/`.page-title-icon`), just sized
  down for a dialog header bar. Keep the `<span class="p-dialog-title">`
  wrapper around the text — that's PrimeVue's own title class, so it still
  gets the theme's font-size/weight even though the plain `header` prop is
  gone.
- Pick an icon that matches the dialog's subject, reusing a page's own icon
  where one already exists (e.g. Pretalx dialogs use `pi-link`/`pi-database`
  even though the page card uses `pi-calendar` — close enough association,
  distinct enough to not be confusing) rather than inventing a new one for
  every single dialog.
- Never a plain `style="width: ...rem"` string or `min()` CSS function, and
  never `:modal="true"` in place of the bare `modal` shorthand. Rough width
  bands in current use: **~400–420px** for a single confirm/copy field or
  compact form, **~480–600px** for a form with a handful of fields,
  **~600px+** only for something genuinely wide (gradient management, icon
  license list, rights matrices).

- **Form dialogs use `<DialogFooter>`** in the `#footer` slot (Cancel, an
  optional `show-update` "Update" that saves without closing, and the primary
  action via `confirm-label`/`confirm-icon`). It renders its buttons as
  several root nodes on purpose: PrimeVue's `.p-dialog-footer` flex layout
  applies to direct children. Tours target the Cancel button through its
  `cancel-tour` prop. Footers that don't fit (a lone Close, "Remove All"
  next to Close) stay plain `<Button>`s.

### Pages and dialogs with sections (`SectionNav`)

`components/ui/SectionNav.vue` is the list of sections at the left of the Design editor and the Settings page: an icon,
a name and a hint each, the open one marked (`aria-current`). It takes `v-model` (the open id), `sections`, and
`tour-prefix` / `test-prefix` for `data-tour` / `data-testid` on every entry. The parent lays it out and turns it into a
row on a narrow screen (`flex-direction: row` on its root, `:deep(.section-nav-hint)` hidden). A page keeps the open
section in its address (`?section=`, `router.replace`, see `SettingsView.vue`) so links, reloads and the tour can name it;
a tour step that needs a section opens it itself with a `before()` hook that clicks the entry.

### Large editor dialogs (the Design editor)

`components/designs/DesignEditor.vue` is the one dialog laid out as three panes: a list of sections on the left, the
section on screen in the middle, a live preview on the right (`display: grid`, a fixed `height: min(72vh, 860px)`, each
pane scrolls on its own so the footer stays in view). Reuse that shape for a dialog that edits something with a visual
result. Colors and borders come from the PrimeVue tokens (`--p-content-border-color`, `--p-highlight-background`,
`--p-text-muted-color`, `--p-content-hover-background`), so the dark theme needs no extra rule; the preview stage is the
one fixed-dark element (`#000`, it shows a screen). Below 1100px the list becomes a row on top and the preview moves
under the section. The active list entry carries `aria-current`; panels inside the editor start open (`DesignPanel`
asks the editor through `DESIGN_PANELS_OPEN`).

### Close button

PrimeVue's Dialog close button is an unstyled default `<Button>` — no
`text` variant applied — so on its own it renders with full button chrome
(a visible border/background circle) unlike every other icon-only button in
the app, which is `text`/`outlined` and borderless until hovered. The
chrome isn't a plain `border` — plain `border: none` alone didn't remove
it, since PrimeVue renders it as a `box-shadow`/`outline` combination — so
the override needs `!important` on all three to reliably win regardless of
layer/specificity. Fixed globally in `assets/shell/dark.css` rather than per-dialog, with
a subtle `box-shadow` kept on `:focus-visible` only, for keyboard
accessibility:

```css
.p-dialog-close-button {
  border: none !important;
  box-shadow: none !important;
  outline: none !important;
  background: transparent !important;
}
.p-dialog-close-button:hover {
  background: var(--p-content-hover-background, rgba(0, 0, 0, 0.06)) !important;
}
.p-dialog-close-button:focus-visible {
  box-shadow: 0 0 0 2px var(--p-content-hover-background, rgba(0, 0, 0, 0.1)) !important;
}
```

## Icon usage

PrimeIcons (`pi pi-*`) only. **Verify the icon name exists** —
`pi-bug` was used on this page and silently rendered nothing because it
isn't a real PrimeIcons name; there's no automated check for this, so a
typo'd or invented icon name fails silently instead of erroring. Check
`node_modules/primeicons/primeicons.css` for the canonical list before using
a name you haven't used elsewhere in the app.

## Mobile (phones, up to 768px wide)

The admin is meant to be usable on a phone for looking things up and quick actions; everything phone-specific lives in
`assets/shell/responsive.css`, under `@media (max-width: 768px)` (the PrimeVue menubar folds into its button at the same
width: `breakpoint="768px"` in `AppHeader.vue`). Rules:

- **The top bar is two short rows** (about 95px): logo, connection state and the menu button; below them six icon buttons.
  The brand and controls wrappers use `display: contents` so that all of them are cells of the header's grid. Put a
  word next to an icon in a `<span class="header-label">`: it is hidden on a phone (the icon needs a `title`).
- **The opened menu is dark**, over the whole width, and its groups unfold inside it (`position: static`): the entries
  are white (`header.css`), so a light list would show nothing.
- **Banners are one line each**; the long text of the critical security block is a `<details>` that starts folded on a
  phone (`AppBanners.vue`), and banners scroll away with the page instead of staying fixed.
- **No page may be wider than the screen**: rows of filters and buttons need `flex-wrap: wrap`; a wide table scrolls
  inside its own wrapper, never the page (`e2e/specs/mobile.spec.ts` checks eighteen pages at 390px).
- **Touch targets** are at least 40px high (36px for small buttons).
- **Nothing is fixed over the content** on a phone: the version line is part of the page flow.
- **Tables become cards** up to 640px: a `<DataTable class="stack-on-phone">` draws each row as a card (the first labelled
  cell with text is the heading, the ID column is left out, the actions sit at the bottom). The column names are copied
  onto the cells by `composables/useStackedTables.ts` (`data-label`), CSS in `responsive.css` does the rest. Mark every
  new list table that way; a table with only a few narrow columns can do without. Sorting by header is not offered in
  card mode.
- **Dialogs are sheets from the bottom** up to 768px: full width, at most 92% of the screen high, the content scrolls and
  the footer buttons stay in view. Do not set a dialog's size with `!important` yourself.
- **Content edit** shows the form first and the preview under it (the preview width of Settings is for the desktop).
- **Wide editors stack**: the Layout editor's sidebar goes under the canvas (still made for a mouse), the Content type's
  field table becomes small blocks, the Matrix keeps its table inside a scrolling frame. A new two-column page needs the
  same `@media (max-width: 768px)` rule in its own style block.
- **No card inside a card** in tab panels on a phone (`.p-tabpanels .p-card` loses its frame).

## Dark mode

Dark mode is a user preference (`AdminUser.preferences.theme`,
`light`/`dark`/`system`), applied as a `.dark-mode` class on `<html>` by
`composables/useTheme.ts`, which activates PrimeVue's aura preset dark
palette (`darkModeSelector: '.dark-mode'` in `main.ts`).

### Semantic tokens vs. the fixed ramp

This is the rule that matters most and the one behind nearly every
dark-mode contrast bug found in this app:

- **Semantic tokens** — `--p-text-color`, `--p-text-muted-color`,
  `--p-content-background`, `--p-content-border-color`,
  `--p-content-hover-background`, `--p-primary-color`, etc. — are redefined
  by the aura preset when `.dark-mode` is active. Safe to use anywhere;
  they adapt.
- **Ramp tokens** — `--p-surface-0` through `--p-surface-950`,
  `--p-amber-50` through `--p-amber-900` (and the equivalent for every other
  hue) — are a **fixed** palette. `--p-surface-0` is always white,
  `--p-amber-50` is always pale amber, in both themes. They do not adapt.
- **Legacy PrimeVue v3 tokens** — `--surface-b`, `--surface-d`,
  `--surface-border`, `--text-color`, `--text-color-secondary`, and any
  other unprefixed (no `p-`) theming variable — **don't exist at all** in
  the v4 aura preset this app uses. `var(--text-color-secondary)` with no
  fallback doesn't just fail to adapt, it resolves to nothing, so the
  property computes to its initial value. Always use the `--p-*` name; if
  you're not sure of the mapping, `--text-color` → `--p-text-color`,
  `--text-color-secondary` → `--p-text-muted-color`, `--surface-border` /
  `--surface-d` → `--p-content-border-color`, `--surface-b` →
  `--p-content-background`.
- **`--p-surface-border` is the same trap wearing a `p-` prefix** — it
  looks exactly like a real v4 token (matches the naming convention, was
  used 16 times across 5 files with plausible-looking fallbacks) but was
  never a real PrimeVue variable, so it always silently fell through to its
  fallback color and never adapted. The bright white borders/dividers on
  the Edit Content page and elsewhere were this, not the numbered ramp
  tokens. Use `--p-content-border-color` instead — it's the real one.

**Never use a ramp token as a literal `background` (or anything else meant
to flip with the theme) without an explicit `.dark-mode` override next to
it.** The bug pattern seen repeatedly on this page: a card's `background`
was pinned to `var(--p-surface-0, #fff)` while its text used a semantic
token that *did* go light in dark mode — light text on a background that
never changed, i.e. unreadable. Fix is always the same shape:

```css
.dark-mode .some-card {
  background: var(--p-surface-800, #1e293b);
  border-color: var(--p-surface-700, #334155);
}
```

Ramp tokens are still the right tool *inside* a `.dark-mode` block — using
`--p-surface-800`/`-700` there gives you PrimeVue's own dark-appropriate
grays instead of inventing new hex values.

### Card-vs-page contrast

A plain `<Card>` with no custom background can still end up nearly invisible
against the page: PrimeVue's dark card background and the page's own dark
background (`body { background-color: #14181c }` in `assets/shell/base.css`'s
`.dark-mode` block) land very close to each other. This isn't a per-page
quirk — every page in the app uses `<Card>` — so it's fixed **once,
globally**, in `assets/shell/dark.css` (loaded by `App.vue`):

```css
.dark-mode .p-card {
  background: var(--p-surface-800, #1e293b);
  border: 1px solid var(--p-surface-700, #334155);
}
```

Don't re-add a per-page `.dark-mode .some-card { background: ... }` rule
just to fix plain-card invisibility — the global rule already covers it. A
page-specific override is still correct when the card needs something the
global rule doesn't give it (e.g. `DashboardView.vue`'s `.stat-card` uses a
`box-shadow` ring instead of a `border` to avoid clobbering its colored
`border-top` status indicator — see below); scoped styles' higher
specificity lets it win over the global rule automatically.

When adding a border to a `.dark-mode` override, check whether the element
already owns a meaningful `border-*` shorthand (e.g. `.stat-card`'s colored
`border-top` status indicator). A plain `border` in the override needs
higher specificity than the sub-class that sets the status color
(`.stat-card--ok`/`--warn`) and will silently wipe it out. Use
`box-shadow: inset 0 0 0 1px ...` instead when you need a defining edge
without touching an existing border side.

A small interactive control (not a `<Card>`) can fall into the same trap
even using a correctly-adapting semantic token, if it happens to share that
exact token with its own containing element — `OptionFlagToggle.vue`'s
idle-state button used `background: var(--p-content-background, ...)`
while sitting inside `ContentTypesView.vue`'s `.tagconfig-preset-panel`,
which sets its own background from that *same* token. Both resolve to the
same color in both themes, so the button was only distinguishable by a
faint 1px border — easy to miss entirely, especially in dark mode and next
to little else (e.g. `FieldValueEditor.vue`'s image field "Size (vh)"
row). Fix: use `--p-content-hover-background` for this kind of small
control's idle fill instead — a token that stays visually close to
`--p-content-background` but is deliberately offset from it, already used
this way by `IconPickerField.vue`/`ContentTypesView.vue`/`MatrixView.vue`.
The lesson generalizes: matching tokens exactly between a small control and
its immediate container is itself a contrast bug, even when both tokens
individually adapt correctly.

### Number inputs in CSS grids

PrimeVue's `InputNumber` input has an intrinsic minimum width. Inside a grid with
`repeat(n, 1fr)` that makes the tracks grow past a narrow container (the Layout
editor's 340px right column hides overflow, so the extra columns simply vanish).
Use `repeat(n, minmax(0, 1fr))` and give the grid items and the
`.p-inputnumber` / `.p-inputnumber-input` elements `min-width: 0; width: 100%`
(see `.position-grid` in `LayoutCanvasEditor.vue`).

### Links inside coloured elements (`RouteLink`)

`components/ui/RouteLink.vue` is the cross-page link. Its default
`color: inherit` / no underline is written unscoped inside `:where()` (zero
specificity) on purpose: a class on the link — such as ContentTable's coloured
`.membership-chip--*` pills — then always wins. A scoped `.route-link { color:
inherit }` has the same specificity as the pill's own scoped class, so source
order decided the winner and could leave light inherited text on a light pill
(unreadable in dark mode).

### Empty color fields (checkerboard)

PrimeVue's `ColorPicker` paints an unset value as red, which reads as a real
choice. Always import `components/ui/ColorPicker.vue` (a thin wrapper) instead of
`primevue/colorpicker`: an empty value shows a checkerboard built from
`--p-surface-300` / `--p-content-background`, so it works in light and dark
mode without a `.dark-mode` override. It needs `!important` only because
PrimeVue sets the preview's `background-color` inline.

### Third-party widgets mounted outside the component tree

Some libraries (the Guided Tour's `driver.js`, for the arrow/popover
overlays) append their DOM directly to `<body>` at runtime rather than
rendering through Vue, so a component's `<style scoped>` block can never
reach them — Vue's scoping attribute is never applied to elements it didn't
render. These need the same treatment as the global `.p-card` fix above:
plain, unscoped rules (in `src/assets/main.css`, since there's no single
"owning" component), pairing a semantic-token default with an explicit
`.dark-mode` override for anything the library pins to a light-only color:

```css
.dark-mode .driver-popover {
  background: var(--p-surface-800, #1e293b);
  color: var(--p-text-color, #f3f4f6);
}
```

Same rule as everywhere else in this document: only override what's
actually wrong (surface/text/button colors here) — the library's own
layout/spacing/animation CSS is left alone.

### Form control borders

Not every "too bright" border is a broken token — PrimeVue's own dark
colorScheme sets `formField.borderColor` to `surface.600` (a medium-light
gray), which is a legitimate default but noticeably lighter than the
`surface-700`/`-800` borders used everywhere else in this app (Card,
buttons, dialogs). Rather than a `.dark-mode` mismatch bug, this is a
deliberate override to keep the whole app's border weight consistent, done
once globally in `assets/shell/dark.css` across every form control's rendered border
(not a CSS variable rename, since the exact intermediate variable name
isn't guaranteed to exist per-component — a direct `border-color` on each
component's real root class is more reliable):

```css
.dark-mode .p-inputtext,
.dark-mode .p-select,
.dark-mode .p-textarea,
.dark-mode .p-inputnumber-input,
.dark-mode .p-checkbox-box,
.dark-mode .p-datepicker-input,
.dark-mode .p-password-input,
.dark-mode .p-multiselect,
.dark-mode .p-togglebutton {
  border-color: var(--p-surface-700, #334155);
}
```

Use `primevue/select` (`<Select>`) for dropdowns, never `primevue/dropdown`:
`Dropdown` is only a deprecated alias that PrimeVue 5 dropped, and it renders
the same `.p-select` root anyway, so the selectors above (and any `.p-dropdown`
selector, which never matches) apply to `Select` alone.

Note `Password`/`DatePicker`/`InputNumber` don't have their own bordered
input class — they wrap an inner `InputText`, exposed as
`p-password-input`/`p-datepicker-input`/`p-inputnumber-input`
respectively (confirmed from each component's `style/index.mjs`, not
guessed — this codebase already has one scare from a plausible-looking but
nonexistent class/variable name).

### Field labels

The global `.field label` rule (`assets/views.css`) had no `color` at all,
so it inherited the ambient (bright, near-white in dark mode) text color —
while five files (`AlertingView`, `UsersView`, `PretalxView`,
`LayoutCanvasEditor`, `SettingsView`) had their own local override to
`--p-text-muted-color` that made their labels correctly dim. Since most
pages rely on the global rule rather than a local override, most of the
app's field labels were the brighter, un-muted version — the global rule
now matches what those five files already did. The same gap (bold label
selector, no `color`) recurred in half a dozen other one-off classes
(`.icon-picker-label`, `.mode-label`, `.preset-panel-label`, etc.) — when
adding a new label-like class, always pair `font-weight: 600` with
`color: var(--p-text-muted-color, ...)`; a bold label with no explicit
color is the same gap.

### Exhaustive sweep

The individual bug reports above were all found by targeted greps for
specific token names, which is why they surfaced one file at a time over
several rounds instead of all at once. The reliable way to check a file
(or the whole app) in one pass is to grep for *any* hardcoded hex used in a
border/background, not just the ones already known to be wrong:

```
grep -rnE "(border(-color|-top|-bottom|-left|-right)?|background(-color)?)\s*:\s*[^;]*#[0-9a-fA-F]{3,6}\b" src/ --include="*.vue" | grep -vE "var\(--p-"
```

Triage each hit against [What to leave alone](#what-to-leave-alone) below
— most real apps have a mix of both, and the goal isn't zero hits, it's
zero *unpaired* ones. Concretely fixed in this pass: `ScreensView.vue`'s
`.screengroup-checkboxes` border, `LoginView.vue`'s page background (no
`.dark-mode` pairing existed at all — `useTheme()` runs before login, so
the login screen needs one same as every other page), `ScreenGroupsView.vue`'s
section title/divider/list-item/pagination colors, `MediaView.vue`'s
upload drop-zone border (now in `components/media/MediaUploadDialog.vue`) and card action-row divider, `ContentEditView.vue`'s
two remaining `border-top: 1px solid #ddd` dividers plus a whole
pale-amber warning banner whose text colors needed inverting (not just
swapping the background) for dark-mode contrast, and `MediaPickerDialog.vue`
duplicating the same unfixed image-picker pattern already fixed in
`FieldValueEditor.vue` — the same widget copy-pasted into two files needs
the same fix applied twice.

### What to leave alone

Not every fixed color is a bug. Examples of intentionally fixed colors:
status colors (`.validity-icon.valid/.invalid`, `--p-green-500`/
`--p-amber-400`), the canvas editor's rectangle/handle colors in
`LayoutCanvasEditor.vue` (an overlay UI drawn on top of an arbitrary
design, like the Dashboard's link-card accents), a label badge
`background: rgba(255,255,255,0.7)` in the same file (deliberately always-
light so it stays readable over any rect color), hover-only accent tints
that already follow the app's `--p-primary-50`-style convention,
`PretalxView.vue`'s `.cache-json` block and `LoggerView.vue`'s
`.log-container` (both intentionally always-dark terminal/code panels, not
app chrome — the log-level left-border colors inside it are a fixed status
palette, same idea as the validity icons), `DesignsView.vue`'s `.var-chip`
(a code-style variable-tag badge with its own fixed dark-navy background +
light-blue text, meant to look like a code chip regardless of theme), and
`ContentTable.vue`/`DesignsView.vue`'s always-black screen/effect preview
boxes (simulating a physical screen, not a themed surface), and the
top-of-page notice banners — the shell's red `.security-warning` (`assets/shell/banners.css`) and
`LegacyDataBanner.vue`'s amber data-migration notice (fixed background *and*
fixed text color, including the translucent `rgba(0,0,0,…)` code/button
tints on top: chrome meant to look the same in both themes). None of these
pair a color that swaps with the theme against a background that doesn't —
the actual bug condition — so none needs a change.

When adding new UI, run the [exhaustive sweep](#exhaustive-sweep) above
before shipping, or at minimum:
```
grep -n "var(--p-surface-[0-9]\|var(--p-amber-[0-9]" your-file.vue
```
Any hit used as a `background`/`border` with no matching `.dark-mode`
override nearby is the same bug.

---

*This styleguide was generated with the assistance of Claude AI.*

## Text size of content

Content is sized in `vh`, so that it takes the same share of any screen and of any preview, however small. Text without a
size of its own is `1.48vh` (16px at 1080p), set with `:where(body)` so that a Design's `body` rule wins. The previews do
not load the screen's stylesheet: what decides how content looks there is repeated in
`frontends/admin/src/utils/design/contentBaseCss.ts`. Change it together with `frontends/screen/assets/screen.css`, and
do not give content a size in `px`.

## Hot spots over a preview

The content preview is a sandboxed frame, so editing "in the preview" (`ContentPreviewPane.vue`) lays buttons
over it instead of putting anything into it: a transparent, absolutely positioned `.preview-spot` per container
(top/left/width/height in percent of the frame), highlighted on hover with the theme's primary colour mixed into
the background (`color-mix`), so it reads on light and dark themes alike. The in-place editor
(`.preview-inline`) and the popover use the theme's `--p-content-background`, `--p-text-color` and
`--p-primary-color`; no hard-coded colours. The overlay layer has `pointer-events: none`, only the spots take clicks.
