<!--
  SitesView — list every bookmarked site on a single page.

  The previous version grouped sites into el-collapse accordion panels
  by category. Per product feedback, the user wanted the list to feel
  less nested, so the categories are now top-of-page filter chips and
  the grid below shows every matching site flat.
-->
<template>
  <div class="sites-view">
    <div class="header">
      <h2>站点收藏</h2>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>添加站点
      </el-button>
    </div>

    <div v-if="!loading && sites.length > 0" class="filter-bar">
      <el-check-tag
        v-for="c in categories"
        :key="c"
        :checked="activeCategory === c"
        @change="onCategoryClick(c)"
      >
        {{ c }} <span class="count">({{ countOf(c) }})</span>
      </el-check-tag>
    </div>

    <div v-if="loading" class="loading">
      <el-skeleton :rows="4" animated />
    </div>
    <el-empty v-else-if="sites.length === 0" description="还没有收藏任何站点" />

    <div v-else class="site-grid">
      <div v-for="site in filtered" :key="site.id" class="site-card" :class="{ favorited: site.is_favorited }">
        <a
          v-if="site.embed_mode === 'new_tab'"
          :href="site.url"
          target="_blank"
          rel="noopener"
          class="site-link"
        >
          <div class="site-icon">
            <img
              v-if="site.icon"
              :src="site.icon"
              :alt="site.name"
              @error="onIconError(site)"
            />
            <span v-else>{{ (site.name || '?').charAt(0).toUpperCase() }}</span>
          </div>
          <div class="site-meta">
            <div class="site-name">
              {{ site.name }}
              <el-tag
                v-if="site.category && site.category !== '默认'"
                size="small"
                type="info"
                effect="plain"
                class="cat-tag"
              >{{ site.category }}</el-tag>
              <el-tag v-if="(site.embed_mode as string) === 'iframe'" size="small" type="warning" effect="plain" class="cat-tag">
                内嵌
              </el-tag>
            </div>
            <div v-if="site.description" class="site-desc">{{ site.description }}</div>
          </div>
        </a>
        <router-link
          v-else
          :to="`/embed/site/${site.id}`"
          class="site-link"
        >
          <div class="site-icon">
            <img
              v-if="site.icon"
              :src="site.icon"
              :alt="site.name"
              @error="onIconError(site)"
            />
            <span v-else>{{ (site.name || '?').charAt(0).toUpperCase() }}</span>
          </div>
          <div class="site-meta">
            <div class="site-name">
              {{ site.name }}
              <el-tag
                v-if="site.category && site.category !== '默认'"
                size="small"
                type="info"
                effect="plain"
                class="cat-tag"
              >{{ site.category }}</el-tag>
              <el-tag size="small" type="warning" effect="plain" class="cat-tag">
                内嵌
              </el-tag>
            </div>
            <div v-if="site.description" class="site-desc">{{ site.description }}</div>
          </div>
        </router-link>
        <div class="site-actions">
          <el-button
            link
            size="small"
            :type="site.is_favorited ? 'danger' : 'default'"
            :title="site.is_favorited ? '取消喜欢' : '喜欢'"
            @click.stop="toggleFavorite(site)"
          >
            <el-icon><component :is="site.is_favorited ? StarFilled : Star" /></el-icon>
          </el-button>
          <el-button link size="small" @click.stop="openEdit(site)">
            <el-icon><Edit /></el-icon>
          </el-button>
          <el-button link size="small" type="danger" @click.stop="confirmDelete(site)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
      </div>
    </div>

    <!-- Edit dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="editing ? '编辑站点' : '添加站点'"
      width="520px"
      destroy-on-close
      @close="resetForm"
    >
      <el-form :model="form" label-width="80px">
        <el-form-item label="URL" required>
          <el-input
            v-model="form.url"
            placeholder="https://..."
            @blur="onUrlBlur"
            @keyup.enter="onUrlBlur"
          >
            <template #append>
              <el-button
                :icon="MagicStick"
                :loading="fetchingMeta"
                @click="onUrlBlur"
              >抓取</el-button>
            </template>
          </el-input>
          <div v-if="metaHint" class="meta-hint">{{ metaHint }}</div>
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="form.name" maxlength="64" />
        </el-form-item>
        <el-form-item label="图标URL">
          <div class="icon-row">
            <img
              v-if="form.icon"
              :src="form.icon"
              class="icon-preview"
              @error="form.icon = ''"
            />
            <el-input v-model="form.icon" placeholder="(可选,留空将自动抓取)" />
          </div>
        </el-form-item>
        <el-form-item label="分类">
          <el-input v-model="form.category" />
        </el-form-item>
        <el-form-item label="打开方式">
          <el-radio-group v-model="form.embed_mode">
            <el-radio-button label="new_tab">新页面打开</el-radio-button>
            <el-radio-button label="iframe">应用内嵌打开</el-radio-button>
          </el-radio-group>
          <div class="meta-hint">
            选择「应用内嵌」后,点击站点时会在工作台内以 iframe 形式展示(后端代理去 X-Frame-Options)
          </div>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import {
  Delete, Edit, MagicStick, Plus, Star, StarFilled,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api'
import type { Site } from '@/api'

const sites = ref<Site[]>([])
const loading = ref(false)
const activeCategory = ref<string>('全部')
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<Site | null>(null)
const fetchingMeta = ref(false)
const metaHint = ref('')
const form = ref({
  name: '',
  url: '',
  icon: '',
  category: '默认',
  description: '',
  is_favorited: false,
  embed_mode: 'new_tab' as 'new_tab' | 'iframe',
})

const categories = computed(() => {
  const set = new Set<string>(['全部'])
  for (const s of sites.value) {
    if (s.category) set.add(s.category)
  }
  return Array.from(set)
})

const filtered = computed(() => {
  if (activeCategory.value === '全部') return sites.value
  return sites.value.filter((s) => s.category === activeCategory.value)
})

function countOf(c: string): number {
  if (c === '全部') return sites.value.length
  return sites.value.filter((s) => s.category === c).length
}

function onCategoryClick(c: string) {
  activeCategory.value = c
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.listSites()
    sites.value = data
    // Retro-fill icons for already-favorited sites that lack one.
    // One at a time with a 400 ms gap so we don't hammer upstream.
    const need = data.filter((s) => s.is_favorited && !s.icon)
    if (need.length > 0) {
      let i = 0
      const tick = () => {
        if (i >= need.length) return
        const target = need[i++]
        void refreshIconFor(target.id).finally(() => setTimeout(tick, 400))
      }
      setTimeout(tick, 200)
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(site: Site) {
  editing.value = site
  form.value = {
    name: site.name,
    url: site.url,
    icon: site.icon || '',
    category: site.category,
    description: site.description || '',
    is_favorited: site.is_favorited,
    embed_mode: site.embed_mode,
  }
  dialogVisible.value = true
}

function resetForm() {
  form.value = {
    name: '', url: '', icon: '', category: '默认', description: '',
    is_favorited: false, embed_mode: 'new_tab',
  }
  metaHint.value = ''
}

async function toggleFavorite(site: Site) {
  try {
    const { data } = await api.toggleFavoriteSite(site.id)
    const i = sites.value.findIndex((s) => s.id === site.id)
    if (i >= 0) sites.value[i] = data
    ElMessage.success(data.is_favorited ? `已喜欢「${data.name}」` : `已取消喜欢`)
    // Auto-fetch the favicon if the site has no icon yet — typical for
    // sites the user added manually with a custom name and no icon.
    if (data.is_favorited && !data.icon) {
      void refreshIconFor(data.id)
    }
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  }
}

/**
 * Server-side favicon download + persist. Updates the row in-place
 * when done so the sidebar / list refresh without a full reload.
 * Best-effort — failures are silent (toast only).
 */
async function refreshIconFor(id: number) {
  try {
    const { data } = await api.refreshSiteIcon(id)
    const i = sites.value.findIndex((s) => s.id === id)
    if (i >= 0) sites.value[i] = { ...sites.value[i], icon: data.icon }
  } catch (e: any) {
    ElMessage.warning('图标抓取失败:' + (e?.response?.data?.detail || e?.message || '未知错误'))
  }
}

async function onUrlBlur() {
  const url = form.value.url.trim()
  if (!url || !/^https?:\/\//i.test(url)) return
  // Skip refetch if the user is just editing the same record.
  if (editing.value && editing.value.url === url) return
  fetchingMeta.value = true
  metaHint.value = '正在抓取标题与图标…'
  try {
    const { data } = await api.fetchSiteMeta(url)
    let filled = 0
    if (data.title && !form.value.name.trim()) {
      form.value.name = data.title
      filled++
    }
    if (data.icon && !form.value.icon.trim()) {
      form.value.icon = data.icon
      filled++
    }
    metaHint.value = filled
      ? `已自动填充 ${filled} 项(标题 / 图标)`
      : '未抓取到元数据,请手动填写'
  } catch (e: any) {
    metaHint.value = '抓取失败:请检查 URL 或网络'
  } finally {
    fetchingMeta.value = false
  }
}

function onIconError(site: Site) {
  // Server gave us a URL that no longer resolves — clear it so the
  // user sees a letter avatar instead of a broken image.
  site.icon = null
}

async function save() {
  if (!form.value.name.trim() || !form.value.url.trim()) {
    ElMessage.warning('名称和 URL 必填')
    return
  }
  saving.value = true
  try {
    if (editing.value) {
      await api.updateSite(editing.value.id, form.value)
      ElMessage.success('已更新')
    } else {
      await api.createSite(form.value)
      ElMessage.success('已添加')
    }
    dialogVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function confirmDelete(site: Site) {
  try {
    await ElMessageBox.confirm(`确定删除「${site.name}」?`, '确认', {
      type: 'warning',
    })
    await api.deleteSite(site.id)
    ElMessage.success('已删除')
    await load()
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e?.response?.data?.detail || '删除失败')
    }
  }
}

onMounted(load)
</script>

<style scoped>
.sites-view { width: 100%; }
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.header h2 { margin: 0; }

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}
.filter-bar .count {
  color: var(--text-muted);
  margin-left: 2px;
}

.loading { padding: 24px 0; }

.site-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
.site-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 14px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
  transition: border-color 0.15s, transform 0.1s;
}
.site-card:hover { border-color: var(--primary-color); }
.site-card.favorited {
  background: linear-gradient(135deg, var(--bg-card) 0%, rgba(245, 158, 11, 0.06) 100%);
  border-color: #f59e0b;
}

.site-link {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
  text-decoration: none;
  color: var(--text-primary);
}
.site-icon {
  width: 32px; height: 32px;
  border-radius: var(--radius-sm, 4px);
  background: var(--bg-secondary);
  display: flex; align-items: center; justify-content: center;
  font-size: 14px; font-weight: 600; color: var(--text-secondary);
  flex-shrink: 0;
  overflow: hidden;
}
.site-icon img {
  width: 100%; height: 100%;
  object-fit: contain;          /* keep aspect, don't crop */
  background: #fff;
}
.site-meta { flex: 1; min-width: 0; }
.site-name {
  display: flex; align-items: center; gap: 6px;
  font-size: 14px; font-weight: 500;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.cat-tag { flex-shrink: 0; }
.site-desc {
  font-size: 12px; color: var(--text-secondary);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  margin-top: 2px;
}
.site-actions {
  display: flex; gap: 0; flex-shrink: 0;
}

.icon-row { display: flex; align-items: center; gap: 8px; width: 100%; }
.icon-preview {
  width: 32px; height: 32px; flex-shrink: 0;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm, 4px);
  object-fit: contain;
  background: #fff;
}
.meta-hint {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}
</style>
