<script setup>
// 20x20 stroke icons, inline SVG only (no icon library)
defineProps({
  name: { type: String, required: true }
})

const paths = {
  grid: ['M3 3h6v6H3z', 'M11 3h6v6h-6z', 'M3 11h6v6H3z', 'M11 11h6v6h-6z'],
  box: ['M10 2l7 3.5v9L10 18l-7-3.5v-9z', 'M3 5.5l7 3.5 7-3.5', 'M10 9v9'],
  clipboard: ['M7 4H5a1 1 0 00-1 1v12a1 1 0 001 1h10a1 1 0 001-1V5a1 1 0 00-1-1h-2', 'M7 3h6v3H7z', 'M7 10h6', 'M7 13.5h4'],
  refresh: ['M16.5 9A6.5 6.5 0 005 6.2L3.5 8', 'M3.5 4v4h4', 'M3.5 11a6.5 6.5 0 0011.5 2.8L16.5 12', 'M16.5 16v-4h-4'],
  'trending-up': ['M2.5 14l5-5 3 3 7-7', 'M12.5 5h5v5'],
  wallet: ['M3 6.5A1.5 1.5 0 014.5 5H16a1 1 0 011 1v10a1 1 0 01-1 1H4.5A1.5 1.5 0 013 15.5z', 'M3 6.5V5a1.5 1.5 0 011.5-1.5H14', 'M13.5 11.5h3.5'],
  'bar-chart': ['M4 17V9', 'M10 17V3', 'M16 17v-5'],
  'chevrons-left': ['M10 5l-5 5 5 5', 'M16 5l-5 5 5 5'],
  'chevrons-right': ['M4 5l5 5-5 5', 'M10 5l5 5-5 5'],
  menu: ['M3 5h14', 'M3 10h14', 'M3 15h14'],
  close: ['M5 5l10 10', 'M15 5L5 15'],
  logo: ['M10 2l7 4v8l-7 4-7-4V6z', 'M10 10l7-4', 'M10 10L3 6', 'M10 10v8']
}
</script>

<template>
  <svg
    class="nav-icon"
    viewBox="0 0 20 20"
    width="20"
    height="20"
    fill="none"
    stroke="currentColor"
    stroke-width="1.75"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path v-for="d in paths[name] || []" :key="d" :d="d" />
  </svg>
</template>

<style scoped>
.nav-icon {
  flex-shrink: 0;
  display: block;
}
</style>
