import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/api'

interface UserInfo {
  id: number
  username: string
}

const AVATAR_KEY = 'personal-hub:avatar'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem('personal-hub:token'))
  const refreshToken = ref<string | null>(localStorage.getItem('personal-hub:refresh'))
  const user = ref<UserInfo | null>(null)
  // Custom avatar image (data URL) — set by the user from the dropdown
  // menu. Survives across reloads but is cleared on logout.
  const avatar = ref<string | null>(localStorage.getItem(AVATAR_KEY))

  const isAuthenticated = computed(() => !!token.value)

  async function login(username: string, password: string) {
    const { data } = await api.login(username, password)
    token.value = data.access_token
    refreshToken.value = data.refresh_token
    user.value = data.user
    localStorage.setItem('personal-hub:token', data.access_token)
    localStorage.setItem('personal-hub:refresh', data.refresh_token)
  }

  async function fetchMe() {
    const { data } = await api.me()
    user.value = data
  }

  async function refreshTokens() {
    if (!refreshToken.value) throw new Error('no refresh token')
    const { data } = await api.refresh(refreshToken.value)
    token.value = data.access_token
    refreshToken.value = data.refresh_token
    user.value = data.user
    localStorage.setItem('personal-hub:token', data.access_token)
    localStorage.setItem('personal-hub:refresh', data.refresh_token)
  }

  function setAvatar(dataUrl: string | null) {
    avatar.value = dataUrl
    if (dataUrl) {
      localStorage.setItem(AVATAR_KEY, dataUrl)
    } else {
      localStorage.removeItem(AVATAR_KEY)
    }
  }

  function logout() {
    token.value = null
    refreshToken.value = null
    user.value = null
    // Keep the avatar across sessions — the user picks it once and it's
    // theirs. Uncomment the next two lines if you'd rather wipe it on
    // logout.
    // avatar.value = null
    // localStorage.removeItem(AVATAR_KEY)
  }

  return {
    token,
    refreshToken,
    user,
    avatar,
    isAuthenticated,
    login,
    fetchMe,
    refreshTokens,
    setAvatar,
    logout,
  }
})