<template>
  <div class="login-bg">
    <div class="login-card">
      <h1 class="title">Personal Hub</h1>
      <p class="subtitle">单管理员个人聚合门户</p>
      <el-alert v-if="expired" type="warning" :closable="false" show-icon class="expired-alert">
        会话已过期,请重新登录
      </el-alert>
      <el-form @submit.prevent="onSubmit" :model="form" label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="form.username" prefix-icon="User" placeholder="admin" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" prefix-icon="Lock" show-password />
        </el-form-item>
        <el-button
          type="primary"
          native-type="submit"
          :loading="loading"
          class="login-btn"
          size="large"
        >
          登录
        </el-button>
      </el-form>
      <p v-if="error" class="error">{{ error }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const form = ref({ username: 'admin', password: '' })
const loading = ref(false)
const error = ref('')
const expired = computed(() => route.query.expired === '1')

async function onSubmit() {
  if (!form.value.username || !form.value.password) {
    error.value = '请输入用户名和密码'
    return
  }
  loading.value = true
  error.value = ''
  try {
    await auth.login(form.value.username, form.value.password)
    const redirect = (route.query.redirect as string) || '/'
    router.push(redirect)
  } catch (e: any) {
    error.value = e?.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-bg {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--bg-secondary), var(--bg-primary));
}
.login-card {
  width: 100%;
  max-width: 380px;
  background: var(--bg-primary);
  padding: 36px;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  border: 1px solid var(--border-color);
}
.title {
  margin: 0 0 4px;
  font-size: 24px;
  color: var(--text-primary);
}
.subtitle {
  margin: 0 0 24px;
  color: var(--text-secondary);
  font-size: 14px;
}
.expired-alert {
  margin-bottom: 16px;
}
.login-btn {
  width: 100%;
  margin-top: 8px;
}
.error {
  color: var(--el-color-danger);
  font-size: 13px;
  margin: 8px 0 0;
  text-align: center;
}
</style>