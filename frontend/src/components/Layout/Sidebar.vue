<!--
  Sidebar — three sections:
    1. Top:    "工作台" title (Personal Hub) with logo dot
    2. Middle: scrollable menu
    3. Bottom: user info (left) + collapse toggle (right)
-->
<template>
  <div class="sidebar">
    <div class="sidebar-top" :class="{ collapsed }">
      <div class="logo-mark">
        <!-- Inline SVG logo: stacked cards with a sparkle — reads as
             "personal hub / collection" without depending on a font or
             external image. -->
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          <defs>
            <linearGradient id="logo-grad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#6366f1" />
              <stop offset="100%" stop-color="#06b6d4" />
            </linearGradient>
          </defs>
          <rect x="3" y="3" width="13" height="13" rx="3" fill="url(#logo-grad)" />
          <rect x="8" y="8" width="13" height="13" rx="3" fill="url(#logo-grad)" opacity="0.55" />
          <circle cx="17.5" cy="6.5" r="2" fill="#fde68a" />
        </svg>
      </div>
      <span v-if="!collapsed" class="brand">工作台</span>
    </div>

    <el-menu
      class="sidebar-menu"
      :class="{ 'sidebar-menu--collapsed': collapsed }"
      :default-active="activePath"
      :default-openeds="defaultOpenedGroups"
      :collapse="collapsed"
      :collapse-transition="false"
      background-color="transparent"
      text-color="var(--text-secondary)"
      active-text-color="#ffffff"
      router
      unique-opened
    >
      <el-menu-item index="/">
        <el-icon><HomeFilled /></el-icon>
        <template #title>首页</template>
      </el-menu-item>

      <!-- Content plugins promoted to top-level menu items.
           The `explore-around` plugin has its own dedicated view/route
           and is added below as a hard-coded entry, so it's filtered
           out here to avoid duplicate menu items. -->
      <el-menu-item
        v-for="p in plugins.filter(p => p.id !== 'explore-around')"
        :key="p.id"
        :index="`/plugin/${p.id}`"
      >
        <span class="plugin-icon">{{ p.icon }}</span>
        <template #title>
          <span class="plugin-name">{{ p.name }}</span>
          <span v-if="p.source_count > 1" class="plugin-badge">{{ p.source_count }}</span>
        </template>
      </el-menu-item>

      <el-sub-menu index="sites-group">
        <template #title>
          <el-icon><Collection /></el-icon>
          <span>站点收藏</span>
          <el-badge
            v-if="favoriteSites.length > 0"
            :value="favoriteSites.length"
            class="group-badge"
          />
        </template>
        <el-menu-item
          v-for="s in favoriteSites"
          :key="`fav-${s.id}`"
          :index="s.embed_mode === 'iframe' ? `/embed/site/${s.id}` : '/sites'"
          @click="onFavClick($event, s)"
        >
          <span class="plugin-icon fav-icon-wrap">
            <img v-if="s.icon" :src="s.icon" :alt="s.name" class="fav-icon" />
            <span v-else>{{ (s.name || '?').charAt(0).toUpperCase() }}</span>
          </span>
          <template #title>
            <span class="plugin-name">{{ s.name }}</span>
            <el-tag
              v-if="s.embed_mode === 'iframe'"
              size="small"
              type="warning"
              effect="plain"
              class="cat-tag-inline"
            >内嵌</el-tag>
          </template>
        </el-menu-item>
        <el-menu-item
          v-if="favoriteSites.length > 0"
          :key="'fav-divider'"
          disabled
          class="fav-divider"
        >
          <span class="divider-line" />
        </el-menu-item>
        <el-menu-item index="/sites" :key="'manage'">
          <el-icon><Setting /></el-icon>
          <template #title>管理站点</template>
        </el-menu-item>
      </el-sub-menu>
      <el-menu-item index="/sources">
        <el-icon><DataAnalysis /></el-icon>
        <template #title>数据源</template>
      </el-menu-item>
      <el-menu-item index="/plugins">
        <el-icon><Grid /></el-icon>
        <template #title>插件管理</template>
      </el-menu-item>

      <el-sub-menu index="games-group">
        <template #title>
          <el-icon><Cpu /></el-icon>
          <span>游戏</span>
        </template>
        <el-menu-item
          v-for="g in games"
          :key="g.id"
          :index="`/games/${g.id}`"
        >
          <span class="plugin-icon">{{ g.icon }}</span>
          <template #title>{{ g.name }}</template>
        </el-menu-item>
        <el-menu-item v-if="games.length === 0" index="/games" disabled>
          <template #title>
            <span style="color: var(--text-secondary); opacity: 0.6">暂无游戏</span>
          </template>
        </el-menu-item>
      </el-sub-menu>

      <el-menu-item index="/settings">
        <el-icon><Setting /></el-icon>
        <template #title>设置</template>
      </el-menu-item>
      <el-menu-item index="/explore-around">
        <el-icon><Location /></el-icon>
        <template #title>周边</template>
      </el-menu-item>
      <el-menu-item index="/todos">
        <el-icon><List /></el-icon>
        <template #title>待办</template>
      </el-menu-item>
      <el-menu-item index="/backup">
        <el-icon><Folder /></el-icon>
        <template #title>备份</template>
      </el-menu-item>
    </el-menu>

    <div class="sidebar-bottom">
      <el-dropdown v-if="auth.user" trigger="click" @command="onUserMenu" class="user-block">
        <div class="user">
          <el-avatar :size="28" class="avatar" :src="auth.avatar || ''">
            <template v-if="!auth.avatar">{{ (auth.user.username || '?').charAt(0).toUpperCase() }}</template>
          </el-avatar>
          <span v-if="!collapsed" class="user-meta">
            <span class="name">{{ auth.user.username }}</span>
            <span class="role">管理员</span>
          </span>
        </div>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item @click.stop="triggerAvatarUpload">
              <el-icon><Picture /></el-icon>
              {{ auth.avatar ? '更换头像' : '上传头像' }}
            </el-dropdown-item>
            <el-dropdown-item
              v-if="auth.avatar"
              command="reset-avatar"
              divided
            >
              <el-icon><Delete /></el-icon> 恢复默认头像
            </el-dropdown-item>
            <el-dropdown-item command="change-password" divided>
              <el-icon><Lock /></el-icon> 修改密码
            </el-dropdown-item>
            <el-dropdown-item command="settings" divided>
              <el-icon><Setting /></el-icon> 系统设置
            </el-dropdown-item>
            <el-dropdown-item command="logout" divided>
              <el-icon><SwitchButton /></el-icon> 退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <!-- Hidden file input used by the avatar upload action. -->
      <input
        ref="avatarFileInput"
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        style="display: none"
        @change="onAvatarFileChange"
      />

      <el-button
        link
        class="collapse-btn"
        :title="collapsed ? '展开侧栏' : '收起侧栏'"
        @click="$emit('toggle')"
      >
        <el-icon>
          <component :is="collapsed ? Expand : Fold" />
        </el-icon>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Collection,
  Cpu,
  DataAnalysis,
  Delete,
  Expand,
  Folder,
  Fold,
  Grid,
  HomeFilled,
  List,
  Location,
  Lock,
  Picture,
  Setting,
  SwitchButton,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import type { Plugin, Game } from '@/api'
import { useAuthStore } from '@/stores/auth'

defineProps<{ collapsed: boolean }>()
defineEmits<{ (e: 'toggle'): void }>()

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const plugins = ref<Plugin[]>([])
const games = ref<Game[]>([])
// "Loved" sites — loaded on mount and refreshed whenever the user
// navigates to a page that might have toggled the flag.
const favoriteSites = ref<import('@/api').Site[]>([])

const activePath = computed(() => route.path)

// Auto-open relevant sub-menus based on the current route so the user
// always sees which item corresponds to where they are.
const defaultOpenedGroups = computed<string[]>(() => {
  const out: string[] = []
  if (route.path.startsWith('/games') || route.path === '/games') {
    out.push('games-group')
  }
  if (
    route.path === '/sites' ||
    route.path.startsWith('/embed/site/') ||
    favoriteSites.value.some(
      (s) => s.embed_mode === 'iframe' && route.path === `/embed/site/${s.id}`,
    )
  ) {
    out.push('sites-group')
  }
  return out
})

async function loadFavorites() {
  try {
    const { data } = await api.listFavoriteSites()
    favoriteSites.value = data
  } catch (e) {
    /* silent */
  }
}

/**
 * Favorite-site click handler. Two modes:
 *   - iframe: navigate to /embed/site/:id (in-app renderer)
 *   - new_tab: open the URL in a new browser tab so we don't navigate
 *     the SPA shell (the user expects a real page in a new tab).
 * Without this handler, the el-menu's `router` integration would push
 * the index string as a route and the user would land on the
 * /sites page instead of the site itself.
 */
function onFavClick(e: MouseEvent, s: import('@/api').Site) {
  if (s.embed_mode === 'iframe') {
    router.push(`/embed/site/${s.id}`)
    return
  }
  // Block the el-menu's default router push for new_tab items.
  e.preventDefault?.()
  e.stopPropagation?.()
  window.open(s.url, '_blank', 'noopener,noreferrer')
}

function onUserMenu(command: string) {
  if (command === 'logout') {
    auth.logout()
    router.push('/login')
    return
  }
  if (command === 'reset-avatar') {
    auth.setAvatar(null)
    ElMessage.success('已恢复默认头像')
    return
  }
  router.push({
    path: '/settings',
    query: { tab: command === 'change-password' ? 'account' : 'general' },
  })
}

// === Custom avatar upload ===
const avatarFileInput = ref<HTMLInputElement | null>(null)

function triggerAvatarUpload() {
  avatarFileInput.value?.click()
}

function onAvatarFileChange(e: Event) {
  const target = e.target as HTMLInputElement
  const file = target.files?.[0]
  // Reset the input so re-selecting the same file fires `change` again.
  target.value = ''
  if (!file) return
  if (file.size > 2 * 1024 * 1024) {
    ElMessage.warning('头像大小请控制在 2 MB 以内')
    return
  }
  if (!/^image\/(png|jpe?g|webp|gif)$/.test(file.type)) {
    ElMessage.warning('仅支持 PNG / JPEG / WebP / GIF')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    // Downscale large images so we don't bloat localStorage.
    shrinkToDataUrl(reader.result as string, 256).then((dataUrl) => {
      try {
        auth.setAvatar(dataUrl)
        ElMessage.success('头像已更新')
      } catch (err: any) {
        ElMessage.error('保存失败:' + (err?.message || '可能超出 localStorage 限额'))
      }
    })
  }
  reader.onerror = () => ElMessage.error('读取图片失败')
  reader.readAsDataURL(file)
}

function shrinkToDataUrl(
  dataUrl: string,
  maxSide: number,
): Promise<string> {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => {
      const max = Math.max(img.width, img.height)
      if (max <= maxSide) {
        resolve(dataUrl)
        return
      }
      const scale = maxSide / max
      const w = Math.round(img.width * scale)
      const h = Math.round(img.height * scale)
      const canvas = document.createElement('canvas')
      canvas.width = w
      canvas.height = h
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        resolve(dataUrl)
        return
      }
      ctx.drawImage(img, 0, 0, w, h)
      resolve(canvas.toDataURL('image/png'))
    }
    img.onerror = () => resolve(dataUrl)
    img.src = dataUrl
  })
}

onMounted(async () => {
  try {
    const { data } = await api.listPlugins()
    plugins.value = data
  } catch (e) {
    /* silent */
  }
  try {
    const { data } = await api.listGames()
    games.value = data
  } catch (e) {
    /* silent */
  }
  loadFavorites()
})

// Refresh the "loved" list whenever the route changes — the Sites
// view may have toggled flags while the sidebar wasn't watching.
watch(() => route.fullPath, () => loadFavorites())
</script>

<style scoped>
.sidebar {
  height: 100%;
  display: flex;
  flex-direction: column;
}

/* === Top: brand === */
.sidebar-top {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px 12px;
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
  overflow: hidden;
  white-space: nowrap;
}
.sidebar-top.collapsed {
  justify-content: center;
  padding: 14px 0 12px;
  gap: 0;
}
.logo-mark {
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.1));
}
.logo-mark svg { display: block; }
.brand {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: 0.3px;
}

/* === Middle: menu === */
.sidebar-menu {
  flex: 1;
  min-height: 0;
  border-right: none !important;
  padding: 8px 4px;
  overflow-y: auto;
  overflow-x: hidden;
}
.sidebar-menu :deep(.el-menu) {
  border-right: none;
}

/* Icon + name + badge layout (per-row) */
.plugin-icon {
  width: 20px;
  display: inline-block;
  text-align: center;
  font-size: 16px;
  margin-right: 6px;
}
.plugin-name {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.plugin-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 6px;
  margin-left: 8px;
  border-radius: 9px;
  background: var(--bg-primary);
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 500;
  line-height: 1;
  flex-shrink: 0;
}

/* Small icon next to "站点收藏" (loved-site submenu entries).
   The wrapper behaves like a regular plugin-icon (inline-block 20px
   wide with a 16x16 image inside) so the favicon shows fully
   without being cropped. */
.fav-icon-wrap {
  width: 20px; height: 20px; line-height: 20px;
  display: inline-flex; align-items: center; justify-content: center;
  margin-right: 6px;
  vertical-align: middle;
}
.fav-icon {
  width: 16px; height: 16px;
  object-fit: contain;
  background: #fff;
  border-radius: 2px;
  display: block;
}
.cat-tag-inline {
  flex-shrink: 0;
  margin-left: 4px;
  font-size: 10px !important;
  height: 16px !important;
  line-height: 16px !important;
  padding: 0 4px !important;
}

/* Thin separator above the "管理站点" entry. The el-menu-item is
   `disabled` so it doesn't take focus, and we override the default
   hover/cursor to look like a static divider line. */
.fav-divider :deep(.el-menu-item) {
  height: 1px;
  min-height: 1px;
  padding: 0 !important;
  margin: 6px 12px;
  background: var(--border-color);
  cursor: default;
}
.fav-divider :deep(.el-menu-item:hover) {
  background: var(--border-color) !important;
}
.fav-divider :deep(.el-tooltip__trigger) {
  display: none;
}

/* Hover */
.sidebar-menu :deep(.el-menu-item:hover),
.sidebar-menu :deep(.el-sub-menu__title:hover) {
  background-color: var(--bg-hover) !important;
  color: var(--text-primary) !important;
}
.sidebar-menu :deep(.el-menu-item.is-active) {
  background-color: var(--primary-color) !important;
  color: #ffffff !important;
}
.sidebar-menu.el-menu--collapse :deep(.el-menu-item),
.sidebar-menu.el-menu--collapse :deep(.el-sub-menu__title) {
  padding: 0 16px !important;
}

/* === Bottom: user + collapse === */
.sidebar-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 10px 10px 12px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-secondary);
  flex-shrink: 0;
  gap: 4px;
}
.user-block { flex: 1; min-width: 0; }
.user-block :deep(.el-dropdown__caret-button) { display: none; }
.user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 6px;
  border-radius: var(--radius-sm, 4px);
  cursor: pointer;
  transition: background 0.15s;
  overflow: hidden;
  min-width: 0;
  flex: 1;
}
.user:hover {
  background: var(--bg-hover, rgba(0, 0, 0, 0.04));
}
.avatar {
  background: var(--primary-color);
  color: #fff;
  font-weight: 600;
  flex-shrink: 0;
}
.avatar :deep(img) {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.user-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
}
.user-meta .name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-meta .role {
  font-size: 11px;
  color: var(--text-muted);
}

/* Collapsed state: hide user-meta, center the avatar. The flex
   container of `.user` keeps the avatar visible even at 64px width. */
.sidebar-menu--collapsed ~ .sidebar-bottom .user-meta { display: none; }
.sidebar-menu--collapsed ~ .sidebar-bottom .user {
  justify-content: center;
  padding: 4px 0;
  gap: 0;
}
.sidebar-menu--collapsed ~ .sidebar-bottom .collapse-btn {
  margin-right: 4px;
}
.collapse-btn {
  font-size: 16px;
  color: var(--text-secondary);
  padding: 6px;
  flex-shrink: 0;
}
.collapse-btn:hover { color: var(--primary-color); }
</style>
