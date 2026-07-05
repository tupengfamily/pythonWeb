<template>
  <div class="plugin-view">
    <div class="plugin-header">
      <div class="title-block">
        <span class="icon">{{ plugin?.icon }}</span>
        <h2>{{ plugin?.name }}</h2>
      </div>
      <div class="actions">
        <el-select
          v-if="sources.length > 0"
          v-model="selectedSource"
          placeholder="选择数据源"
          size="default"
          class="source-select"
        >
          <el-option label="全部" :value="null" />
          <el-option
            v-for="s in sources"
            :key="s.id"
            :label="s.name"
            :value="s.id"
          />
        </el-select>
        <el-button
          v-if="plugin?.refresh?.manual"
          :loading="refreshing"
          @click="manualRefresh"
        >
          <el-icon><Refresh /></el-icon>
          手动刷新
        </el-button>
      </div>
    </div>

    <p v-if="plugin?.description" class="description">{{ plugin.description }}</p>

    <div v-if="loading" class="loading">
      <el-skeleton :rows="6" animated />
    </div>

    <component
      v-else
      :is="renderer"
      :data="articles"
      :plugin="plugin"
    />

    <div v-if="articles.length > 0" class="pagination">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        @current-change="loadArticles"
        @size-change="loadArticles"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { api } from '@/api'
import type { Article, Plugin, Source } from '@/api'
import CardGrid from '@/components/Renderer/CardGrid.vue'
import ListRenderer from '@/components/Renderer/ListRenderer.vue'
import CoverList from '@/components/Renderer/CoverList.vue'
import NavWall from '@/components/Renderer/NavWall.vue'
import MapList from '@/components/Renderer/MapList.vue'
import SpotlightWall from '@/components/Renderer/SpotlightWall.vue'

const props = defineProps<{ id: string }>()

const plugin = ref<Plugin | null>(null)
const articles = ref<Article[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const sources = ref<Source[]>([])
const selectedSource = ref<number | null>(null)
const loading = ref(true)
const refreshing = ref(false)

const renderer = computed(() => {
  switch (plugin.value?.layout) {
    case 'list': return ListRenderer
    case 'cover-list': return CoverList
    case 'nav-wall': return NavWall
    case 'map-list': return MapList
    case 'spotlight-wall': return SpotlightWall
    case 'card-grid':
    default: return CardGrid
  }
})

async function loadPlugin() {
  try {
    const { data } = await api.getPlugin(props.id)
    plugin.value = data
  } catch (e) {
    console.error('Failed to load plugin', e)
  }
}

async function loadSources() {
  try {
    const { data } = await api.listSources(props.id)
    sources.value = data
  } catch (e) {
    // Plugin may have no sources
  }
}

async function loadArticles() {
  loading.value = true
  try {
    const { data } = await api.listArticles({
      plugin_id: props.id,
      source_id: selectedSource.value || undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    articles.value = data.items
    total.value = data.total
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function manualRefresh() {
  if (!sources.value.length) return
  refreshing.value = true
  try {
    for (const s of sources.value.filter(s => s.enabled)) {
      await api.refreshSource(s.id)
    }
    // Wait a moment then reload
    setTimeout(async () => {
      await loadArticles()
      refreshing.value = false
    }, 2000)
  } catch (e) {
    refreshing.value = false
    console.error(e)
  }
}

watch(() => props.id, async () => {
  page.value = 1
  selectedSource.value = null
  await Promise.all([loadPlugin(), loadSources(), loadArticles()])
})

watch(selectedSource, () => {
  page.value = 1
  loadArticles()
})

onMounted(async () => {
  await Promise.all([loadPlugin(), loadSources(), loadArticles()])
})
</script>

<style scoped>
.plugin-view {
  max-width: none;
  margin: 0 auto;
}
.plugin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  flex-wrap: wrap;
  gap: 12px;
}
.title-block {
  display: flex;
  align-items: center;
  gap: 12px;
}
.title-block h2 {
  margin: 0;
  font-size: 20px;
  color: var(--text-primary);
}
.icon {
  font-size: 24px;
}
.description {
  color: var(--text-secondary);
  margin: 0 0 16px;
  font-size: 13px;
}
.actions {
  display: flex;
  gap: 8px;
  align-items: center;
}
.source-select {
  width: 160px;
}
.loading {
  padding: 20px 0;
}
.pagination {
  margin-top: 24px;
  display: flex;
  justify-content: center;
}
</style>