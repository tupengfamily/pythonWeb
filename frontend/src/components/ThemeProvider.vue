<template>
  <!-- ThemeProvider: mounted once in App.vue. Listens to theme store changes and
       injects/removes the inline primary-color style. The actual data-theme
       attribute is applied directly via the store's applyLocal. -->
</template>

<script setup lang="ts">
// No-op component — kept as an explicit mount point for future theme-related
// cross-cutting concerns (e.g. listening to prefers-color-scheme).
import { onMounted } from 'vue'
import { useThemeStore } from '@/stores/theme'

const theme = useThemeStore()

onMounted(() => {
  // Initial sync (in case main.ts didn't yet read localStorage)
  theme.hydrateFromBackend()
})
</script>