<template>
  <GameShell
    title="2048"
    icon="🧩"
    :saved-at="lastSavedAt"
    :saving="isSaving"
    :show-mode-toggle="false"
    :show-difficulty="false"
    :show-undo="false"
    @new-game="onNewGame"
  >
    <p class="hint">使用方向键或滑动操作。合并相同数字,目标 2048!</p>

    <div class="board" @touchstart.passive="onTouchStart" @touchend="onTouchEnd">
      <div class="grid-bg">
        <div v-for="n in 16" :key="n" class="cell-bg" />
      </div>
      <transition-group name="tile" tag="div" class="tiles-layer">
        <div
          v-for="t in tiles"
          :key="t.id"
          class="tile"
          :class="`tile-${t.value}`"
          :style="tileStyle(t)"
        >
          {{ t.value }}
        </div>
      </transition-group>
    </div>

    <template #footer>
      <div class="scores">
        <div class="score">分数 <strong>{{ state.score }}</strong></div>
        <div class="score">最高 <strong>{{ state.best }}</strong></div>
      </div>
    </template>

    <el-dialog v-model="gameOverVisible" title="游戏结束" width="320px" :show-close="false">
      <p>最终分数: <strong>{{ state.score }}</strong></p>
      <p v-if="state.score === state.best && state.score > 0" style="color: var(--primary-color)">新纪录!</p>
      <template #footer>
        <el-button type="primary" @click="onNewGame">再来一局</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="wonVisible" title="恭喜达到 2048!" width="320px" :show-close="false">
      <p>你的分数: <strong>{{ state.score }}</strong></p>
      <template #footer>
        <el-button @click="wonVisible = false">继续</el-button>
        <el-button type="primary" @click="onNewGame">新游戏</el-button>
      </template>
    </el-dialog>
  </GameShell>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import GameShell from '@/components/Game/GameShell.vue'
import { useGameSave } from '@/composables/useGameSave'
import {
  SIZE,
  applyMove,
  createInitialState,
  newGameState,
  type Board,
  type Direction,
  type State2048,
} from './engine'

interface Tile {
  id: number
  value: number
  row: number
  col: number
}

const { state: savedState, isSaving, lastSavedAt, load, save, saveNow, clear } =
  useGameSave('2048')

// Local state (kept reactive; engine is pure).
const state = ref<State2048>(createInitialState())
const gameOverVisible = ref(false)
const wonVisible = ref(false)
const touchedWonDialog = ref(false)

let touchStartX = 0
let touchStartY = 0

const tiles = computed<Tile[]>(() => {
  const list: Tile[] = []
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      const v = state.value.board[r][c]
      if (v !== null) {
        list.push({
          // Unique per spawn so <transition-group> animates correctly.
          id: state.value.nextId * 100 + r * SIZE + c,
          value: v,
          row: r,
          col: c,
        })
      }
    }
  }
  return list
})

function tileStyle(t: Tile) {
  return { transform: `translate(${t.col * 90}px, ${t.row * 90}px)` }
}

function move(direction: Direction) {
  const result = applyMove(state.value, direction)
  if (result.moved) {
    state.value = result.state
    if (result.won && !touchedWonDialog.value) {
      touchedWonDialog.value = true
      wonVisible.value = true
    }
    if (result.gameOver) {
      gameOverVisible.value = true
    }
  }
}

async function onNewGame() {
  gameOverVisible.value = false
  wonVisible.value = false
  touchedWonDialog.value = false
  await clear()
  state.value = newGameState({ best: state.value.best })
}

function onKey(e: KeyboardEvent) {
  switch (e.key) {
    case 'ArrowLeft': e.preventDefault(); move('left'); break
    case 'ArrowRight': e.preventDefault(); move('right'); break
    case 'ArrowUp': e.preventDefault(); move('up'); break
    case 'ArrowDown': e.preventDefault(); move('down'); break
  }
}

function onTouchStart(e: TouchEvent) {
  touchStartX = e.changedTouches[0].clientX
  touchStartY = e.changedTouches[0].clientY
}
function onTouchEnd(e: TouchEvent) {
  const dx = e.changedTouches[0].clientX - touchStartX
  const dy = e.changedTouches[0].clientY - touchStartY
  if (Math.abs(dx) > Math.abs(dy)) {
    if (Math.abs(dx) > 30) move(dx > 0 ? 'right' : 'left')
  } else {
    if (Math.abs(dy) > 30) move(dy > 0 ? 'down' : 'up')
  }
}

/** Build a JSON-safe snapshot of the engine state for persistence. */
function payload() {
  return {
    mode: null as string | null,
    difficulty: null as string | null,
    state: {
      board: JSON.parse(JSON.stringify(state.value.board)) as Board,
      score: state.value.score,
      best: state.value.best,
      hasWon: state.value.hasWon,
      nextId: state.value.nextId,
    },
  }
}

/** Persist on every board/score change. Debounced inside useGameSave. */
watch([state], () => save(payload()), { deep: true })

/** Final flush when the user navigates away. */
function flushOnLeave() {
  void saveNow(payload())
}
window.addEventListener('beforeunload', flushOnLeave)
onUnmounted(() => {
  flushOnLeave()
  window.removeEventListener('beforeunload', flushOnLeave)
  window.removeEventListener('keydown', onKey)
})

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  await load()
  // Hydrate from saved state if present, otherwise start fresh.
  const blob = (savedState.value?.state ?? {}) as Partial<State2048>
  if (blob && Array.isArray(blob.board)) {
    state.value = {
      board: blob.board as Board,
      score: blob.score ?? 0,
      best: blob.best ?? 0,
      hasWon: blob.hasWon ?? false,
      nextId: blob.nextId ?? 1,
    }
    if (blob.hasWon) touchedWonDialog.value = true
  }
})
</script>

<style scoped>
.hint { font-size: 12px; color: var(--text-secondary); margin: 0 0 12px; }

.board {
  position: relative;
  width: 360px;
  height: 360px;
  background: var(--bg-secondary);
  border-radius: var(--radius-md);
  padding: 10px;
  touch-action: none;
}
.grid-bg {
  display: grid;
  grid-template-columns: repeat(4, 80px);
  grid-template-rows: repeat(4, 80px);
  gap: 10px;
  position: absolute;
  inset: 10px;
}
.cell-bg {
  background: var(--bg-primary);
  border-radius: var(--radius-sm);
}
.tiles-layer {
  position: relative;
  width: 100%;
  height: 100%;
}
.tile {
  position: absolute;
  top: 10px;
  left: 10px;
  width: 80px;
  height: 80px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 700;
  background: #eee4da;
  color: #776e65;
  transition: transform 0.15s;
}
.tile-2 { background: #eee4da; }
.tile-4 { background: #ede0c8; }
.tile-8 { background: #f2b179; color: #f9f6f2; }
.tile-16 { background: #f59563; color: #f9f6f2; }
.tile-32 { background: #f67c5f; color: #f9f6f2; }
.tile-64 { background: #f65e3b; color: #f9f6f2; }
.tile-128 { background: #edcf72; color: #f9f6f2; font-size: 24px; }
.tile-256 { background: #edcc61; color: #f9f6f2; font-size: 24px; }
.tile-512 { background: #edc850; color: #f9f6f2; font-size: 24px; }
.tile-1024 { background: #edc53f; color: #f9f6f2; font-size: 20px; }
.tile-2048 { background: #edc22e; color: #f9f6f2; font-size: 20px; box-shadow: 0 0 12px rgba(243, 215, 116, 0.5); }
.tile-enter-active { transition: transform 0.15s, opacity 0.15s; }
.tile-leave-active { transition: opacity 0.1s; }
.tile-enter-from, .tile-leave-to { opacity: 0; }

.scores { display: flex; gap: 12px; }
.score {
  background: var(--bg-secondary);
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  color: var(--text-secondary);
}
.score strong { color: var(--text-primary); font-size: 16px; }
</style>