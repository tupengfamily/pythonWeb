<!--
  SpotlightWall renderer (hot-news-spotlight spec).

  Three sections, top to bottom:
    1. Hero carousel — first ≤5 articles that have a `cover` image.
    2. Top-3 featured row — enlarged titles, fire badge, full summary
       (no line-clamp truncation).
    3. Compact grid — remaining items, summary clamped to 2 lines with
       a "暂无摘要" placeholder when null.

  Click any card or hero slide → router push to /article/:id.
-->
<template>
  <div class="spotlight-wrap">
    <div v-if="topSlides.length > 0" class="hero">
      <el-carousel
        :interval="5000"
        arrow="always"
        indicator-position="outside"
        height="260px"
      >
        <el-carousel-item v-for="item in topSlides" :key="`hero-${item.id}`">
          <a
            class="hero-card"
            :href="`/article/${item.id}`"
            @click.prevent="goDetail(item.id)"
          >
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

    <section v-if="top3.length > 0" class="top3">
      <a
        v-for="item in top3"
        :key="`top-${item.id}`"
        class="top3-card"
        :href="`/article/${item.id}`"
        @click.prevent="goDetail(item.id)"
      >
        <div class="top3-rank">#{{ item.rank || '—' }}</div>
        <div class="top3-body">
          <h3 class="top3-title">
            <span class="flame" aria-hidden="true">🔥</span>
            {{ item.title }}
          </h3>
          <p v-if="item.summary" class="top3-summary">{{ item.summary }}</p>
          <p v-else class="top3-summary placeholder">暂无摘要</p>
          <div class="top3-meta">
            <span v-if="item.heat" class="heat">
              {{ formatValue(item.heat, 'number-format') }}
            </span>
            <span v-if="item.extra?.source_label" class="src">
              {{ item.extra.source_label }}
            </span>
          </div>
        </div>
      </a>
    </section>

    <section class="grid">
      <a
        v-for="item in rest"
        :key="`g-${item.id}`"
        class="card"
        :href="`/article/${item.id}`"
        @click.prevent="goDetail(item.id)"
      >
        <div v-if="item.cover" class="cover">
          <img :src="item.cover || ''" :alt="item.title" loading="lazy" />
        </div>
        <div class="body">
          <div v-if="getCol('rank')" class="rank">#{{ item.rank || '—' }}</div>
          <h4 class="title">{{ item.title }}</h4>
          <p v-if="item.summary" class="summary">{{ item.summary }}</p>
          <p v-else class="summary placeholder">暂无摘要</p>
          <div class="meta">
            <span v-if="getCol('heat') && item.heat" class="heat">
              🔥 {{ formatValue(item.heat, 'number-format') }}
            </span>
            <span
              v-if="getCol('source_label') && item.extra?.source_label"
              class="source"
            >
              {{ item.extra.source_label }}
            </span>
          </div>
        </div>
      </a>
      <el-empty v-if="data.length === 0" description="暂无数据" />
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { formatValue } from '@/utils/format'
import type { Article } from '@/api'

const props = defineProps<{ data: Article[]; plugin: any }>()
const router = useRouter()

const topSlides = computed(() =>
  props.data.filter((it) => !!it.cover).slice(0, 5),
)

const top3 = computed(() =>
  props.data
    .filter((it) => typeof it.rank === 'number' && it.rank >= 1 && it.rank <= 3)
    .slice(0, 3),
)

const rest = computed(() => {
  const topIds = new Set([
    ...topSlides.value.map((x) => x.id),
    ...top3.value.map((x) => x.id),
  ])
  return props.data.filter((it) => !topIds.has(it.id))
})

function getCol(key: string) {
  // MVP: SpotlightWall renders a fixed shape regardless of plugin.columns.
  // We keep the column-resolution hook so a future enhancement can
  // honor plugin.columns without rewriting the template.
  return true
}

function goDetail(id: number) {
  router.push(`/article/${id}`)
}
</script>

<style scoped>
.spotlight-wrap {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.hero {
  border-radius: var(--radius-md, 8px);
  overflow: hidden;
}
.hero-card {
  display: block;
  position: relative;
  width: 100%;
  height: 260px;
  text-decoration: none;
  color: #fff;
  overflow: hidden;
}
.hero-card img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.hero-mask {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 14px 18px;
  background: linear-gradient(180deg, transparent, rgba(0, 0, 0, 0.72));
}
.hero-title {
  margin: 0 0 6px;
  font-size: 20px;
  line-height: 1.3;
}
.hero-meta {
  display: flex;
  gap: 12px;
  font-size: 13px;
  opacity: 0.85;
}

/* top-3 row: 1 col on mobile, 3 cols on ≥900px */
.top3 {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}
@media (min-width: 900px) {
  .top3 {
    grid-template-columns: repeat(3, 1fr);
  }
}
.top3-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px 16px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--primary-color);
  border-radius: var(--radius-md, 8px);
  text-decoration: none;
  color: var(--text-primary);
  transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
}
.top3-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}
.top3-rank {
  font-size: 14px;
  color: var(--primary-color);
  font-weight: 700;
  letter-spacing: 0.5px;
}
.top3-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0;
  line-height: 1.35;
}
.top3-title .flame {
  margin-right: 4px;
}
.top3-summary {
  margin: 4px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-secondary);
}
.top3-summary.placeholder {
  color: var(--text-muted);
  font-style: italic;
}
.top3-meta {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 6px;
}
.top3-meta .heat {
  color: var(--primary-color);
  font-weight: 600;
}

/* compact grid */
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
}
.card {
  display: flex;
  flex-direction: column;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
  overflow: hidden;
  text-decoration: none;
  color: var(--text-primary);
  transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
}
.card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: var(--primary-color);
}
.cover {
  width: 100%;
  aspect-ratio: 16 / 9;
  background: var(--bg-secondary);
  overflow: hidden;
}
.cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.body {
  padding: 12px;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.rank {
  font-size: 12px;
  color: var(--primary-color);
  font-weight: 600;
}
.title {
  font-size: 14px;
  font-weight: 500;
  margin: 0;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.summary {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.summary.placeholder {
  color: var(--text-muted);
  font-style: italic;
}
.meta {
  display: flex;
  gap: 8px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: auto;
}
.heat,
.source {
  display: inline-flex;
  align-items: center;
}
</style>