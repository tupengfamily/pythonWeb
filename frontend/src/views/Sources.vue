<template>
  <div class="sources-view">
    <div class="header">
      <h2>数据源</h2>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon>添加数据源
      </el-button>
    </div>

    <el-alert type="info" :closable="false" show-icon class="hint">
      所有数据源仅抓取元数据(标题/封面/链接/热度),点击跳转到原站消费。
      创建 HTML/API 自定义类型需确认风险提示。
    </el-alert>

    <el-table :data="sources" v-loading="loading" stripe>
      <el-table-column prop="name" label="名称" width="180" />
      <el-table-column prop="plugin_id" label="归属插件" width="120" />
      <el-table-column prop="key" label="Key" width="120" />
      <el-table-column prop="type" label="类型" width="80">
        <template #default="{ row }">
          <el-tag size="small">{{ row.type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="刷新间隔" width="120">
        <template #default="{ row }">
          <span v-if="row.refresh_interval_seconds > 0">
            {{ Math.round(row.refresh_interval_seconds / 60) }} 分钟
          </span>
          <span v-else style="color: var(--text-secondary)">仅手动</span>
        </template>
      </el-table-column>
      <el-table-column label="最近状态" width="120">
        <template #default="{ row }">
          <el-tag v-if="row.last_status === 'success'" type="success" size="small">成功</el-tag>
          <el-tooltip v-else-if="row.last_status === 'failed' && row.last_error" :content="row.last_error" placement="top">
            <el-tag type="danger" size="small">失败</el-tag>
          </el-tooltip>
          <el-tag v-else size="small" type="info">未运行</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="启用" width="80">
        <template #default="{ row }">
          <el-switch v-model="row.enabled" @change="toggleEnabled(row)" />
        </template>
      </el-table-column>
      <el-table-column label="失败兜底" width="100">
        <template #default="{ row }">
          <el-tooltip
            v-if="row.type === 'html' || row.type === 'api'"
            content="连续失败 2 次后自动用 playwright 抓取"
            placement="top"
          >
            <el-tag
              :type="row.fallback_enabled === false ? 'info' : 'warning'"
              size="small"
            >
              {{ row.fallback_enabled === false ? '关闭' : '开启' }}
            </el-tag>
          </el-tooltip>
          <span v-else style="color: var(--text-muted)">—</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" link @click="triggerRefresh(row)" :loading="row.refreshing">
            <el-icon><Refresh /></el-icon>刷新
          </el-button>
          <el-button size="small" link @click="openEdit(row)">
            <el-icon><Edit /></el-icon>编辑
          </el-button>
          <el-button size="small" link type="danger" @click="confirmDelete(row)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑数据源' : '添加数据源'" width="600px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="归属插件" required>
          <el-select v-model="form.plugin_id" :disabled="!!editing">
            <el-option v-for="p in plugins" :key="p.id" :label="`${p.icon} ${p.name}`" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Key" required>
          <el-input v-model="form.key" :disabled="!!editing" placeholder="例如 zhihu-hot" />
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="类型" required>
          <el-select v-model="form.type">
            <el-option label="RSS" value="rss" />
            <el-option label="API" value="api" />
            <el-option label="HTML (CSS)" value="html" />
            <el-option label="自定义" value="custom" />
          </el-select>
        </el-form-item>
        <el-form-item label="刷新间隔(秒)">
          <el-input-number v-model="form.refresh_interval_seconds" :min="0" :max="86400" :step="60" />
          <span style="margin-left: 8px; color: var(--text-secondary); font-size: 12px;">0 = 仅手动</span>
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.enabled" />
        </el-form-item>
        <el-form-item v-if="form.type === 'html' || form.type === 'api'" label="失败兜底">
          <el-switch
            v-model="form.fallback_enabled"
            active-text="自动降级到 playwright"
            inactive-text="关闭"
          />
          <span style="margin-left: 8px; color: var(--text-secondary); font-size: 12px;">
            连续失败 2 次后自动切换(需要后端安装 playwright)
          </span>
        </el-form-item>
        <el-form-item label="Config (JSON)">
          <el-input v-model="configText" type="textarea" :rows="8" placeholder='{"url": "https://..."}' />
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
import { ref, onMounted } from 'vue'
import { Plus, Refresh, Edit, Delete } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '@/api'
import type { Source, Plugin } from '@/api'

const sources = ref<(Source & { refreshing?: boolean })[]>([])
const plugins = ref<Plugin[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const saving = ref(false)
const editing = ref<Source | null>(null)
const configText = ref('{}')
const form = ref({
  plugin_id: '', key: '', name: '', type: 'rss',
  config: {} as Record<string, any>,
  enabled: false, refresh_interval_seconds: 0,
  fallback_enabled: true,
})

async function load() {
  loading.value = true
  try {
    const [{ data: src }, { data: pls }] = await Promise.all([
      api.listSources(),
      api.listPlugins(),
    ])
    sources.value = src
    plugins.value = pls
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = {
    plugin_id: plugins.value[0]?.id || '',
    key: '', name: '', type: 'rss',
    config: {}, enabled: false, refresh_interval_seconds: 0,
    fallback_enabled: true,
  }
  configText.value = '{}'
  dialogVisible.value = true
}

function openEdit(s: Source) {
  editing.value = s
  form.value = {
    plugin_id: s.plugin_id,
    key: s.key,
    name: s.name,
    type: s.type,
    config: s.config || {},
    enabled: s.enabled,
    refresh_interval_seconds: s.refresh_interval_seconds,
    fallback_enabled: s.fallback_enabled !== false,
  }
  configText.value = JSON.stringify(s.config || {}, null, 2)
  dialogVisible.value = true
}

async function save() {
  // Risk acknowledgment for html/custom
  if (!editing.value && (form.value.type === 'html' || form.value.type === 'custom')) {
    try {
      await ElMessageBox.confirm(
        '抓取自定义类型可能涉及版权与反爬风险,需你自行承担责任。是否继续?',
        '风险提示',
        { type: 'warning', confirmButtonText: '我已知晓风险,继续', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
  }

  let parsed: any = {}
  try {
    parsed = JSON.parse(configText.value || '{}')
  } catch {
    ElMessage.error('Config 不是合法 JSON')
    return
  }

  saving.value = true
  try {
    const payload = { ...form.value, config: parsed }
    if (editing.value) {
      await api.updateSource(editing.value.id, payload)
      ElMessage.success('已更新')
    } else {
      await api.createSource(payload)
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

async function toggleEnabled(s: any) {
  try {
    await api.updateSource(s.id, { enabled: s.enabled })
    ElMessage.success(s.enabled ? '已启用' : '已禁用')
  } catch (e: any) {
    s.enabled = !s.enabled
    ElMessage.error('切换失败')
  }
}

async function triggerRefresh(s: any) {
  s.refreshing = true
  try {
    await api.refreshSource(s.id)
    ElMessage.success('已加入抓取队列')
  } catch (e: any) {
    ElMessage.error('触发失败')
  } finally {
    setTimeout(() => { s.refreshing = false }, 2000)
  }
}

async function confirmDelete(s: Source) {
  try {
    await ElMessageBox.confirm(`确定删除「${s.name}」?`, '确认', { type: 'warning' })
    await api.deleteSource(s.id)
    ElMessage.success('已删除')
    await load()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

onMounted(load)
</script>

<style scoped>
.sources-view { width: 100%; }
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.header h2 { margin: 0; }
.hint { margin-bottom: 16px; }
</style>