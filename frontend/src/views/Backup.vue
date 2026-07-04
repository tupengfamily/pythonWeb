<template>
  <div class="backup-view">
    <h2>备份与恢复</h2>

    <el-row :gutter="16">
      <el-col :span="12">
        <el-card>
          <template #header><span>导出</span></template>
          <p>导出全部配置与历史数据为 JSON 文件。</p>
          <p class="hint">导出文件不含图片二进制,封面/图标均为 URL。</p>
          <el-button type="primary" @click="exportData" :loading="exporting">
            <el-icon><Download /></el-icon>一键导出
          </el-button>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card>
          <template #header><span>导入</span></template>
          <p>上传之前导出的 JSON 备份文件。</p>
          <p class="hint">导入前建议先查看变更预览。导入不会覆盖账号。</p>
          <el-upload
            :auto-upload="false"
            :limit="1"
            accept=".json"
            :on-change="handleFile"
            :show-file-list="false"
          >
            <el-button>
              <el-icon><Upload /></el-icon>选择文件
            </el-button>
          </el-upload>
          <div v-if="previewResult" class="preview">
            <h4>变更预览</h4>
            <ul>
              <li v-for="(counts, key) in previewResult" :key="key">
                <strong>{{ key }}:</strong>
                <span v-for="(v, k) in counts" :key="k" class="count-chip">
                  {{ k }}={{ v }}
                </span>
              </li>
            </ul>
            <el-button type="primary" @click="confirmImport" :loading="importing">
              确认导入
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Download, Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { api } from '@/api'

const exporting = ref(false)
const importing = ref(false)
const previewResult = ref<any>(null)
const pendingData = ref<any>(null)

async function exportData() {
  exporting.value = true
  try {
    const resp = await api.exportBackup()
    const url = window.URL.createObjectURL(new Blob([resp.data]))
    const link = document.createElement('a')
    link.href = url
    const cd = resp.headers['content-disposition'] || ''
    const match = cd.match(/filename="?([^";]+)"?/)
    link.download = match?.[1] || `personal-hub-backup-${Date.now()}.json`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.URL.revokeObjectURL(url)
    ElMessage.success('导出成功')
  } catch (e: any) {
    ElMessage.error('导出失败')
  } finally {
    exporting.value = false
  }
}

async function handleFile(file: any) {
  const reader = new FileReader()
  reader.onload = async (e) => {
    try {
      const data = JSON.parse(e.target?.result as string)
      pendingData.value = data
      const { data: preview } = await api.previewImport(data)
      previewResult.value = preview
      ElMessage.info('已生成变更预览,请确认后导入')
    } catch (err) {
      ElMessage.error('文件解析失败,请确认是合法 JSON 备份')
    }
  }
  reader.readAsText(file.raw)
}

async function confirmImport() {
  if (!pendingData.value) return
  importing.value = true
  try {
    const { data } = await api.importBackup(pendingData.value)
    ElMessage.success('导入成功')
    previewResult.value = null
    pendingData.value = null
    console.log('Import result', data)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    importing.value = false
  }
}
</script>

<style scoped>
.backup-view { width: 100%; }
h2 { margin: 0 0 16px; }
.hint {
  font-size: 12px;
  color: var(--text-secondary);
  margin: 4px 0 12px;
}
.preview {
  margin-top: 16px;
  padding: 12px;
  background: var(--bg-secondary);
  border-radius: var(--radius-sm);
}
.preview h4 { margin: 0 0 8px; font-size: 13px; }
.preview ul { list-style: none; padding: 0; margin: 0 0 12px; font-size: 13px; }
.preview li { padding: 4px 0; }
.count-chip {
  display: inline-block;
  margin-left: 8px;
  padding: 1px 8px;
  background: var(--bg-primary);
  border-radius: var(--radius-sm);
  font-size: 12px;
  color: var(--text-secondary);
}
</style>