<template>
  <div class="game-2048">
    <div class="header">
      <h2>2048</h2>
      <div class="scores">
        <div class="score">分数 <strong>{{ score }}</strong></div>
        <div class="score">最高 <strong>{{ best }}</strong></div>
      </div>
    </div>
    <p class="hint">使用方向键或滑动操作。合并相同数字,目标 2048!</p>

    <div class="board" @touchstart="onTouchStart" @touchend="onTouchEnd">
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

    <div class="actions">
      <el-button type="primary" @click="newGame">
        <el-icon><Refresh /></el-icon>新游戏
      </el-button>
    </div>

    <el-dialog v-model="gameOverVisible" title="游戏结束" width="320px" :show-close="false">
      <p>最终分数: <strong>{{ score }}</strong></p>
      <p v-if="score === best && score > 0" style="color: var(--primary-color)">新纪录!</p>
      <template #footer>
        <el-button type="primary" @click="newGame">再来一局</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="wonVisible" title="恭喜达到 2048!" width="320px" :show-close="false">
      <p>你的分数: <strong>{{ score }}</strong></p>
      <template #footer>
        <el-button @click="wonVisible = false">继续</el-button>
        <el-button type="primary" @click="newGame">新游戏</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

interface Tile {
  id: number
  value: number
  row: number
  col: number
  merged?: boolean
}

const SIZE = 4
const STORAGE_KEY = 'personal-hub:game:2048:best'

const board = ref<(number | null)[][]>(
  Array.from({ length: SIZE }, () => Array(SIZE).fill(null)),
)
const score = ref(0)
const best = ref(parseInt(localStorage.getItem(STORAGE_KEY) || '0'))
const nextId = ref(1)
const gameOverVisible = ref(false)
const wonVisible = ref(false)
const hasWon = ref(false)
let touchStartX = 0
let touchStartY = 0

const tiles = computed<Tile[]>(() => {
  const list: Tile[] = []
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      const v = board.value[r][c]
      if (v !== null) list.push({ id: nextId.value + r * SIZE + c, value: v, row: r, col: c })
    }
  }
  return list
})

function tileStyle(t: Tile) {
  return {
    transform: `translate(${t.col * 90}px, ${t.row * 90}px)`,
  }
}

function spawnTile() {
  const empty: [number, number][] = []
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (board.value[r][c] === null) empty.push([r, c])
    }
  }
  if (empty.length === 0) return
  const [r, c] = empty[Math.floor(Math.random() * empty.length)]
  board.value[r][c] = Math.random() < 0.9 ? 2 : 4
}

function newGame() {
  board.value = Array.from({ length: SIZE }, () => Array(SIZE).fill(null))
  score.value = 0
  hasWon.value = false
  spawnTile()
  spawnTile()
  gameOverVisible.value = false
  wonVisible.value = false
}

function move(direction: 'left' | 'right' | 'up' | 'down') {
  const rotated = rotateBoard(board.value, direction)
  const result = slideRow(rotated)
  const newBoard = rotateBoardBack(result.board, direction)
  if (!boardsEqual(newBoard, board.value)) {
    board.value = newBoard
    score.value += result.scoreGained
    if (score.value > best.value) {
      best.value = score.value
      localStorage.setItem(STORAGE_KEY, String(best.value))
    }
    spawnTile()
    if (result.hasWon && !hasWon.value) {
      hasWon.value = true
      wonVisible.value = true
    }
    if (isGameOver(board.value)) {
      gameOverVisible.value = true
    }
  }
}

function rotateBoard(b: (number | null)[][], dir: string): (number | null)[][] {
  const n = SIZE
  const nb: (number | null)[][] = Array.from({ length: n }, () => Array(n).fill(null))
  if (dir === 'left') return b.map(row => [...row])
  if (dir === 'right') return b.map(row => [...row].reverse())
  if (dir === 'up') {
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) nb[c][r] = b[r][c]
    return nb
  }
  if (dir === 'down') {
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) nb[c][n - 1 - r] = b[r][c]
    return nb
  }
  return b
}

function rotateBoardBack(b: (number | null)[][], dir: string): (number | null)[][] {
  const n = SIZE
  const nb: (number | null)[][] = Array.from({ length: n }, () => Array(n).fill(null))
  if (dir === 'left') return b
  if (dir === 'right') return b.map(row => [...row].reverse())
  if (dir === 'down') {
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) nb[n - 1 - c][r] = b[r][c]
    return nb
  }
  if (dir === 'up') {
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) nb[c][r] = b[r][n - 1 - c]
    return nb
  }
  return b
}

function slideRow(b: (number | null)[][]): { board: (number | null)[][]; scoreGained: number; hasWon: boolean } {
  let scoreGained = 0
  let hasWon = false
  const nb: (number | null)[][] = b.map(row => {
    const arr = (row.filter(v => v !== null) as number[])
    const merged: number[] = []
    let i = 0
    while (i < arr.length) {
      if (i + 1 < arr.length && arr[i] === arr[i + 1]) {
        const v = arr[i] * 2
        merged.push(v)
        scoreGained += v
        if (v === 2048) hasWon = true
        i += 2
      } else {
        merged.push(arr[i])
        i += 1
      }
    }
    while (merged.length < SIZE) merged.push(null as never)
    return merged
  })
  return { board: nb, scoreGained, hasWon }
}

function boardsEqual(a: (number | null)[][], b: (number | null)[][]) {
  for (let r = 0; r < SIZE; r++) for (let c = 0; c < SIZE; c++) {
    if (a[r][c] !== b[r][c]) return false
  }
  return true
}

function isGameOver(b: (number | null)[][]) {
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (b[r][c] === null) return false
      if (c + 1 < SIZE && b[r][c] === b[r][c + 1]) return false
      if (r + 1 < SIZE && b[r][c] === b[r + 1][c]) return false
    }
  }
  return true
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
  touchStartX = e.touches[0].clientX
  touchStartY = e.touches[0].clientY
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

onMounted(() => {
  window.addEventListener('keydown', onKey)
  newGame()
})
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<style scoped>
.game-2048 { max-width: 420px; margin: 0 auto; user-select: none; }
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
h2 { margin: 0; }
.scores { display: flex; gap: 12px; }
.score {
  background: var(--bg-secondary);
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  color: var(--text-secondary);
}
.score strong { color: var(--text-primary); font-size: 16px; }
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

.actions { margin-top: 16px; text-align: center; }
</style>