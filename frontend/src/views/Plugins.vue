<template>
  <div class="plugins-view">
    <div class="header"><h2>插件管理</h2></div>
    <el-alert type="info" :closable="false" show-icon class="hint">
      启用插件后,其下所有启用的数据源会自动加入调度任务。
    </el-alert>
    <el-table :data="plugins" v-loading="loading" stripe>
      <el-table-column label="" width="50">
        <template #default="{ row }"><span style="font-size: 22px">{{ row.icon }}</span></template>
      </el-table-column>
      <el-table-column prop="name" label="名称" width="180" />
      <el-table-column prop="id" label="ID" width="140" />
      <el-table-column label="布局" width="100">
        <template #default="{ row }"><el-tag size="small">{{ row.layout }}</el-tag></template>
      </el-table-column>
      <el-table-column prop="source_count" label="数据源" width="100" />
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column label="启用" width="80">
        <template #default="{ row }">
          <el-switch v-model="row.enabled" @change="toggle(row)" />
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import type { Plugin } from '@/api'

const plugins = ref<Plugin[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await api.listPlugins()
    plugins.value = data
  } finally {
    loading.value = false
  }
}

async function toggle(p: Plugin) {
  try {
    await api.patchPlugin(p.id, { enabled: p.enabled })
    ElMessage.success(p.enabled ? '已启用' : '已禁用')
  } catch {
    p.enabled = !p.enabled
    ElMessage.error('切换失败')
  }
}

onMounted(load)
</script>

<style scoped>
.plugins-view { width: 100%; }
.header h2 { margin: 0 0 16px; }
.hint { margin-bottom: 16px; }
</style>