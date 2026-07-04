<template>
  <div class="settings-view">
    <h2>系统设置</h2>

    <el-tabs v-model="activeTab">
      <!-- ============ 通用 ============ -->
      <el-tab-pane label="通用" name="general">
        <el-card>
          <el-form label-width="140px">
            <el-form-item label="时区">
              <el-input v-model="form.timezone" placeholder="IANA 时区,如 Asia/Shanghai" />
            </el-form-item>
            <el-form-item label="调度器">
              <el-switch v-model="form.scheduler_enabled" @change="saveSettings" />
              <span style="margin-left: 8px; color: var(--text-secondary)">
                关闭后所有数据源定时抓取暂停
              </span>
            </el-form-item>
            <el-form-item label="文章保留天数">
              <el-input-number v-model="form.article_retention_days" :min="1" :max="3650" @change="saveSettings" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveSettings" :loading="saving">保存</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-tab-pane>

      <!-- ============ 外观 ============ -->
      <el-tab-pane label="外观" name="appearance">
        <el-card>
          <h3>主题</h3>
          <div class="theme-grid">
            <div
              v-for="t in themes"
              :key="t.id"
              class="theme-card"
              :class="{ active: themeStore.themeId === t.id }"
              @click="setTheme(t.id)"
            >
              <div class="preview" :data-theme-preview="t.id"></div>
              <div class="info">
                <div class="name">{{ t.name }}</div>
                <div class="desc">{{ t.description }}</div>
              </div>
            </div>
          </div>

          <el-divider />

          <h3>主色覆盖</h3>
          <p class="hint">选择自定义主色,ElementPlus 9 阶亮度自动派生</p>
          <div class="primary-row">
            <el-color-picker v-model="primaryHex" @change="onPrimaryChange" />
            <el-button @click="resetPrimary">恢复预设</el-button>
            <span class="current">当前: {{ themeStore.primaryColor || '使用主题默认' }}</span>
          </div>
        </el-card>
      </el-tab-pane>

      <!-- ============ 账号 ============ -->
      <el-tab-pane label="账号" name="account">
        <el-card>
          <el-form :model="passwordForm" label-width="120px" @submit.prevent="changePassword">
            <el-form-item label="旧密码">
              <el-input v-model="passwordForm.old" type="password" show-password />
            </el-form-item>
            <el-form-item label="新密码">
              <el-input v-model="passwordForm.new" type="password" show-password />
              <span style="margin-left: 8px; font-size: 12px; color: var(--text-secondary)">
                至少 8 位
              </span>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" native-type="submit" :loading="changing">
                修改密码
              </el-button>
              <span style="margin-left: 12px; font-size: 12px; color: var(--text-secondary)">
                修改后所有已签发 token 立即失效
              </span>
            </el-form-item>
          </el-form>
        </el-card>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '@/api'
import { useThemeStore } from '@/stores/theme'
import type { Theme } from '@/api'

const themeStore = useThemeStore()
const route = useRoute()
const activeTab = ref(typeof route.query.tab === 'string' ? route.query.tab : 'general')

const form = reactive({
  timezone: 'Asia/Shanghai',
  scheduler_enabled: true,
  article_retention_days: 30,
})
const saving = ref(false)

const themes = ref<Theme[]>([])
const primaryHex = ref<string | null>(themeStore.primaryColor)

const passwordForm = reactive({ old: '', new: '' })
const changing = ref(false)

async function loadSettings() {
  try {
    const { data } = await api.getSettings()
    Object.assign(form, data)
  } catch (e) {
    console.error(e)
  }
}

async function loadThemes() {
  try {
    const { data } = await api.listThemes()
    themes.value = data
  } catch (e) {
    console.error(e)
  }
}

async function saveSettings() {
  saving.value = true
  try {
    await api.updateSettings({ ...form })
    ElMessage.success('已保存')
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

async function setTheme(id: string) {
  await themeStore.setTheme(id)
  ElMessage.success('主题已切换')
}

async function onPrimaryChange(hex: string | null) {
  await themeStore.setPrimaryColor(hex)
}

async function resetPrimary() {
  primaryHex.value = null
  await themeStore.resetPrimary()
  ElMessage.success('已恢复')
}

async function changePassword() {
  if (passwordForm.new.length < 8) {
    ElMessage.warning('新密码至少 8 位')
    return
  }
  changing.value = true
  try {
    await api.changePassword(passwordForm.old, passwordForm.new)
    ElMessage.success('密码已修改,请重新登录')
    setTimeout(() => {
      window.location.href = '/login?expired=1'
    }, 1500)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '修改失败')
  } finally {
    changing.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadSettings(), loadThemes()])
})
</script>

<style scoped>
.settings-view { width: 100%; }
h2 { margin: 0 0 16px; }
h3 { margin: 0 0 12px; font-size: 16px; }
.hint { color: var(--text-secondary); font-size: 13px; margin: 0 0 12px; }

.theme-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.theme-card {
  border: 2px solid var(--border-color);
  border-radius: var(--radius-md);
  overflow: hidden;
  cursor: pointer;
  transition: border-color 0.15s, transform 0.15s;
}
.theme-card:hover {
  transform: translateY(-2px);
  border-color: var(--primary-color);
}
.theme-card.active {
  border-color: var(--primary-color);
  box-shadow: 0 0 0 2px var(--primary-color-light-9);
}
.preview {
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  position: relative;
}
.preview[data-theme-preview="light"] { background: #ffffff; color: #409EFF; }
.preview[data-theme-preview="dark"] { background: #18181b; color: #60a5fa; }
.preview[data-theme-preview="light-min"] { background: #ffffff; color: #18181b; }
.preview[data-theme-preview="dark-min"] { background: #0a0a0a; color: #fafafa; }
.preview[data-theme-preview="blue-pro"] { background: #f0f5ff; color: #1e40af; }
.info {
  padding: 10px;
  background: var(--bg-card);
}
.info .name {
  font-size: 14px;
  font-weight: 500;
}
.info .desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.primary-row {
  display: flex;
  align-items: center;
  gap: 12px;
}
.current {
  font-size: 13px;
  color: var(--text-secondary);
}
</style>