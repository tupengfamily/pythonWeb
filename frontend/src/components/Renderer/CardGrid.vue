<!--
  CardGrid renderer with two enhancements:
    1. Top "cover carousel" — first N items that have a `cover` image
       get auto-rotation via <el-carousel>. Hides entirely if no covers.
    2. "换一批" button — randomizes the list order so the same article
       can be browsed from a fresh angle.
    3. Cards now route to the article detail page (F1) instead of
       opening the original URL in a new tab.
-->
<template>
  <div class="card-grid-wrap">
    <div v-if="topSlides.length > 0" class="hero">
      <el-carousel
        :interval="5000"
        arrow="always"
        indicator-position="outside"
        height="240px"
      >
        <el-carousel-item v-for="item in topSlides" :key="`hero-${item.id}`">
          <a class="hero-card" :href="`/article/${item.id}`" @click.prevent="goDetail(item.id)">
            <img :src="item.cover || ''" :alt="item.title" />
            <div class="hero-mask">
              <h3 class="hero-title">{{ item.title }}</h3>
              <div class="hero-meta">
                <span v-if="item.extra?.source_label" class="src">
                  {{ item.extra.source_label }}
                </span>
                <span v-if="item.heat" class="heat">
                  🔥 {{ formatValue(item.heat, 'number-format') }}
                </span>
              </div>
            </div>
          </a>
        </el-carousel-item>
      </el-carousel>
    </div>

    <div class="actions">
      <span class="hint">共 {{ data.length }} 条</span>
      <el-button :icon="Refresh" size="small" @click="shuffle">换一批</el-button>
    </div>

    <div class="card-grid">
      <a
        v-for="item in ordered"
        :key="item.id"
        :href="`/article/${item.id}`"
        class="card"
        @click.prevent="goDetail(item.id)"
      >
        <div v-if="item.cover" class="cover">
          <img :src="item.cover || ''" :alt="item.title" loading="lazy" />
        </div>
        <div class="body">
          <div v-if="getCol('rank')" class="rank">#{{ item.rank || '—' }}</div>
          <h4 class="title">{{ item.title }}</h4>
          <div class="meta">
            <span v-if="getCol('heat')" class="heat">🔥 {{ formatValue(item.heat, 'number-format') }}</span>
            <span v-if="getCol('source_label') && item.extra?.source_label" class="source">
              {{ item.extra.source_label }}
            </span>
          </div>
        </div>
      </a>
      <el-empty v-if="ordered.length === 0" description="暂无数据" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'
import { formatValue } from '@/utils/format'
import type { Article } from '@/api'

const props = defineProps<{ data: Article[]; plugin: any }>()
const router = useRouter()
const seed = ref(Math.random())

const topSlides = computed(() =>
  props.data.filter((it) => !!it.cover).slice(0, 5),
)

const ordered = computed(() => {
  // Re-derive on `seed` change so the "换一批" button re-orders visibly.
  void seed.value
  const arr = [...props.data]
  arr.sort(() => Math.random() - 0.5)
  return arr
})

function getCol(key: string) {
  return true  // MVP: show all defined columns
}

function shuffle() {
  seed.value = Math.random()
}

function goDetail(id: number) {
  router.push(`/article/${id}`)
}
</script>

<style scoped>
.card-grid-wrap { display: flex; flex-direction: column; gap: 16px; }
.hero { border-radius: var(--radius-md, 8px); overflow: hidden; }
.hero-card {
  display: block; position: relative; width: 100%; height: 240px;
  text-decoration: none; color: #fff; overflow: hidden;
}
.hero-card img { width: 100%; height: 100%; object-fit: cover; }
.hero-mask {
  position: absolute; left: 0; right: 0; bottom: 0;
  padding: 12px 16px; background: linear-gradient(180deg, transparent, rgba(0,0,0,0.7));
}
.hero-title { margin: 0 0 4px; font-size: 18px; }
.hero-meta { display: flex; gap: 12px; font-size: 13px; opacity: 0.85; }
.actions {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 13px; color: var(--text-secondary);
}
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}
.card {
  display: flex; flex-direction: column;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  overflow: hidden;
  text-decoration: none; color: var(--text-primary);
  transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
}
.card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: var(--primary-color);
}
.cover {
  width: 100%; aspect-ratio: 16/9;
  background: var(--bg-secondary); overflow: hidden;
}
.cover img { width: 100%; height: 100%; object-fit: cover; }
.body { padding: 12px; flex: 1; display: flex; flex-direction: column; gap: 6px; }
.rank { font-size: 12px; color: var(--primary-color); font-weight: 600; }
.title {
  font-size: 14px; font-weight: 500; margin: 0; line-height: 1.4;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden;
}
.meta {
  display: flex; gap: 8px; font-size: 12px; color: var(--text-secondary);
  margin-top: auto;
}
.heat, .source { display: inline-flex; align-items: center; }
</style>
