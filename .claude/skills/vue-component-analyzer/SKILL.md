---
name: vue-component-analyzer
description: Analyze the structure of Vue 3 components and suggest concrete optimizations for rendering performance, reactivity and code reuse (composables, shared components, utilities), as a ranked report with file:line evidence and before/after snippets, then offer to apply the chosen fixes. Use this whenever the user asks to audit, review, analyze or optimize Vue components or .vue files, find duplicated logic between views, decide what to extract into composables or shared components, find why a Vue page re-renders or feels slow, or check components against the project's Vue rules - even if they only say "look at my components" or "what can be reused here". Not for general bug hunting, backend code, or pure styling redesigns.
---

# Vue Component Analyzer

Find the changes to a Vue 3 codebase's components that would most improve performance and reuse, back each one with evidence from the code, and let the user choose which to apply. The value is in **prioritization and proof**: a long list of generic advice ("consider using computed") is easy to produce and hard to act on. Fewer findings with exact locations, a measured or reasoned impact, and a ready-to-paste fix are worth far more.

## Workflow

### 1. Scope

Work out what to analyze from the request: one file, a folder, or the whole app (default: every `.vue` file under the client source folder, e.g. `client/src`). Read the project's CLAUDE.md (or equivalent) for its own Vue rules and conventions; findings that break a stated project rule rank higher, because the team already agreed on them.

### 2. Mechanical scan

Run the bundled scanner first, so the analysis starts from facts rather than impressions:

```bash
python3 <skill-dir>/scripts/scan_vue.py <path> [<path> ...] > /tmp/vue-scan.json
```

It reports, per file: block sizes, ref/computed/watch counts, `v-for` without a key or keyed by index, `v-if` on the same element as `v-for`, `.filter()/.sort()/.map()` inside `v-for` expressions, functions called from the template, timers/listeners without unmount cleanup, Options API use; and across files: identical function bodies, functions sharing a name (drifted copy-paste), and identical style rules.

Every scanner hit is a **lead, not a finding**. It is regex-based and does not understand context: a `setTimeout` in a blur handler needs no cleanup, an index key on a static list is harmless, and two `close()` functions that each emit an event are not worth sharing. Open the file and confirm before reporting anything.

### 3. Read and analyze

Read the largest and most-flagged components fully, and skim the rest. Use `references/checklist.md` for the full catalogue of patterns to check (performance, reactivity, reuse, component design). Focus on:

- **Performance**: work done on every render (template function calls and inline transforms that should be computed), unnecessary watchers or deep watchers, big reactive objects that could be `shallowRef`, missing `v-memo`/`v-once` on large static or rarely-changing lists, heavy components or modals loaded eagerly instead of with `defineAsyncComponent` or lazy routes, uncleaned listeners/timers (memory leaks), duplicated API calls across views.
- **Reuse**: logic repeated across components (formatters, translators, status-to-class mappers, data loading with loading/error state, dropdown open/close/blur) that belongs in a composable or utility module; repeated template/markup + style (cards, tables, modals, stat tiles) that belongs in a shared component; style rules duplicated across scoped blocks that belong in global styles or design tokens.
- **Structure**: components doing too much (very large files mixing data fetching, transformation and several UI sections), prop drilling, mixed Options/Composition API.

For reuse findings, always count the copies and name every file, and check whether the copies have drifted (slightly different logic). Drift is itself a finding - it usually means a bug was fixed in one place only - and it changes the fix: the shared version must pick the correct behavior.

### 4. Rank

Score each confirmed finding by **impact** (user-visible speed, memory, lines removed, bugs prevented) and **effort/risk**. Order the report by impact-to-effort, highest first. Drop findings whose fix costs more than it saves; mention them in one line under "Considered, not recommended" only if the user is likely to wonder about them.

### 5. Report in the chat

Use this structure:

```markdown
## Vue component analysis: <scope>

**Summary**: <2-3 sentences: the overall state and the 2-3 changes that matter most>
Scanned N components (largest: X.vue, N lines). Findings: N high, N medium, N low.

### High impact
#### 1. <Short title> - <Performance | Reuse | Structure>
**Where**: `path/File.vue:line` (and every other location for reuse findings)
**Why it matters**: <concrete effect - e.g. "runs on every keystroke in the filter bar", "7 copies, 2 already differ">
**Fix**: <what to do, naming the new composable/component/file>
```js
// before (abridged)
...
// after
...
```
**Effort**: S | M | L - <what could break, what to test>

### Medium impact
...
### Low impact / quick wins
<one line each>

### Considered, not recommended
<optional, one line each>
```

Keep snippets short (only the lines that change) and real (taken from the code, not invented). Quote the project rule when a finding violates one.

### 6. Offer fixes

End by asking which findings to apply (e.g. "Apply 1, 2 and 4?"). **Do not edit any file before the user picks.** When they do:

- If the project says `.vue` changes go through a specific agent (this repository's CLAUDE.md requires the `vue-expert` subagent for creating or significantly changing `.vue` files), delegate to it with the exact findings, locations and target design. New plain `.js` composables/utilities can be written directly.
- Apply reuse extractions one at a time: create the shared module, migrate every copy, and pick the correct behavior where copies drifted (tell the user which one you chose).
- Verify afterwards: build (`npm run build` or the project's equivalent), run existing tests, and, if the project uses a browser testing tool, load the affected pages and check the console for errors. Report what was verified and what was not.

## Notes

- Vue 2 / Options API code can still be analyzed; recommend migrating to `<script setup>` only when the file is already being changed for another reason, since a migration alone rarely pays off.
- Do not recommend micro-optimizations without a reason (e.g. `v-memo` on a 10-row list). Say when something is fine as it is.
- Large-scale numbers (render counts, bundle size) are better measured than guessed; when a claim depends on them, say how to measure (Vue Devtools performance tab, `vite build` output) instead of inventing figures.
