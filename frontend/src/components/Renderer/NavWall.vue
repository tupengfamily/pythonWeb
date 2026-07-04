<template>
  <!--
    NavWall renders bookmarked Sites as a grid. Currently Home.vue does this;
    this renderer exists so a plugin with layout=nav-wall can drive navigation
    sites via the same plugin pipeline (e.g. an "all sites" plugin).
  -->
  <div class="nav-grid">
    <a
      v-for="item in data"
      :key="item.id"
      :href="item.url"
      target="_blank"
      rel="noopener"
      class="nav-card"
    >
      <div class="nav-icon">
        <img v-if="item.cover" :src="item.cover" :alt="item.title" />
        <span v-else>{{ item.title[0] }}</span>
      </div>
      <div class="nav-name">{{ item.title }}</div>
    </a>
    <el-empty v-if="data.length === 0" description="暂无数据" />
  </div>
</template>

<script setup lang="ts">
defineProps<{ data: any[]; plugin: any }>()
</script>

<style scoped>
.nav-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 12px;
}
.nav-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 8px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--text-primary);
  text-align: center;
  font-size: 12px;
  transition: border-color 0.15s, transform 0.15s;
}
.nav-card:hover {
  border-color: var(--primary-color);
  transform: translateY(-2px);
}
.nav-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-sm);
  background: var(--bg-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  font-size: 20px;
}
.nav-icon img { width: 100%; height: 100%; object-fit: cover; }
.nav-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}
</style>