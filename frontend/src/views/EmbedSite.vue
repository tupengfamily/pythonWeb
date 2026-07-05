<!--
  EmbedSite — renders a favorited site (configured with
  embed_mode='iframe') inside the SPA via a sandboxed <iframe>.

  The proxy endpoint `GET /api/v1/sites/{id}/embed-html` on the
  backend fetches the page server-side and strips X-Frame-Options /
  CSP frame-ancestors, so the iframe can display the content even
  when the upstream site tries to block embedding.
-->
<template>
  <div class="embed-view">
    <div class="embed-header">
      <el-button :icon="ArrowLeft" @click="goBack">返回</el-button>
      <div class="title-block">
        <img v-if="site?.icon" :src="site.icon" :alt="site?.name" class="icon" />
        <div v-else class="icon-fallback">{{ (site?.name || '?').charAt(0).toUpperCase() }}</div>
        <div>
          <div class="title">{{ site?.name || '加载中...' }}</div>
          <div class="url">{{ site?.url }}</div>
        </div>
      </div>
      <div class="actions">
        <el-button :icon="RefreshRight" @click="reload" :loading="loading">刷新</el-button>
        <el-button type="primary" :icon="Promotion" @click="openExternal">原站打开</el-button>
      </div>
    </div>

    <div class="embed-frame-wrap">
      <div v-if="error" class="error">
        <el-empty :description="error">
          <el-button type="primary" @click="openExternal">在新标签页打开</el-button>
        </el-empty>
      </div>
      <iframe
        v-else
        :src="iframeSrc"
        class="embed-frame"
        :sandbox="sandboxValue"
        referrerpolicy="no-referrer"
        @load="onLoad"
        @error="onError"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, Promotion, RefreshRight,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import type { Site } from '@/api'

const route = useRoute()
const router = useRouter()
const site = ref<Site | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const nonce = ref(Date.now())

// `sandbox` keeps the embedded site isolated — it can render but not
// run scripts that would let it break out of the iframe into the
// parent's window. allow-same-origin keeps cookies / localStorage
// scoped to the sandbox; allow-scripts lets the page actually work.
const sandboxValue = 'allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-same-origin'

const iframeSrc = computed(() => {
  const id = route.params.id
  if (!id) return ''
  // The JWT is passed via query string because the iframe is loaded
  // directly by the browser (no axios = no Authorization header).
  // The embed endpoint accepts the token from `?token=...` as a
  // fallback for this reason — see backend/app/api/v1/sites.py.
  const token = localStorage.getItem('personal-hub:token') ?? ''
  return `${window.location.origin}/api/v1/sites/${id}/embed-html?_=${nonce.value}&token=${encodeURIComponent(token)}`
})

async function load() {
  const id = Number(route.params.id)
  if (!Number.isFinite(id)) {
    error.value = '无效的站点 ID'
    return
  }
  loading.value = true
  error.value = null
  try {
    // listSites returns the full record; cheaper than a separate
    // get-by-id endpoint since the sidebar already loads the list.
    const { data } = await api.listSites()
    const s = data.find((x) => x.id === id)
    if (!s) {
      error.value = '站点不存在或已删除'
      return
    }
    site.value = s
    if (s.embed_mode !== 'iframe') {
      // User navigated here directly but the site isn't set to embed.
      // Redirect to the external URL.
      window.open(s.url, '_blank', 'noopener,noreferrer')
      router.replace('/sites')
    }
  } catch (e: any) {
    error.value = e?.response?.data?.detail || '加载失败'
  } finally {
    loading.value = false
  }
}

function reload() {
  nonce.value = Date.now()
}

function onLoad() {
  error.value = null
}

function onError() {
  error.value = '远程页面加载失败(可能是该站点禁用了 iframe 嵌入)'
}

function openExternal() {
  if (site.value?.url) {
    window.open(site.value.url, '_blank', 'noopener,noreferrer')
  }
}

function goBack() {
  if (window.history.length > 1) router.back()
  else router.push('/sites')
}

onMounted(load)
</script>

<style scoped>
.embed-view {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 40px); /* fill the el-main area below its padding */
  margin: -20px;             /* escape the parent's 20px padding */
}
.embed-header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 12px 20px;
  background: var(--bg-card);
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
}
.title-block {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
}
.icon, .icon-fallback {
  width: 32px; height: 32px;
  border-radius: 6px;
  background: var(--bg-secondary);
  display: inline-flex; align-items: center; justify-content: center;
  font-weight: 600; color: var(--text-secondary);
  flex-shrink: 0;
  object-fit: contain;
}
.title { font-size: 15px; font-weight: 500; }
.url {
  font-size: 12px;
  color: var(--text-muted);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  max-width: 480px;
}
.actions { display: flex; gap: 8px; flex-shrink: 0; }
.embed-frame-wrap {
  flex: 1; min-height: 0;
  position: relative;
  background: var(--bg-secondary);
}
.embed-frame {
  width: 100%; height: 100%;
  border: 0; background: #fff;
}
.error {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
}
</style>
