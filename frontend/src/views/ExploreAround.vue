<!--
  ExploreAround — the main "周边" page. Combines:
    1. Search box — query POIs by keyword (frontend → backend → AMap API)
    2. "获取当前位置" button — uses the browser geolocation API, drops
       a distinct marker on the map at the user's location
    3. Category chip group + radius slider — filter the surrounding POIs
    4. A two-column layout: POI list (left, resizable) + AMap JS map (right)
    5. Per-row "路线" button — calls the backend's route endpoint and
       renders the polyline on the map
-->
<template>
  <div class="explore-view">
    <el-card class="controls">
      <div class="row-main">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索 POI 名称(如 故宫 / 咖啡)"
          clearable
          class="search-input"
          @keyup.enter="onSearch"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-button type="primary" :icon="Search" :loading="searching" @click="onSearch">
          搜索
        </el-button>
        <el-button :icon="Position" :loading="locating" @click="onLocate">
          获取当前位置
        </el-button>
        <el-button :icon="Refresh" :loading="syncing" @click="onSync">
          同步数据
        </el-button>
        <span class="divider" />
        <el-form-item label="纬度" class="coord-item">
          <el-input
            v-model.number="lat"
            type="number"
            step="0.000001"
            placeholder="39.9163"
            style="width: 130px"
          />
        </el-form-item>
        <el-form-item label="经度" class="coord-item">
          <el-input
            v-model.number="lng"
            type="number"
            step="0.000001"
            placeholder="116.3972"
            style="width: 130px"
          />
        </el-form-item>
        <el-form-item label="半径" class="coord-item">
          <el-select v-model="radiusKm" style="width: 100px">
            <el-option label="1 km" :value="1" />
            <el-option label="3 km" :value="3" />
            <el-option label="5 km" :value="5" />
            <el-option label="10 km" :value="10" />
          </el-select>
        </el-form-item>
        <span v-if="lat && lng" class="my-pos-inline">
          <el-icon><Aim /></el-icon>
          {{ lat?.toFixed(4) }}, {{ lng?.toFixed(4) }}
        </span>
      </div>
      <div class="cats">
        <el-check-tag
          v-for="c in CATEGORIES"
          :key="c"
          :checked="category === c"
          @change="(checked: boolean) => onCategory(c, checked)"
        >
          {{ c }}
        </el-check-tag>
      </div>
    </el-card>

    <div class="main">
      <div class="list-pane" :style="{ flexBasis: listWidthPx + 'px' }">
        <div class="list-header">
          <span>共 {{ total }} 个结果</span>
        </div>
        <ul class="poi-list">
          <li
            v-for="p in pois"
            :key="p.id"
            class="poi-row"
            :class="{ active: highlighted === p.id }"
            @click="onMarkerClick(p)"
          >
            <span class="ico">{{ iconFor(p.category) }}</span>
            <div class="meta">
              <div class="line1">
                <span class="name">{{ p.name }}</span>
                <el-tag size="small" type="info" effect="plain">{{ p.category }}</el-tag>
              </div>
              <div class="line2">
                <span v-if="p.address" class="addr">{{ p.address }}</span>
                <span v-if="p.distance_km !== null && p.distance_km !== undefined" class="dist">
                  {{ formatValue(p.distance_km, 'distance-format') }}
                </span>
                <a
                  v-if="p.lat && p.lng && lat && lng"
                  :href="amapRouteUrl(lat!, lng!, p.lat, p.lng, 'walking')"
                  target="_blank" rel="noopener"
                  class="open"
                >
                  <el-icon><Promotion /></el-icon> 路线
                </a>
                <a
                  v-if="p.lat && p.lng"
                  :href="p.map_url || amapMarkerUrl(p.lat, p.lng, p.name)"
                  target="_blank" rel="noopener" class="open"
                >
                  地图
                </a>
              </div>
            </div>
          </li>
          <li v-if="pois.length === 0 && !loading" class="empty">
            没有结果。先点击「同步数据」从高德拉取,或调整半径/类别。
          </li>
          <li v-if="loading" class="empty">查询中…</li>
        </ul>
        <div v-if="total > pageSize" class="pager">
          <el-pagination
            v-model:current-page="page"
            :total="total"
            :page-size="pageSize"
            layout="prev, pager, next"
            @current-change="onSearch"
          />
        </div>
      </div>
      <div
        class="resize-handle"
        @mousedown="startResize"
        :title="'拖动调整左右宽度'"
      />
      <div class="map-pane" :style="{ flexBasis: 0, flexGrow: 1 }">
        <div id="gaode-map" class="map" />
        <div v-if="!amapReady" class="map-loading">地图加载中…</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Aim, Position, Refresh, Search } from '@element-plus/icons-vue'
import { api } from '@/api'
import type { POI } from '@/api'
import { formatValue, amapMarkerUrl, amapRouteUrl } from '@/utils/format'
import { ensureAMap, initMap, browserLocate, type MapHandle } from '@/utils/gaode'
import { useThemeStore } from '@/stores/theme'

const CATEGORIES = ['全部', '餐饮', '购物', '景点', '休闲', '住宿', '服务', '其他']

const themeStore = useThemeStore()
const lat = ref<number | null>(39.908823)
const lng = ref<number | null>(116.397470)
const radiusKm = ref(3)
const category = ref('全部')
const loading = ref(false)
const syncing = ref(false)
const pois = ref<POI[]>([])

// Search & locate state
const searchKeyword = ref('')
const searching = ref(false)
const locating = ref(false)
const myLocationMarker = ref<any>(null)

// Left pane width (px). 30% of a typical 1440 viewport ≈ 432 — leaves the
// map with the larger 70% slice by default. The resize handle rewrites
// this in real time and persists to localStorage.
const LIST_WIDTH_KEY = 'personal-hub:explore:listWidth'
const DEFAULT_LIST_WIDTH = 420
const MIN_LIST_WIDTH = 280
const MAX_LIST_WIDTH_PCT = 0.6
const listWidthPx = ref<number>(
  Number(localStorage.getItem(LIST_WIDTH_KEY)) || DEFAULT_LIST_WIDTH,
)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const highlighted = ref<number | null>(null)
const amapReady = ref(false)

let mapHandle: MapHandle | null = null

function onCategory(c: string, checked: boolean) {
  if (!checked && category.value === c) {
    // disallow deselecting the active filter — fall back to "全部"
    category.value = '全部'
    return
  }
  category.value = c
  onSearch()
}

async function onLocate() {
  locating.value = true
  try {
    const pos = await browserLocate()
    lat.value = Number(pos.lat.toFixed(6))
    lng.value = Number(pos.lng.toFixed(6))
    ElMessage.success('已获取当前位置')
    // Drop a distinct blue marker for the user's position so it's
    // visually separate from POI results.
    dropMyLocationMarker(pos)
    mapHandle?.setCenter(pos, 14)
    await onSearch()
  } catch (e: any) {
    ElMessage.warning(e?.message || '定位失败,请手动输入经纬度或检查浏览器权限')
  } finally {
    locating.value = false
  }
}

function dropMyLocationMarker(pos: { lat: number; lng: number }) {
  if (!mapHandle || !amapReady.value) return
  const AMap = (window as any).AMap
  if (myLocationMarker.value) {
    myLocationMarker.value.setMap(null)
  }
  // Larger blue dot to stand out from POI markers.
  myLocationMarker.value = new AMap.Marker({
    position: [pos.lng, pos.lat],
    title: '我的位置',
    content: '<div class="my-loc-dot"></div>',
    offset: new AMap.Pixel(-10, -10),
  })
  myLocationMarker.value.setMap(mapHandle.map)
}

async function onSearchPOI() {
  if (!searchKeyword.value.trim()) {
    ElMessage.warning('请输入搜索关键词')
    return
  }
  if (lat.value === null || lng.value === null) {
    ElMessage.warning('请先填写或获取位置')
    return
  }
  searching.value = true
  try {
    const { data } = await api.searchPois({
      keyword: searchKeyword.value.trim(),
      lat: lat.value,
      lng: lng.value,
      radius_km: radiusKm.value,
      page_size: 20,
    })
    pois.value = data.items as any
    total.value = data.total
    highlighted.value = null
    await renderMarkers()
    if (data.items.length > 0) {
      mapHandle?.setCenter({ lat: lat.value, lng: lng.value }, 14)
    }
    ElMessage.success(`搜索到 ${data.total} 个结果`)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '搜索失败')
  } finally {
    searching.value = false
  }
}

async function onSearch() {
  if (lat.value === null || lng.value === null) {
    ElMessage.warning('请先填写经纬度')
    return
  }
  loading.value = true
  try {
    const { data } = await api.listPois({
      lat: lat.value,
      lng: lng.value,
      radius_km: radiusKm.value,
      category: category.value === '全部' ? undefined : category.value,
      page: page.value,
      page_size: pageSize.value,
    })
    pois.value = data.items
    total.value = data.total
    await renderMarkers()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '查询失败')
  } finally {
    loading.value = false
  }
}

async function onSync() {
  if (lat.value === null || lng.value === null) {
    ElMessage.warning('请先填写经纬度')
    return
  }
  syncing.value = true
  try {
    const { data: res } = await api.syncPoisFromGaode({
      lat: lat.value,
      lng: lng.value,
      radius_km: radiusKm.value,
      keywords: ['餐饮', '购物', '景点', '休闲', '住宿', '服务'],
      page_size: 20,
    })
    ElMessage.success(`同步完成:新增 ${res.added} / 更新 ${res.updated}(共拉取 ${res.fetched})`)
    await onSearch()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '同步失败,请检查 AMAP_REST_KEY')
  } finally {
    syncing.value = false
  }
}

// === Resize handle ===
let resizeStartX = 0
let resizeStartWidth = 0
let resizeMainEl: HTMLElement | null = null

function startResize(e: MouseEvent) {
  e.preventDefault()
  resizeStartX = e.clientX
  resizeStartWidth = listWidthPx.value
  resizeMainEl = (e.currentTarget as HTMLElement).parentElement
  document.addEventListener('mousemove', onResizeMove)
  document.addEventListener('mouseup', endResize, { once: true })
  // Avoid text-selection while dragging.
  document.body.style.userSelect = 'none'
  document.body.style.cursor = 'col-resize'
}

function onResizeMove(e: MouseEvent) {
  if (!resizeMainEl) return
  const mainWidth = resizeMainEl.getBoundingClientRect().width
  const delta = e.clientX - resizeStartX
  const next = resizeStartWidth + delta
  // Clamp to [MIN, MAX% of main width].
  const maxAllowed = Math.floor(mainWidth * MAX_LIST_WIDTH_PCT)
  listWidthPx.value = Math.max(MIN_LIST_WIDTH, Math.min(next, maxAllowed))
}

function endResize() {
  document.removeEventListener('mousemove', onResizeMove)
  document.body.style.userSelect = ''
  document.body.style.cursor = ''
  localStorage.setItem(LIST_WIDTH_KEY, String(listWidthPx.value))
  // Resize the AMap container to its new dimensions.
  mapHandle?.map?.resize?.()
  resizeMainEl = null
}

async function ensureMap() {
  if (mapHandle) return
  try {
    await ensureAMap()
    await nextTick()
    const container = document.getElementById('gaode-map')
    if (!container) return
    mapHandle = initMap(
      container,
      { lng: lng.value ?? 116.397470, lat: lat.value ?? 39.908823 },
      14,
      themeStore.themeId === 'dark' || themeStore.themeId === 'dark-min' ? 'dark' : 'light',
    )
    amapReady.value = true
  } catch (e: any) {
    ElMessage.warning(e?.message || '高德地图加载失败')
  }
}

async function renderMarkers() {
  if (!mapHandle || !amapReady.value) return
  mapHandle.clearMarkers()
  for (const p of pois.value) {
    if (!Number.isFinite(p.lat) || !Number.isFinite(p.lng)) continue
    mapHandle.addMarker(
      { lat: p.lat, lng: p.lng },
      {
        title: p.name,
        onClick: () => onMarkerClick(p),
      },
    )
  }
}

function onMarkerClick(p: POI) {
  highlighted.value = p.id
  mapHandle?.setCenter({ lat: p.lat, lng: p.lng }, 16)
}

function iconFor(cat: string): string {
  if (cat?.includes('餐')) return '🍴'
  if (cat?.includes('购')) return '🛍️'
  if (cat?.includes('景')) return '🏛️'
  if (cat?.includes('休')) return '🎢'
  if (cat?.includes('住')) return '🏨'
  if (cat?.includes('服')) return '🛎️'
  return '📍'
}

watch(
  () => [lat.value, lng.value] as const,
  async () => {
    if (mapHandle && lat.value !== null && lng.value !== null) {
      mapHandle.setCenter({ lat: lat.value, lng: lng.value })
    }
  },
)

onMounted(async () => {
  await ensureMap()
  // Try to use the browser's geolocation first; on denial/error fall
  // back to the configured defaults (天安门) and let the user refine.
  try {
    const pos = await browserLocate()
    lat.value = Number(pos.lat.toFixed(6))
    lng.value = Number(pos.lng.toFixed(6))
    ElMessage.success('已使用浏览器当前位置')
    mapHandle?.setCenter(pos, 14)
  } catch (e: any) {
    // Geolocation denied or unavailable — defaults stay in place; show
    // a soft prompt so the user knows they can grant access later.
    ElMessage.info('未授权定位,使用默认位置(天安门)。点击「浏览器定位」可重试')
  }
  await onSearch()
})

onBeforeUnmount(() => {
  mapHandle?.destroy()
  mapHandle = null
})
</script>

<style scoped>
.explore-view { width: 100%; }
.explore-header h2 {
  display: flex; align-items: center; gap: 8px;
  margin: 0 0 4px; font-size: 20px; color: var(--text-primary);
}
.explore-header .desc { color: var(--text-secondary); margin: 0 0 16px; font-size: 13px; }
.controls { margin-bottom: 16px; }
.cats { margin-top: 4px; display: flex; gap: 8px; flex-wrap: wrap; }
.main {
  display: flex;
  align-items: stretch;
  gap: 0;
  /* Fill the remaining viewport height below the el-header + controls
     card. The map pane consumes the rest of the height (with its own
     internal scroll-off) and the list pane scrolls internally. */
  height: calc(100vh - 56px - 40px - 24px - 70px);
  min-height: 360px;
  /* On narrow viewports, stack the list above the map. */
}
@media (max-width: 900px) {
  .main { flex-direction: column; }
}

.resize-handle {
  flex: 0 0 6px;
  margin: 0 -3px;
  cursor: col-resize;
  background: transparent;
  position: relative;
  z-index: 2;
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
.list-pane {
  flex: 0 0 auto;          /* width is set via inline style (drag-to-resize) */
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
  padding: 12px;
  display: flex; flex-direction: column;
  height: 100%;
  min-height: 0;            /* allow flex children to shrink for inner scroll */
  overflow: hidden;
}
.list-header {
  display: flex; justify-content: space-between;
  font-size: 13px; color: var(--text-secondary);
  padding-bottom: 8px; border-bottom: 1px solid var(--border-color);
}
.my-pos { display: inline-flex; align-items: center; gap: 4px; font-variant-numeric: tabular-nums; }
.poi-list { list-style: none; padding: 0; margin: 0; flex: 1; overflow-y: auto; }
.poi-row {
  display: flex; gap: 12px; align-items: flex-start;
  padding: 10px 6px; border-bottom: 1px solid var(--border-color);
  cursor: pointer;
}
.poi-row:hover { background: var(--bg-hover); }
.poi-row.active { background: var(--bg-hover); border-left: 3px solid var(--primary-color); padding-left: 3px; }
.ico {
  width: 36px; height: 36px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--bg-secondary); border-radius: var(--radius-md, 8px); font-size: 18px;
}
.meta { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.line1 { display: flex; align-items: center; gap: 8px; min-width: 0; }
.line2 { display: flex; align-items: center; gap: 12px; min-width: 0; font-size: 12px; color: var(--text-secondary); }
.name {
  font-size: 14px; font-weight: 500; color: var(--text-primary);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  flex: 1; min-width: 0;
}
.addr { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dist { flex-shrink: 0; font-variant-numeric: tabular-nums; }
.open { flex-shrink: 0; color: var(--primary-color); }
.empty { padding: 20px; text-align: center; color: var(--text-secondary); }
.pager { padding-top: 8px; display: flex; justify-content: center; }
.map-pane { position: relative; height: 100%; overflow: hidden; }
.map { width: 100%; height: 100%; border-radius: var(--radius-md, 8px); overflow: hidden; }
.map-loading {
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  background: var(--bg-secondary); border-radius: var(--radius-md, 8px); color: var(--text-secondary);
}

/* "我的位置" marker — blue dot with a soft halo. Injected via the
   AMap marker `content` option. */
:deep(.my-loc-dot) {
  width: 18px; height: 18px;
  border-radius: 50%;
  background: #409EFF;
  border: 3px solid #ffffff;
  box-shadow: 0 0 0 4px rgba(64, 158, 255, 0.3);
}

/* Single row: search + buttons + lat/lng/radius + my-pos. */
.row-main {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.search-input { flex: 1; min-width: 220px; }
.divider {
  width: 1px;
  height: 22px;
  background: var(--border-color);
  margin: 0 4px;
  flex-shrink: 0;
}
.coord-item { margin: 0; }
.coord-item :deep(.el-form-item__label) {
  font-size: 12px;
  color: var(--text-secondary);
  padding-right: 4px;
}
.coord-item :deep(.el-form-item__content) {
  margin-right: 0;
}
.my-pos-inline {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--text-secondary);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  padding: 4px 8px;
  background: var(--bg-secondary);
  border-radius: var(--radius-sm, 4px);
  margin-left: auto;
}
</style>
