<template>
  <el-container class="app-layout">
    <div
      class="sidebar-shell"
      :style="{ width: collapsed ? '64px' : (sidebarWidth + 'px') }"
    >
      <Sidebar :collapsed="collapsed" @toggle="collapsed = !collapsed" />
      <div
        v-if="!collapsed"
        class="resize-handle"
        :title="'拖动调整侧栏宽度'"
        @mousedown="startResize"
      />
    </div>
    <el-container>
      <!--
        The top "Personal Hub / 工作台" title and the user/collapse
        affordances now live INSIDE the sidebar (per spec), so the
        el-header is empty. The right content area starts at the top of
        the viewport and pages handle their own padding.
      -->
      <el-main class="app-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useAuthStore } from '@/stores/auth'
import Sidebar from '@/components/Layout/Sidebar.vue'

const auth = useAuthStore()
const collapsed = ref(false)

const SIDEBAR_WIDTH_KEY = 'personal-hub:sidebarWidth'
const MIN_SIDEBAR_WIDTH = 200
const MAX_SIDEBAR_WIDTH = 480
const DEFAULT_SIDEBAR_WIDTH = 220

const sidebarWidth = ref<number>(
  Number(localStorage.getItem(SIDEBAR_WIDTH_KEY)) || DEFAULT_SIDEBAR_WIDTH,
)

// === Resize handle ===
let resizeStartX = 0
let resizeStartWidth = 0

function startResize(e: MouseEvent) {
  e.preventDefault()
  resizeStartX = e.clientX
  resizeStartWidth = sidebarWidth.value
  document.addEventListener('mousemove', onResizeMove)
  document.addEventListener('mouseup', endResize, { once: true })
  document.body.style.userSelect = 'none'
  document.body.style.cursor = 'col-resize'
}

function onResizeMove(e: MouseEvent) {
  const delta = e.clientX - resizeStartX
  const next = resizeStartWidth + delta
  // Clamp: must keep the bottom row's user + collapse button fully
  // visible (the avatar + name + role + caret + collapse button need
  // ~200px in the current design).
  sidebarWidth.value = Math.max(
    MIN_SIDEBAR_WIDTH,
    Math.min(next, MAX_SIDEBAR_WIDTH),
  )
}

function endResize() {
  document.removeEventListener('mousemove', onResizeMove)
  document.body.style.userSelect = ''
  document.body.style.cursor = ''
  localStorage.setItem(SIDEBAR_WIDTH_KEY, String(sidebarWidth.value))
}

onBeforeUnmount(() => {
  // Ensure we don't leak a global mouseup listener if the layout
  // unmounts mid-drag (e.g. router push away from a route that
  // embeds AppLayout).
  document.removeEventListener('mousemove', onResizeMove)
  document.body.style.userSelect = ''
  document.body.style.cursor = ''
})

// Defensive: clamp the persisted value to the current range in case
// the limit was tightened across versions.
onMounted(() => {
  sidebarWidth.value = Math.max(
    MIN_SIDEBAR_WIDTH,
    Math.min(sidebarWidth.value, MAX_SIDEBAR_WIDTH),
  )
})
</script>

<style scoped>
.app-layout {
  height: 100vh;
}
.sidebar-shell {
  position: relative;
  background: var(--bg-secondary);
  border-right: 1px solid var(--border-color);
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  /* When the user is dragging, suppress the el-aside transition so
     the sidebar tracks the mouse 1:1. */
  transition: width 0.2s;
}
.sidebar-shell:has(.resize-handle:active) {
  transition: none;
}

.resize-handle {
  position: absolute;
  top: 0; bottom: 0; right: -3px;
  width: 6px;
  cursor: col-resize;
  z-index: 10;
}
.resize-handle::after {
  content: '';
  position: absolute;
  top: 8px; bottom: 8px; left: 50%;
  width: 2px;
  background: var(--border-color);
  transform: translateX(-50%);
  transition: background 0.15s;
}
.resize-handle:hover::after { background: var(--primary-color); }

.app-main {
  background: var(--bg-primary);
  padding: 20px;
  /* Pages handle their own internal scrolling (e.g. the explore-around
     list scrolls inside its own pane rather than the page itself). */
  overflow: hidden;
}
.fade-enter-active, .fade-leave-active {
  transition: opacity 0.15s;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}
</style>
