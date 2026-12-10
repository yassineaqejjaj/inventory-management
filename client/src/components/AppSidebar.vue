<script setup>
import { ref, watch, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from '../composables/useI18n'
import { useSidebar } from '../composables/useSidebar'
import NavIcon from './NavIcon.vue'
import LanguageSwitcher from './LanguageSwitcher.vue'
import ProfileMenu from './ProfileMenu.vue'

const emit = defineEmits(['show-profile-details', 'show-tasks'])

const route = useRoute()
const { t } = useI18n()
const {
  isTablet,
  isMobile,
  isRail,
  isOverlayOpen,
  isMobileOpen,
  toggle,
  closeTransient
} = useSidebar()

// Grouped navigation. Every route has an entry.
const groups = [
  {
    key: 'operations',
    labelKey: 'nav.groupOperations',
    items: [
      { to: '/', labelKey: 'nav.overview', icon: 'grid' },
      { to: '/inventory', labelKey: 'nav.inventory', icon: 'box' },
      { to: '/orders', labelKey: 'nav.orders', icon: 'clipboard' },
      { to: '/restocking', labelKey: 'nav.restocking', icon: 'refresh' }
    ]
  },
  {
    key: 'planning',
    labelKey: 'nav.groupPlanning',
    items: [{ to: '/demand', labelKey: 'nav.demandForecast', icon: 'trending-up' }]
  },
  {
    key: 'finance',
    labelKey: 'nav.groupFinance',
    items: [
      { to: '/spending', labelKey: 'nav.finance', icon: 'wallet' },
      { to: '/reports', labelKey: 'nav.reports', icon: 'bar-chart' }
    ]
  }
]

// The toggle means different things per viewport (see useSidebar).
const toggleLabel = computed(() => {
  if (isMobile.value) return t('nav.closeMenu')
  return isRail.value ? t('nav.expandSidebar') : t('nav.collapseSidebar')
})
const toggleIcon = computed(() => {
  if (isMobile.value) return 'close'
  return isRail.value ? 'chevrons-right' : 'chevrons-left'
})

// Only labels hidden by the rail need a tooltip and an explicit aria-label
const labelFor = (item) => t(item.labelKey)

// Tooltip is a single fixed-position element placed from the hovered link's
// rect, so it isn't clipped by the scrollable nav area.
const tip = ref(null)
const showTip = (event, item) => {
  if (!isRail.value) return
  const rect = event.currentTarget.getBoundingClientRect()
  tip.value = { label: labelFor(item), top: rect.top + rect.height / 2, left: rect.right + 8 }
}
const hideTip = () => {
  tip.value = null
}

// Close the drawer / overlay after navigating
watch(() => route.fullPath, closeTransient)

// Hide a stale tooltip when the rail expands
watch(isRail, hideTip)

const onKeydown = (event) => {
  if (event.key === 'Escape' && (isMobileOpen.value || isOverlayOpen.value)) {
    closeTransient()
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <!-- The slot is the grid cell; the panel inside can grow over the content (tablet overlay) -->
  <div class="sidebar-slot">
    <div
      v-if="isMobileOpen || (isTablet && isOverlayOpen)"
      class="sidebar-backdrop"
      :class="{ 'is-clear': !isMobileOpen }"
      @click="closeTransient"
    ></div>

    <aside
      id="app-sidebar"
      class="sidebar"
      :class="{
        'is-rail': isRail,
        'is-overlay': isTablet && isOverlayOpen,
        'is-open': isMobileOpen
      }"
      :role="isMobile && isMobileOpen ? 'dialog' : undefined"
      :aria-modal="isMobile && isMobileOpen ? 'true' : undefined"
      :aria-label="t('nav.mainNavigation')"
    >
      <div class="sidebar-header">
        <div class="brand">
          <span class="brand-mark"><NavIcon name="logo" /></span>
          <span class="brand-text">
            <span class="brand-name">{{ t('nav.companyName') }}</span>
            <span class="brand-sub">{{ t('nav.subtitle') }}</span>
          </span>
        </div>
        <button
          type="button"
          class="sidebar-toggle"
          :aria-expanded="isMobile ? isMobileOpen : !isRail"
          aria-controls="app-sidebar"
          :aria-label="toggleLabel"
          :title="toggleLabel"
          @click="toggle"
        >
          <NavIcon :name="toggleIcon" />
        </button>
      </div>

      <nav class="sidebar-nav" :aria-label="t('nav.mainNavigation')">
        <div v-for="group in groups" :key="group.key" class="nav-group">
          <div class="nav-group-heading">{{ t(group.labelKey) }}</div>
          <router-link
            v-for="item in group.items"
            :key="item.to"
            :to="item.to"
            class="nav-link"
            :active-class="item.to === '/' ? '' : 'is-active'"
            exact-active-class="is-active"
            :aria-label="isRail ? labelFor(item) : undefined"
            @mouseenter="showTip($event, item)"
            @mouseleave="hideTip"
            @focus="showTip($event, item)"
            @blur="hideTip"
          >
            <NavIcon :name="item.icon" />
            <span class="nav-label">{{ labelFor(item) }}</span>
          </router-link>
        </div>
      </nav>

      <div class="sidebar-footer">
        <LanguageSwitcher />
        <ProfileMenu
          @show-profile-details="emit('show-profile-details')"
          @show-tasks="emit('show-tasks')"
        />
      </div>
    </aside>

    <div v-if="tip" class="nav-tooltip" role="tooltip" :style="{ top: tip.top + 'px', left: tip.left + 'px' }">
      {{ tip.label }}
    </div>
  </div>
</template>

<style scoped>
.sidebar-slot {
  position: sticky;
  top: 0;
  height: 100vh;
  /* Above the sticky toolbar (20) so footer dropdowns and the overlay cover it */
  z-index: 40;
}

.sidebar {
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  /* Follows the animated grid column; the overlay state overrides it below */
  width: 100%;
  display: flex;
  flex-direction: column;
  background: var(--sidebar-bg);
  color: var(--sidebar-text);
  z-index: 2;
  transition: width var(--transition), transform var(--transition);
}

/* Tablet: expanded panel floats above content without changing the grid column */
.sidebar.is-overlay {
  width: var(--sidebar-w);
  box-shadow: var(--shadow-lg);
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-4);
  min-height: 64px;
  border-bottom: 1px solid var(--sidebar-border);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: var(--color-on-accent);
  flex-shrink: 0;
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
}

.brand-name {
  color: var(--sidebar-active-text);
  font-weight: 600;
  font-size: var(--text-base);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-sub {
  color: var(--sidebar-text-muted);
  font-size: var(--text-xs);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--sidebar-text);
  cursor: pointer;
  transition: background var(--transition);
}

.sidebar-toggle:hover {
  background: var(--sidebar-hover);
  color: var(--sidebar-active-text);
}

.sidebar-nav {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: var(--space-3);
}

.nav-group + .nav-group {
  margin-top: var(--space-4);
}

.nav-group-heading {
  padding: var(--space-2) var(--space-3);
  font-size: var(--text-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--sidebar-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.nav-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 40px;
  padding: 0 var(--space-3);
  margin-top: 2px;
  border-radius: var(--radius-md);
  color: var(--sidebar-text);
  font-size: var(--text-base);
  font-weight: 500;
  text-decoration: none;
  white-space: nowrap;
  transition: background var(--transition), color var(--transition);
}

.nav-link:hover {
  background: var(--sidebar-hover);
  color: var(--sidebar-active-text);
}

.nav-link.is-active {
  background: var(--sidebar-active-bg);
  color: var(--sidebar-active-text);
}

/* 3px accent bar on the left edge of the active item */
.nav-link.is-active::before {
  content: '';
  position: absolute;
  left: calc(var(--space-3) * -1);
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--color-accent);
}

.nav-label {
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-footer {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
  border-top: 1px solid var(--sidebar-border);
}

/* Focus rings */
.sidebar-toggle:focus-visible,
.nav-link:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

/* Icon rail: headings become thin dividers, labels are hidden */
.sidebar.is-rail .sidebar-header {
  flex-direction: column;
  justify-content: center;
  padding: var(--space-3) 0;
}

.sidebar.is-rail .brand-text,
.sidebar.is-rail .nav-label {
  display: none;
}

.sidebar.is-rail .nav-group-heading {
  height: 1px;
  padding: 0;
  margin: var(--space-2) var(--space-3);
  background: var(--sidebar-border);
  font-size: 0;
}

.sidebar.is-rail .nav-group:first-child .nav-group-heading {
  display: none;
}

.sidebar.is-rail .nav-link {
  justify-content: center;
  padding: 0;
}

.sidebar.is-rail .nav-link.is-active::before {
  left: calc(var(--space-3) * -1);
}

.nav-tooltip {
  position: fixed;
  transform: translateY(-50%);
  z-index: 60;
  padding: var(--space-1) var(--space-3);
  border-radius: var(--radius-sm);
  background: var(--color-text);
  color: var(--color-bg);
  font-size: var(--text-xs);
  font-weight: 500;
  white-space: nowrap;
  pointer-events: none;
  box-shadow: var(--shadow-md);
}

/* Backdrop: dark on mobile, invisible click-catcher for the tablet overlay */
.sidebar-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1;
  background: var(--color-overlay);
}

.sidebar-backdrop.is-clear {
  background: transparent;
}

/* Mobile: off-canvas drawer */
@media (max-width: 767px) {
  .sidebar-slot {
    position: static;
    height: 0;
  }

  .sidebar {
    position: fixed;
    z-index: 2;
    width: min(var(--sidebar-w), 86vw);
    transform: translateX(-100%);
    /* Hidden drawer must not be focusable; visibility flips after the slide-out */
    visibility: hidden;
    transition: transform var(--transition), visibility 0s linear 180ms;
  }

  .sidebar.is-open {
    transform: translateX(0);
    visibility: visible;
    transition: transform var(--transition), visibility 0s;
    box-shadow: var(--shadow-lg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .sidebar,
  .sidebar.is-open,
  .nav-link,
  .sidebar-toggle {
    transition: none;
  }
}
</style>
