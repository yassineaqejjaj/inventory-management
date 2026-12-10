---
name: saas-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface - a collapsible vertical sidebar instead of a top nav bar, design tokens, consistent spacing, clean card layouts, dark mode and a responsive mobile drawer. Use when asked to redesign, modernize or polish a Vue app's UI, move navigation to a sidebar, or give the app a professional SaaS look.
---

# SaaS Redesign for Vue 3 Apps

This skill turns a Vue 3 app with ad-hoc styling and a top navigation bar into a polished SaaS-style interface: a dark vertical sidebar on a light canvas, a token-based design system, and consistent page, card and table patterns. It changes presentation only. Logic, data flow and API calls stay as they are.

Work in this order: **Audit → Tokens → Shell → Sidebar → Pages → Cleanup → Verify**. Report the audit before editing anything.

## 1. Audit (read-only)

Find and summarize:

- **Layout shell**: where the top nav lives (usually `App.vue` or a `layouts/` component), and what it contains (logo, links, user menu, language or theme switchers, global filter bars).
- **Routes**: the router config (`main.js` or `router/index.js`). Every route needs a sidebar entry or a deliberate reason for not having one.
- **Styles**: global versus scoped styles, existing CSS variables, and the most repeated hard-coded colors and spacing values:
  ```bash
  grep -rhoE "#[0-9a-fA-F]{6}" src | sort | uniq -c | sort -rn | head -20
  ```
- **Shared UI classes**: `.card`, `.stat-card`, `.badge`, `.page-header`, table styles and so on. Note which file defines them.
- **i18n**: whether strings go through a `t()` function, and which locale files exist.
- **Project rules**: read `CLAUDE.md` and any agent definitions for design system rules (palette, "no emojis", required subagents for `.vue` files).

Output a short report covering current structure, proposed nav groups, files to create or change, and risks (dropdowns that open downward, fixed widths, overflow).

## 2. Design tokens

Define every visual constant once on `:root` in the global stylesheet. Components use `var(--token)` and never raw hex values.

```css
:root {
  /* Surfaces */
  --color-bg: #f8fafc;          /* page canvas */
  --color-surface: #ffffff;     /* cards, toolbar */
  --color-surface-muted: #f1f5f9;
  --color-border: #e2e8f0;
  --color-border-strong: #cbd5e1;

  /* Text */
  --color-text: #0f172a;
  --color-text-muted: #64748b;
  --color-text-subtle: #94a3b8;

  /* Accent (exactly one) */
  --color-accent: #2563eb;
  --color-accent-hover: #1d4ed8;
  --color-accent-soft: #eff6ff;

  /* Status: green / blue / amber / red */
  --color-success: #059669;  --color-success-soft: #ecfdf5;
  --color-info: #2563eb;     --color-info-soft: #eff6ff;
  --color-warning: #d97706;  --color-warning-soft: #fffbeb;
  --color-danger: #dc2626;   --color-danger-soft: #fef2f2;

  /* Sidebar (dark in both themes) */
  --sidebar-bg: #0f172a;
  --sidebar-text: #cbd5e1;
  --sidebar-text-muted: #64748b;
  --sidebar-hover: rgba(255, 255, 255, 0.06);
  --sidebar-active-bg: rgba(255, 255, 255, 0.10);
  --sidebar-active-text: #ffffff;
  --sidebar-w: 248px;
  --sidebar-w-collapsed: 72px;

  /* Spacing on a 4px scale */
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-7: 32px; --space-8: 40px;

  /* Shape and depth */
  --radius-sm: 6px; --radius-md: 8px; --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.08);

  /* Type */
  --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
  --text-xs: 0.75rem; --text-sm: 0.875rem; --text-base: 0.9375rem;
  --text-lg: 1.125rem; --text-xl: 1.5rem;

  --transition: 180ms cubic-bezier(0.2, 0, 0, 1);
}
```

**Dark mode**: redefine the surface, text, border and status tokens under both selectors so it follows the system setting and can also be forced:

```css
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --color-bg: #0b1120; --color-surface: #111827; /* ... */ }
}
:root[data-theme="dark"] { --color-bg: #0b1120; --color-surface: #111827; /* ... */ }
```

Check that text keeps a contrast ratio of at least 4.5:1 in both themes. Status "soft" backgrounds need darker variants in dark mode.

## 3. Layout shell

Replace the top nav with a two-column grid. The sidebar column width comes from a CSS variable, so collapsing only flips a class.

```html
<div class="app-shell" :class="{ 'is-collapsed': isCollapsed, 'is-mobile-open': isMobileOpen }">
  <AppSidebar />
  <div class="app-main">
    <header class="app-toolbar"><!-- hamburger (mobile) + global filters / page actions --></header>
    <main class="app-content"><router-view /></main>
  </div>
</div>
```

```css
.app-shell { display: grid; grid-template-columns: var(--sidebar-w) 1fr; min-height: 100vh; }
.app-shell.is-collapsed { grid-template-columns: var(--sidebar-w-collapsed) 1fr; }
.app-main { min-width: 0; }  /* lets wide tables scroll inside instead of stretching the grid */
.app-toolbar { position: sticky; top: 0; z-index: 20; background: var(--color-surface); border-bottom: 1px solid var(--color-border); }
.app-content { padding: var(--space-7); max-width: 1440px; }
```

The sidebar is `position: sticky; top: 0; height: 100vh` with a scrollable nav area in the middle. It has three regions:

1. **Header**: logo mark and product name, plus the collapse toggle.
2. **Nav**: links grouped under small uppercase headings (`--text-xs`, letter-spacing 0.06em, `--sidebar-text-muted`). In collapsed mode, replace the headings with thin dividers.
3. **Footer**: the user menu, language or theme switchers, and anything else that used to sit at the right of the top bar. Dropdowns here must open **upward** (`bottom: 100%`).

## 4. Sidebar behavior

Keep state in a `useSidebar` composable with refs at module scope, so the shell, the sidebar and the toolbar hamburger share one instance. Render the sidebar in an `AppSidebar.vue` component.

| Viewport | Default | Behavior |
| --- | --- | --- |
| 1200px and wider | Expanded | A toggle collapses it to an icon rail. Save the manual choice to `localStorage`. |
| 768px to 1199px | Icon rail | Applied automatically. Labels appear as tooltips on hover or focus, and the toggle expands the sidebar as an overlay above the content without reflowing it. |
| Below 768px | Hidden | Off-canvas drawer. A hamburger in the toolbar opens it over a backdrop. It closes on route change, on Esc and on a backdrop click. Lock body scroll while it's open. |

Rules:

- Use `window.matchMedia` listeners, not resize polling. Remove them in `onUnmounted`.
- Wrap every `localStorage` read and write in `try/catch`, since it can throw in private mode.
- The saved preference applies only at desktop width. Auto-collapse at medium widths shouldn't overwrite it.
- Mark the active item with `--sidebar-active-bg`, white text and a 3px accent bar on the left edge. Use `router-link`'s `exact-active-class` for `/`, so Overview isn't always active.
- Accessibility: the toggle has `aria-expanded` and an `aria-label`. The drawer has `role="dialog"` with `aria-modal` when open. Collapsed links keep their label in `aria-label`. Focus rings use `:focus-visible` with a 2px accent outline.
- Animate `grid-template-columns` and the drawer `transform` with `--transition`, and turn animation off under `prefers-reduced-motion: reduce`.

## 5. Icons

Use inline SVG with no icon library dependency and **never emojis**. Create one `NavIcon.vue` that takes a `name` prop and renders a 20×20 stroke icon (`fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"`). Give it simple, recognizable glyphs: grid (overview), box (inventory), clipboard (orders), truck or refresh (restocking), trending-up (forecast), wallet (finance), bar-chart (reports), chevrons (collapse), menu (hamburger). Mark icons `aria-hidden="true"`.

## 6. Pages, cards and tables

Restyle the **shared** classes in the global stylesheet so every view benefits without template changes.

- **Page header**: `h2` at `--text-xl`, weight 600, letter-spacing -0.01em, with a muted subtitle underneath and an optional actions area on the right. Leave `--space-6` below it.
- **Stat grid**: `display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: var(--space-4);`
- **Stat card**: surface, 1px border, `--radius-lg`, `--space-5` padding, a muted uppercase label at `--text-xs`, the value at 1.75rem weight 600 with tabular figures, and an optional delta badge.
- **Card**: surface, 1px `--color-border`, `--radius-lg`, `--shadow-sm`. The header row has a title at `--text-base` weight 600 and actions on the right, separated by a border.
- **Tables**: muted header text at `--text-xs` in uppercase with a `--color-surface-muted` background, `--space-3` / `--space-4` cell padding, row borders only (no vertical lines), a hover row tint, numbers right-aligned with `font-variant-numeric: tabular-nums`, and a wrapper with `overflow-x: auto`.
- **Badges**: pill shape, `--text-xs`, weight 600, using the soft status backgrounds with matching status text.
- **Form controls**: 36px height, `--radius-md`, 1px border-strong, accent focus ring. Range sliders use `accent-color: var(--color-accent)`.
- **States**: loading (skeleton or muted centered text), empty (muted text plus a short hint), error (danger-soft panel). Don't show an empty state while data is still loading.

## 7. Cleanup pass

Go through every view and component:

- Replace hard-coded hex colors, pixel spacing, radii and shadows with tokens. Map near-duplicates (#3b82f6 and #2563eb, for example) to the same token.
- Delete scoped rules that only repeated the global card, table or badge styles.
- Keep scoped styles scoped. Don't change script logic, props, emits or API calls.
- Check that chart SVGs use `currentColor` or tokens, so they work in dark mode.

## 8. Constraints

- Add **no new dependencies** (no Tailwind, no UI kits, no icon packs).
- Keep i18n working: every new user-visible string (nav group headings, toggle labels) goes into **every** locale file and goes through `t()`.
- Keep unique `v-for` keys (never the index).
- Comment non-obvious logic, such as breakpoint handling and preference precedence.
- No emojis anywhere in the UI.

## 9. Verify

1. `npm run build` passes with no warnings related to the change.
2. Use Playwright (or the project's browser tooling) at **1440px, 1024px and 390px** widths, in light and dark mode (`page.emulateMedia({ colorScheme: 'dark' })`), and check that:
   - every route is reachable from the sidebar and highlights the right item
   - at 1440px, collapsing works and is still in effect after a reload
   - at 1024px, the icon rail shows tooltips and the toggle expands it as an overlay
   - at 390px, the hamburger opens the drawer, and it closes on navigation, on Esc and on a backdrop click
   - footer dropdowns (user menu, language switcher) open fully on screen
   - global filters still change the data
   - the page has no horizontal scroll, and wide tables scroll inside their card
   - the console has no errors
3. Take screenshots of the main views at each width for the summary.

## Project notes: Factory Inventory Management System

These apply when this skill runs inside this repository:

- **Every `.vue` edit goes through the `vue-expert` subagent** (a rule in the root CLAUDE.md).
- Global styles live in the unscoped `<style>` block of `client/src/App.vue`. Put tokens and the shared class restyles there.
- `client/src/components/FilterBar.vue` becomes the sticky `.app-toolbar` content. Add the mobile hamburger at its left.
- `LanguageSwitcher.vue` and `ProfileMenu.vue` move to the sidebar footer. Both have dropdowns that need to open upward.
- Suggested nav groups:
  - **Operations**: Overview `/`, Inventory `/inventory`, Orders `/orders`, Restocking `/restocking`
  - **Planning**: Demand Forecast `/demand`
  - **Finance and Insights**: Finance `/spending`, Reports `/reports`
- Locales are `client/src/locales/en.js` and `ja.js`, accessed through `useI18n().t`. The "Reports" nav label is hard-coded in English and needs a key.
- The design system from CLAUDE.md is a slate palette (#0f172a, #64748b, #e2e8f0), green/blue/yellow/red for status, custom SVG charts and CSS Grid layouts. The tokens above already follow it.
- Test against http://localhost:3000 (frontend) and http://localhost:8001 (API).
