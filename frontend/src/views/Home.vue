<template>
  <div class="home">
    <h2>欢迎使用 Personal Hub</h2>
    <p class="subtitle">这里是导航墙 — 所有收藏的站点都在这里</p>

    <div v-if="loading" class="loading">
      <el-skeleton :rows="6" animated />
    </div>

    <template v-else>
      <el-empty
        v-if="sites.length === 0"
        description="还没有收藏任何站点"
      >
        <el-button type="primary" @click="$router.push('/sites')">去添加</el-button>
      </el-empty>

      <div v-else class="nav-grid">
        <a
          v-for="site in sites"
          :key="site.id"
          :href="site.url"
          target="_blank"
          rel="noopener"
          class="nav-card"
        >
          <div class="nav-icon">
            <img
              v-if="site.icon"
              :src="site.icon"
              :alt="site.name"
              @error="site.icon = null"
            />
            <span v-else>{{ (site.name || '?').charAt(0).toUpperCase() }}</span>
          </div>
          <div class="nav-meta">
            <div class="nav-name">
              {{ site.name }}
              <el-tag
                v-if="site.category && site.category !== '默认'"
                size="small"
                type="info"
                effect="plain"
                class="cat-tag"
              >{{ site.category }}</el-tag>
            </div>
            <div v-if="site.description" class="nav-desc">{{ site.description }}</div>
          </div>
        </a>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '@/api'
import type { Site } from '@/api'

const sites = ref<Site[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    // Use the flat list — categorization is now surfaced as a tag
    // on each card, mirroring the SitesView page.
    const { data } = await api.listSites()
    sites.value = data
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.home {
  width: 100%;
}
.subtitle {
  color: var(--text-secondary);
  margin: 0 0 24px;
}
.nav-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
}
.nav-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--text-primary);
  transition: transform 0.15s, box-shadow 0.15s, border-color 0.15s;
}
.nav-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
  border-color: var(--primary-color);
}
.nav-icon {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-sm);
  background: var(--bg-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
  font-size: 14px; font-weight: 600; color: var(--text-secondary);
}
.nav-icon img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  background: #fff;
}
.nav-meta {
  flex: 1;
  min-width: 0;
}
.nav-name {
  display: flex; align-items: center; gap: 6px;
  font-weight: 500;
  font-size: 14px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.cat-tag { flex-shrink: 0; }
.nav-desc {
  font-size: 12px;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-top: 2px;
}
.loading {
  padding: 20px 0;
}
</style>