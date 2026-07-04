<!--
  MapList renderer — used by plugins with `layout: "map-list"` (currently
  only the `explore-around` plugin). Displays a list of items whose
  `extra` carries `lat` / `lng` / `category` / `distance_km`, with a
  "在地图打开" link that opens the AMap marker page for the location.

  This renderer is the *list* half of the explore-around UI. The map
  itself lives in `ExploreAround.vue` (which fetches /explore/pois
  directly) — the MapList renderer is mainly for the `/plugin/explore-around`
  route driven by the article store.
-->
<template>
  <div class="map-list">
    <ul>
      <li v-for="item in data" :key="item.id" class="row">
        <span class="icon" :title="categoryOf(item)">{{ iconFor(item) }}</span>
        <div class="meta">
          <div class="line1">
            <a v-if="item.url" :href="item.url" target="_blank" rel="noopener" class="name">
              {{ item.title }}
            </a>
            <span v-else class="name">{{ item.title }}</span>
            <el-tag v-if="categoryOf(item)" size="small" type="info" effect="plain" class="cat">
              {{ categoryOf(item) }}
            </el-tag>
          </div>
          <div class="line2">
            <span v-if="addrOf(item)" class="addr" :title="addrOf(item)">
              {{ addrOf(item) }}
            </span>
            <span v-if="distanceOf(item) !== null" class="dist">
              {{ formatValue(distanceOf(item), 'distance-format') }}
            </span>
            <a
              v-if="coordOf(item)"
              :href="amapMarkerUrl(coordOf(item)!.lat, coordOf(item)!.lng, item.title)"
              target="_blank" rel="noopener"
              class="open"
            >
              在地图打开
            </a>
          </div>
        </div>
      </li>
      <li v-if="!data || data.length === 0" class="empty">
        暂无数据。点击「同步数据」从高德地图拉取周边 POI。
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { formatValue, amapMarkerUrl } from '@/utils/format'

interface Item {
  id: number
  title: string
  url?: string | null
  summary?: string | null
  extra?: Record<string, any> | null
}

defineProps<{ data: Item[] }>()

function categoryOf(it: Item): string {
  return String(it.extra?.category || '').trim()
}
function addrOf(it: Item): string {
  return String(it.extra?.address || it.summary || '').trim()
}
function coordOf(it: Item): { lat: number; lng: number } | null {
  const lat = Number(it.extra?.lat)
  const lng = Number(it.extra?.lng)
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null
  return { lat, lng }
}
function distanceOf(it: Item): number | null {
  const v = it.extra?.distance_km
  if (v === undefined || v === null) return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}
function iconFor(it: Item): string {
  const c = categoryOf(it)
  if (c.includes('餐')) return '🍴'
  if (c.includes('购')) return '🛍️'
  if (c.includes('景')) return '🏛️'
  if (c.includes('休')) return '🎢'
  if (c.includes('住')) return '🏨'
  if (c.includes('服')) return '🛎️'
  return '📍'
}
</script>

<style scoped>
.map-list ul { list-style: none; padding: 0; margin: 0; }
.row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 8px;
  border-bottom: 1px solid var(--border-color);
}
.row:hover { background: var(--bg-hover); }
.icon {
  width: 36px; height: 36px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--bg-secondary);
  border-radius: var(--radius-md, 8px);
  font-size: 18px;
}
.meta { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.line1 { display: flex; align-items: center; gap: 8px; min-width: 0; }
.line2 { display: flex; align-items: center; gap: 12px; min-width: 0; font-size: 12px; color: var(--text-secondary); }
.name {
  font-size: 14px; font-weight: 500;
  color: var(--text-primary);
  text-decoration: none;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  flex: 1; min-width: 0;
}
a.name:hover { color: var(--primary-color); }
.cat { flex-shrink: 0; }
.addr { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dist { flex-shrink: 0; font-variant-numeric: tabular-nums; }
.open { flex-shrink: 0; color: var(--primary-color); }
.empty { padding: 24px; text-align: center; color: var(--text-secondary); }
</style>
