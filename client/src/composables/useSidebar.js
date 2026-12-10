import { ref, computed, watch, onUnmounted, getCurrentInstance } from 'vue'

// Sidebar state lives at module scope so the shell, the sidebar and the
// toolbar hamburger all share one instance.
const STORAGE_KEY = 'sidebar-collapsed'

// Breakpoints: >= 1200 desktop, 768-1199 tablet (auto icon rail), < 768 mobile (drawer)
const DESKTOP_QUERY = '(min-width: 1200px)'
const TABLET_QUERY = '(min-width: 768px)'

const readPreference = () => {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === '1'
  } catch (e) {
    // localStorage can throw in private mode
    return false
  }
}

const writePreference = (value) => {
  try {
    window.localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
  } catch (e) {
    // Ignore: the preference simply won't persist
  }
}

// The saved manual choice. It only applies at desktop width.
const preferCollapsed = ref(readPreference())
const isDesktop = ref(window.matchMedia(DESKTOP_QUERY).matches)
const isTablet = ref(!isDesktop.value && window.matchMedia(TABLET_QUERY).matches)
const isMobile = computed(() => !isDesktop.value && !isTablet.value)

// Tablet: the rail temporarily expands as an overlay (no content reflow)
const isOverlayOpen = ref(false)
// Mobile: off-canvas drawer
const isMobileOpen = ref(false)

// Grid column is narrow on desktop when the saved preference says so, and
// always on tablet. The preference itself is never modified by auto-collapse.
const isCollapsed = computed(() => {
  if (isDesktop.value) return preferCollapsed.value
  return isTablet.value
})

// Visual rail state of the sidebar panel (labels hidden). On tablet the panel
// becomes full width while the overlay is open even though the column is narrow.
const isRail = computed(() => {
  if (isDesktop.value) return preferCollapsed.value
  if (isTablet.value) return !isOverlayOpen.value
  return false
})

const syncBreakpoints = () => {
  isDesktop.value = window.matchMedia(DESKTOP_QUERY).matches
  isTablet.value = !isDesktop.value && window.matchMedia(TABLET_QUERY).matches
}

// Reset transient states that don't apply at the new viewport size
watch([isDesktop, isTablet], () => {
  isOverlayOpen.value = false
  isMobileOpen.value = false
})

// Lock body scroll only while the mobile drawer is open
watch(isMobileOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

// Media query listeners are registered once for the whole app (module scope)
const desktopMql = window.matchMedia(DESKTOP_QUERY)
const tabletMql = window.matchMedia(TABLET_QUERY)
let listenersAttached = false
let consumers = 0

const attachListeners = () => {
  if (listenersAttached) return
  desktopMql.addEventListener('change', syncBreakpoints)
  tabletMql.addEventListener('change', syncBreakpoints)
  listenersAttached = true
}

const detachListeners = () => {
  if (!listenersAttached) return
  desktopMql.removeEventListener('change', syncBreakpoints)
  tabletMql.removeEventListener('change', syncBreakpoints)
  listenersAttached = false
}

export function useSidebar() {
  attachListeners()
  consumers++

  // Remove listeners when the last component using the sidebar unmounts
  if (getCurrentInstance()) {
    onUnmounted(() => {
      consumers--
      if (consumers <= 0) detachListeners()
    })
  }

  // Toggle button: desktop saves the choice, tablet toggles the overlay,
  // mobile toggles the drawer
  const toggle = () => {
    if (isDesktop.value) {
      preferCollapsed.value = !preferCollapsed.value
      writePreference(preferCollapsed.value)
    } else if (isTablet.value) {
      isOverlayOpen.value = !isOverlayOpen.value
    } else {
      isMobileOpen.value = !isMobileOpen.value
    }
  }

  // Closes the tablet overlay and the mobile drawer (route change, Esc, backdrop)
  const closeTransient = () => {
    isOverlayOpen.value = false
    isMobileOpen.value = false
  }

  const openMobile = () => {
    isMobileOpen.value = true
  }

  return {
    isDesktop,
    isTablet,
    isMobile,
    isCollapsed,
    isRail,
    isOverlayOpen,
    isMobileOpen,
    toggle,
    closeTransient,
    openMobile
  }
}
