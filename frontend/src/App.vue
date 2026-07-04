<template>
  <router-view />
  <ThemeProvider />
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/stores/theme'
import ThemeProvider from '@/components/ThemeProvider.vue'

const auth = useAuthStore()
const theme = useThemeStore()

onMounted(async () => {
  // Hydrate theme from backend (after localStorage instant apply)
  try {
    await theme.hydrateFromBackend()
  } catch (e) {
    // Ignore — localStorage already applied
  }
  if (auth.isAuthenticated) {
    try {
      await auth.fetchMe()
    } catch (e) {
      // Token expired; interceptor handles redirect
    }
  }
})
</script>

<style>
#app-loading { display: none; }
</style>