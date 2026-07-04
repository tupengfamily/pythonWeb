<!--
  ArticleDetail — opened when the user clicks a card in CardGrid. Shows
  the full metadata for a single article plus a "在原站打开" button that
  jumps to the original URL in a new tab.
-->
<template>
  <div class="article-detail">
    <div class="back">
      <el-button link @click="goBack">
        <el-icon><ArrowLeft /></el-icon> 返回
      </el-button>
    </div>

    <div v-if="loading" class="loading">
      <el-skeleton :rows="6" animated />
    </div>

    <el-empty v-else-if="!article" description="文章不存在或已删除" />

    <article v-else>
      <div v-if="article.cover" class="cover">
        <img :src="article.cover" :alt="article.title" />
      </div>

      <div class="meta-row">
        <el-tag v-if="article.extra?.source_label" type="info" effect="plain">
          {{ article.extra.source_label }}
        </el-tag>
        <span v-if="article.rank" class="rank">#{{ article.rank }}</span>
        <span v-if="article.heat" class="heat">
          🔥 {{ formatValue(article.heat, 'number-format') }}
        </span>
        <span v-if="article.published_at" class="time">
          {{ formatValue(article.published_at, 'date-format') }}
        </span>
      </div>

      <h1 class="title">{{ article.title }}</h1>

      <p v-if="article.summary" class="summary">{{ article.summary }}</p>

      <div v-if="article.author" class="author">作者:{{ article.author }}</div>

      <div class="actions">
        <el-button type="primary" :icon="Link" @click="openOriginal" :disabled="!article.url">
          在原站打开
        </el-button>
        <el-button v-if="article.url" :icon="Promotion" @click="copyUrl">复制链接</el-button>
      </div>
    </article>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, Link, Promotion } from '@element-plus/icons-vue'
import { api } from '@/api'
import type { Article } from '@/api'
import { formatValue } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const article = ref<Article | null>(null)
const loading = ref(true)

async function load() {
  const id = Number(route.params.id)
  if (!Number.isFinite(id)) {
    loading.value = false
    return
  }
  loading.value = true
  try {
    const { data } = await api.getArticle(id)
    article.value = data
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/')
}

function openOriginal() {
  if (article.value?.url) window.open(article.value.url, '_blank', 'noopener')
}

async function copyUrl() {
  if (!article.value?.url) return
  try {
    await navigator.clipboard.writeText(article.value.url)
    ElMessage.success('链接已复制')
  } catch {
    ElMessage.error('复制失败')
  }
}

onMounted(load)
</script>

<style scoped>
.article-detail { max-width: 760px; margin: 0 auto; }
.back { margin-bottom: 12px; }
.loading { padding: 24px 0; }
.cover {
  width: 100%; aspect-ratio: 16/9;
  background: var(--bg-secondary); border-radius: var(--radius-md, 8px);
  overflow: hidden; margin-bottom: 16px;
}
.cover img { width: 100%; height: 100%; object-fit: cover; }
.meta-row { display: flex; gap: 12px; align-items: center; font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }
.rank { color: var(--primary-color); font-weight: 600; }
.title { font-size: 24px; margin: 0 0 12px; color: var(--text-primary); line-height: 1.35; }
.summary { color: var(--text-secondary); font-size: 14px; line-height: 1.6; margin: 0 0 16px; }
.author { font-size: 13px; color: var(--text-muted); margin-bottom: 16px; }
.actions { display: flex; gap: 8px; margin-top: 8px; }
</style>
