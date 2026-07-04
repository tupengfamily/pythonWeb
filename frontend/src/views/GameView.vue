<template>
  <div class="game-view">
    <router-link to="/games" class="back-link">
      <el-icon><ArrowLeft /></el-icon> 返回游戏列表
    </router-link>
    <component :is="gameComponent" v-if="gameComponent" />
    <el-empty v-else description="游戏加载失败或不存在" />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, defineAsyncComponent } from 'vue'
import { ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const props = defineProps<{ id: string }>()
const gameComponent = ref<any>(null)

async function loadGame(id: string) {
  gameComponent.value = null
  try {
    gameComponent.value = defineAsyncComponent(
      () => import(`@/views/games/${id}/index.vue`).catch(() => {
        ElMessage.error(`游戏 ${id} 不存在`)
        return Promise.reject(new Error('Game not found'))
      }),
    )
  } catch (e) {
    console.error(e)
  }
}

watch(() => props.id, loadGame, { immediate: true })
</script>

<style scoped>
.game-view { max-width: 800px; margin: 0 auto; }
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--text-secondary);
  text-decoration: none;
  margin-bottom: 16px;
  font-size: 14px;
}
.back-link:hover { color: var(--primary-color); }
</style>