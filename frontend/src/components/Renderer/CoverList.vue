<template>
  <div class="cover-list">
    <a
      v-for="item in data"
      :key="item.id"
      :href="item.url"
      target="_blank"
      rel="noopener"
      class="cover-item"
    >
      <div class="cover">
        <img v-if="item.cover" :src="item.cover" :alt="item.title" loading="lazy" />
        <span v-else class="cover-fallback">{{ item.title[0] }}</span>
      </div>
      <div class="meta">
        <div class="row1">
          <span v-if="item.rank" class="rank">#{{ item.rank }}</span>
          <h4 class="title">{{ item.title }}</h4>
        </div>
        <div v-if="item.author || item.summary" class="row2">
          <span v-if="item.author" class="author">{{ item.author }}</span>
          <span v-if="item.summary" class="summary">{{ truncate(item.summary, 80) }}</span>
        </div>
      </div>
    </a>
    <el-empty v-if="data.length === 0" description="暂无数据" />
  </div>
</template>

<script setup lang="ts">
import type { Article } from '@/api'

defineProps<{ data: Article[]; plugin: any }>()

function truncate(s: string, n: number) {
  return s.length > n ? s.slice(0, n) + '…' : s
}
</script>

<style scoped>
.cover-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.cover-item {
  display: flex;
  gap: 12px;
  padding: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--text-primary);
  transition: border-color 0.15s, transform 0.15s;
}
.cover-item:hover {
  border-color: var(--primary-color);
  transform: translateX(2px);
}
.cover {
  width: 60px;
  height: 80px;
  border-radius: var(--radius-sm);
  background: var(--bg-secondary);
  overflow: hidden;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.cover img { width: 100%; height: 100%; object-fit: cover; }
.cover-fallback { font-size: 24px; color: var(--text-secondary); }
.meta { flex: 1; min-width: 0; }
.row1 {
  display: flex;
  gap: 8px;
  align-items: baseline;
  margin-bottom: 4px;
}
.rank {
  font-size: 12px;
  color: var(--primary-color);
  font-weight: 600;
  flex-shrink: 0;
}
.title {
  font-size: 14px;
  font-weight: 500;
  margin: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.row2 {
  font-size: 12px;
  color: var(--text-secondary);
  display: flex;
  gap: 8px;
}
.author { font-weight: 500; }
.summary {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
}
</style>