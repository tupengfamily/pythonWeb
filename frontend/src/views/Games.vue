<template>
  <div class="games-view">
    <h2>游戏</h2>
    <div v-if="games.length === 0" class="empty">
      <el-empty description="暂无游戏" />
    </div>
    <div v-else class="game-grid">
      <router-link
        v-for="g in games"
        :key="g.id"
        :to="`/games/${g.id}`"
        class="game-card"
      >
        <div class="game-icon">{{ g.icon }}</div>
        <div class="game-name">{{ g.name }}</div>
        <div v-if="g.description" class="game-desc">{{ g.description }}</div>
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api } from '@/api'
import type { Game } from '@/api'

const games = ref<Game[]>([])

onMounted(async () => {
  try {
    const { data } = await api.listGames()
    games.value = data
  } catch (e) {
    console.error(e)
  }
})
</script>

<style scoped>
.games-view { width: 100%; }
h2 { margin: 0 0 16px; }
.game-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}
.game-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 24px 16px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--text-primary);
  text-align: center;
  transition: transform 0.15s, border-color 0.15s;
}
.game-card:hover {
  transform: translateY(-2px);
  border-color: var(--primary-color);
}
.game-icon {
  font-size: 40px;
}
.game-name {
  font-weight: 500;
  font-size: 14px;
}
.game-desc {
  font-size: 12px;
  color: var(--text-secondary);
}
.empty { padding: 40px 0; }
</style>