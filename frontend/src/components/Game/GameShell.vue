<!--
  GameShell — shared chrome for all board/puzzle games.

  Wraps the per-game board in a consistent frame:
    - Title + (optional) mode/difficulty controls in the header
    - 新游戏 / 悔棋 / 虚手 action buttons
    - "已保存于 HH:mm" badge (from useGameSave's lastSavedAt)
    - Default slot: the board itself
    - Footer slot: game-specific status / score / turn indicators

  Games plug their own engine logic in via the slots; this component
  holds no game-specific state.
-->

<template>
  <div class="game-shell">
    <header class="game-header">
      <div class="title-row">
        <span v-if="icon" class="title-icon">{{ icon }}</span>
        <h2 class="title">{{ title }}</h2>
        <span v-if="savedAt" class="saved-badge" :title="`保存时间: ${savedAt}`">
          <el-icon><Check /></el-icon>
          已保存于 {{ formatTime(savedAt) }}
        </span>
        <span v-else-if="saving" class="saving-badge">
          <el-icon class="is-loading"><Loading /></el-icon>
          保存中
        </span>
      </div>

      <div class="controls">
        <el-select
          v-if="showSize"
          :model-value="size"
          @update:model-value="(v: string | number | boolean) => emit('size-change', Number(v))"
          size="default"
          style="width: 110px"
        >
          <el-option
            v-for="opt in sizeOptions"
            :key="opt"
            :label="`${opt} 路`"
            :value="opt"
          />
        </el-select>

        <el-radio-group
          v-if="showModeToggle"
          :model-value="mode ?? 'pvp'"
          @update:model-value="(v: string | number | boolean) => emit('mode-change', v as 'pvp' | 'pvai')"
          size="default"
        >
          <el-radio-button value="pvp">双人</el-radio-button>
          <el-radio-button value="pvai">人机</el-radio-button>
        </el-radio-group>

        <el-select
          v-if="showDifficulty && mode === 'pvai'"
          :model-value="difficulty ?? 'medium'"
          @update:model-value="(v: string | number | boolean) => emit('difficulty-change', v as Difficulty)"
          size="default"
          style="width: 110px"
        >
          <el-option label="简单" value="easy" />
          <el-option label="中等" value="medium" />
          <el-option label="困难" value="hard" />
        </el-select>

        <el-button
          v-if="showPass"
          :disabled="disabled"
          @click="emit('pass')"
        >虚手</el-button>

        <el-button
          v-if="showUndo"
          :disabled="disabled"
          @click="emit('undo')"
        >悔棋</el-button>

        <el-button type="primary" plain @click="emit('new-game')">
          新游戏
        </el-button>
      </div>
    </header>

    <main class="board-area">
      <slot />
    </main>

    <footer v-if="$slots.footer" class="status-footer">
      <slot name="footer" />
    </footer>
  </div>
</template>

<script setup lang="ts">
import { Check, Loading } from '@element-plus/icons-vue'

export type GameMode = 'pvp' | 'pvai'
export type Difficulty = 'easy' | 'medium' | 'hard'

defineProps<{
  title: string
  icon?: string
  mode?: GameMode | null
  difficulty?: Difficulty | null
  /** Board size (13/15/19 for gomoku, 9/13/19 for go). */
  size?: number
  /** Allowed size options. Empty array hides the size selector. */
  sizeOptions?: number[]
  showSize?: boolean
  showModeToggle?: boolean
  showDifficulty?: boolean
  showUndo?: boolean
  showPass?: boolean
  savedAt?: string | null
  saving?: boolean
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'new-game'): void
  (e: 'mode-change', mode: GameMode): void
  (e: 'difficulty-change', difficulty: Difficulty): void
  (e: 'size-change', size: number): void
  (e: 'undo'): void
  (e: 'pass'): void
}>()

/**
 * Render the save time as HH:mm in the local timezone.
 * Falls back to "刚刚" if parsing fails.
 */
function formatTime(iso: string): string {
  const d = new Date(iso)
  if (isNaN(d.getTime())) return '刚刚'
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  return `${hh}:${mm}`
}
</script>

<style scoped>
.game-shell {
  max-width: 720px;
  margin: 0 auto;
  padding: 16px 8px;
}

.game-header {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.title-icon {
  font-size: 24px;
  line-height: 1;
}

.title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--text-primary);
}

.saved-badge,
.saving-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
  color: var(--text-secondary);
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
}
.saved-badge .el-icon { color: var(--primary-color); }
.saving-badge .el-icon { color: var(--text-secondary); }

.controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.board-area {
  display: flex;
  justify-content: center;
  align-items: flex-start;
}

.status-footer {
  margin-top: 16px;
  padding: 12px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 8px);
}
</style>