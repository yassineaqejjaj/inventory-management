# Vue 3 component checklist

Patterns to check, grouped by area. Each entry says what to look for, why it costs something, and the usual fix. Treat these as prompts for judgment, not rules: skip an item when the context makes it harmless.

## Contents
1. Rendering performance
2. Reactivity
3. Loading and bundle
4. Memory and side effects
5. Code reuse
6. Component design

## 1. Rendering performance

| Look for | Why | Fix |
|---|---|---|
| Function calls in the template that compute or format from reactive data (`{{ formatDate(o.date) }}` inside a large `v-for`, `getStatusClass(item)`) | Re-run on every render of the component, for every row | Precompute in a `computed` that maps rows to display-ready objects; keep trivial calls (`t()`) |
| `.filter()`, `.sort()`, `.slice()`, `.map()` inside a `v-for` expression or interpolation | New array and full work every render; sort mutates the source if not copied | Move to a `computed`; use `[...arr].sort()` or `toSorted()` |
| `v-if` on the same element as `v-for` | `v-if` takes precedence in Vue 3 and cannot see the loop variable; intent is usually filtering | Filter in a computed, or wrap with `<template v-for>` |
| `v-for` without `:key`, or `:key="index"` on lists that reorder, filter or have inputs | Wrong DOM reuse, lost input state, extra patching | Key by a stable id (`sku`, `id`, `month`) |
| Large static blocks or lists that rarely change | Diffed every render | `v-once` for truly static; `v-memo="[deps]"` for large lists with rare changes (only for 100+ rows, measured) |
| Inline object/array/function props on child components (`:options="{...}"`) in hot parents | New identity every render, so children re-render | Hoist to a constant or computed |
| `v-show` vs `v-if` misuse | `v-if` toggled often rebuilds; `v-show` keeps hidden heavy trees alive | `v-show` for frequent toggles, `v-if` for rarely shown heavy content (modals) |
| Hand-written SVG charts recomputing all point coordinates in the template | Math per render | Compute path strings/points once in a computed |

## 2. Reactivity

| Look for | Why | Fix |
|---|---|---|
| `watch` that only sets another ref from a source | Extra state that can go stale; an extra update cycle | Replace with `computed` |
| `deep: true` watchers on large arrays/objects | Traverses the whole structure on every change | Watch a specific getter, or a version counter |
| `ref`/`reactive` holding large read-only data (API payloads of hundreds of rows) | Deep proxying of every nested object | `shallowRef` and replace wholesale on reload |
| Derived data stored in refs and updated manually | Duplicated state, sync bugs | `computed` (projects often state this rule: raw data in refs, derived in computed) |
| Destructuring props or a `reactive` object | Loses reactivity | `toRefs`, `props.x` access, or `computed(() => props.x)` |
| Several watchers fetching data on filter changes, one per filter | Duplicate requests when filters change together | One watcher on a combined getter, or debounce |
| Date parsing without validation before `.getMonth()` etc. | `Invalid Date` propagates into charts | Validate once in a computed/utility |

## 3. Loading and bundle

| Look for | Why | Fix |
|---|---|---|
| Routes imported statically in the router | Whole app in the first bundle | `component: () => import('./views/X.vue')` |
| Large modals/drawers imported eagerly in every view | Parsed on load even if never opened | `defineAsyncComponent(() => import(...))` |
| Big libraries imported whole for one helper | Bundle size | Named/path imports or a small local helper |
| Same API endpoint fetched by several views/components on navigation | Repeat network work | Shared composable with a module-level cache, or a store |

## 4. Memory and side effects

| Look for | Why | Fix |
|---|---|---|
| `addEventListener` on `window`/`document` without removal | Listener leak on every mount | Remove in `onBeforeUnmount`, or a `useEventListener` composable |
| `setInterval` without `clearInterval` | Keeps running after unmount | Clear on unmount |
| Long-lived `setTimeout` that touches component state | Fires after unmount | Clear on unmount; short blur/focus delays are fine |
| Watchers or effects created outside `setup` synchronous scope (e.g., after `await`) | Not auto-stopped | Create before the first `await`, or stop manually |

## 5. Code reuse

When copies exist, list every file and line, and diff them: drifted copies are bugs waiting to happen and the shared version must choose the right behavior.

| Repeated thing | Extract to |
|---|---|
| Formatters (dates, currency, numbers, percentages) | `utils/format.js` (plain functions; locale-aware if the app is i18n) |
| Translating enum values (category, status, priority) via i18n keys | One `useTranslations()` composable or a utility taking `t` |
| Status/priority-to-CSS-class or label mappers | Shared map + function in a utility |
| Data loading with `loading`/`error` refs, try/catch, and reload on filter change | `useAsyncData(fetcher, deps)` style composable |
| Dropdown/menu open-close, outside click, blur handling | `useDropdown()` composable |
| Modal shell (overlay, close on Escape/backdrop, header/footer) | `BaseModal.vue` with slots |
| Stat/KPI cards, tables with sorting, status badges, empty/loading states | Shared presentational components with props/slots |
| Identical style rules in many scoped blocks | Global classes or design tokens in the global stylesheet |

Do not extract when there are only two small copies that are likely to diverge, or when sharing would need many flags/props to cover differences: that is worse than duplication.

## 6. Component design

| Look for | Why | Fix |
|---|---|---|
| Components over ~400-500 lines mixing fetching, transformation and several UI sections | Hard to change, everything re-renders together | Move data logic to a composable; split UI sections into child components |
| Props passed through 2+ levels unchanged | Coupling | `provide/inject` or a composable/store |
| Child mutating props | Breaks one-way data flow | Emit events / `defineModel` |
| Missing `defineProps` types/defaults and `defineEmits` declarations | Unclear contracts | Declare them |
| Mixed Options API and Composition API in one codebase | Two mental models | Migrate opportunistically when the file is touched anyway |
