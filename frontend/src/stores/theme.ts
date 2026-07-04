/**
 * Theme store: persist + sync theme id and primary color override.
 */
import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { api } from '@/api'
import { applyPrimaryOverride, applyThemeId } from '@/utils/primary-deriver'

const THEME_KEY = 'personal-hub:theme'
const PRIMARY_KEY = 'personal-hub:primary'

export const useThemeStore = defineStore('theme', () => {
  const themeId = ref<string>(localStorage.getItem(THEME_KEY) || 'light')
  const primaryColor = ref<string | null>(localStorage.getItem(PRIMARY_KEY) || null)

  function applyLocal() {
    applyThemeId(themeId.value)
    applyPrimaryOverride(primaryColor.value)
  }

  async function setTheme(id: string) {
    themeId.value = id
    localStorage.setItem(THEME_KEY, id)
    applyThemeId(id)
    try {
      await api.updateSettings({ theme: id })
    } catch (e) {
      // Backend failure is non-fatal
    }
  }

  async function setPrimaryColor(hex: string | null) {
    primaryColor.value = hex
    if (hex) localStorage.setItem(PRIMARY_KEY, hex)
    else localStorage.removeItem(PRIMARY_KEY)
    applyPrimaryOverride(hex)
    try {
      await api.updateSettings({ primary_color: hex })
    } catch (e) {
      // Non-fatal
    }
  }

  async function resetPrimary() {
    await setPrimaryColor(null)
  }

  async function hydrateFromBackend() {
    try {
      const { data } = await api.getSettings()
      if (data.theme && data.theme !== themeId.value) {
        themeId.value = data.theme
        localStorage.setItem(THEME_KEY, data.theme)
      }
      const incoming = data.primary_color ?? null
      if (incoming !== primaryColor.value) {
        primaryColor.value = incoming
        if (incoming) localStorage.setItem(PRIMARY_KEY, incoming)
        else localStorage.removeItem(PRIMARY_KEY)
      }
      // Apply (localStorage already had its chance)
      applyLocal()
    } catch (e) {
      // Not logged in or backend down — keep localStorage
      applyLocal()
    }
  }

  // Watch for changes and persist locally + apply
  watch([themeId, primaryColor], () => {
    applyLocal()
  })

  return {
    themeId,
    primaryColor,
    setTheme,
    setPrimaryColor,
    resetPrimary,
    hydrateFromBackend,
  }
})