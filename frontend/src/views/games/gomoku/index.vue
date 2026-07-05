<template>
  <GameShell
    title="五子棋"
    icon="⚫"
    :mode="mode"
    :difficulty="difficulty"
    :size="boardSize"
    :size-options="[13, 15, 19]"
    :show-size="true"
    :saved-at="lastSavedAt"
    :saving="isSaving"
    :show-mode-toggle="true"
    :show-difficulty="true"
    :show-undo="true"
    :disabled="aiThinking"
    @new-game="onNewGame"
    @mode-change="onModeChange"
    @difficulty-change="onDifficultyChange"
    @size-change="onSizeChange"
    @undo="onUndo"
  >
    <!-- Toolbar above the board: coord toggle + help -->
    <div class="board-toolbar">
      <el-checkbox v-model="showCoords" size="small">显示坐标</el-checkbox>
      <el-button link size="small" @click="rulesVisible = true">
        <el-icon><QuestionFilled /></el-icon>
        规则说明
      </el-button>
    </div>

    <div class="board-wrap">
      <svg
        :viewBox="`0 0 ${svgSize} ${svgSize}`"
        class="board"
        :class="{ disabled: aiThinking || state.gameOver }"
        preserveAspectRatio="xMidYMid meet"
        @click="onBoardClick"
        @mousemove="onBoardHover"
        @mouseleave="hoverCell = null"
      >
        <defs>
          <!-- Wood-grain background gradient -->
          <linearGradient id="gomoku-board-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e6c089" />
            <stop offset="50%" stop-color="#d9a866" />
            <stop offset="100%" stop-color="#c89858" />
          </linearGradient>
          <!-- Subtle grain noise overlay -->
          <filter id="gomoku-grain" x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="3" />
            <feColorMatrix values="0 0 0 0 0.3
                                   0 0 0 0 0.2
                                   0 0 0 0 0.1
                                   0 0 0 0.06 0" />
            <feComposite in2="SourceGraphic" operator="in" />
          </filter>
          <!-- Black stone gradient (subtle highlight at top-left) -->
          <radialGradient id="gomoku-stone-black" cx="35%" cy="30%" r="65%">
            <stop offset="0%" stop-color="#5a5a5a" />
            <stop offset="50%" stop-color="#2a2a2a" />
            <stop offset="100%" stop-color="#000" />
          </radialGradient>
          <!-- White stone gradient -->
          <radialGradient id="gomoku-stone-white" cx="35%" cy="30%" r="65%">
            <stop offset="0%" stop-color="#ffffff" />
            <stop offset="60%" stop-color="#e8e6e0" />
            <stop offset="100%" stop-color="#a8a59c" />
          </radialGradient>
          <!-- Stone drop shadow -->
          <filter id="gomoku-shadow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur in="SourceAlpha" stdDeviation="1.2" />
            <feOffset dx="0.5" dy="1.5" result="off" />
            <feComponentTransfer><feFuncA type="linear" slope="0.5" /></feComponentTransfer>
            <feMerge><feMergeNode /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        <!-- Background -->
        <rect x="0" y="0" :width="svgSize" :height="svgSize" fill="url(#gomoku-board-bg)" />
        <rect x="0" y="0" :width="svgSize" :height="svgSize" fill="url(#gomoku-board-bg)" filter="url(#gomoku-grain)" />

        <!-- Grid lines -->
        <g class="grid">
          <line
            v-for="i in SIZE"
            :key="`h${i}`"
            :x1="margin"
            :y1="margin + (i - 1) * cell"
            :x2="svgSize - margin"
            :y2="margin + (i - 1) * cell"
          />
          <line
            v-for="i in SIZE"
            :key="`v${i}`"
            :x1="margin + (i - 1) * cell"
            :y1="margin"
            :x2="margin + (i - 1) * cell"
            :y2="svgSize - margin"
          />
        </g>

        <!-- Outer border (slightly thicker) -->
        <rect
          :x="margin - 4"
          :y="margin - 4"
          :width="(SIZE - 1) * cell + 8"
          :height="(SIZE - 1) * cell + 8"
          fill="none"
          stroke="#4a3520"
          stroke-width="1.5"
        />

        <!-- Star points (天元 + 4 corners) -->
        <g class="stars">
          <circle
            v-for="(s, i) in starPoints"
            :key="i"
            :cx="margin + s[1] * cell"
            :cy="margin + s[0] * cell"
            :r="3.5"
          />
        </g>

        <!-- Coordinate labels -->
        <g v-if="showCoords" class="coords">
          <text
            v-for="i in SIZE"
            :key="`col-${i}`"
            :x="margin + (i - 1) * cell"
            :y="margin - 8"
            text-anchor="middle"
            class="coord"
          >{{ String.fromCharCode(64 + i) }}</text>
          <text
            v-for="i in SIZE"
            :key="`row-${i}`"
            :x="margin - 9"
            :y="margin + (i - 1) * cell + 3"
            text-anchor="end"
            class="coord"
          >{{ SIZE - i + 1 }}</text>
        </g>

        <!-- Hover preview (ghost stone) -->
        <circle
          v-if="hoverCell && !state.gameOver && !aiThinking && isPlayerTurn"
          :cx="margin + hoverCell.c * cell"
          :cy="margin + hoverCell.r * cell"
          :r="stoneR"
          :class="['ghost-stone', state.turn === BLACK ? 'black' : 'white']"
        />

        <!-- Stones -->
        <g class="stones">
          <g v-for="(stone, idx) in placedStones" :key="idx">
            <circle
              :cx="margin + stone.c * cell"
              :cy="margin + stone.r * cell"
              :r="stoneR"
              :fill="stone.p === BLACK ? 'url(#gomoku-stone-black)' : 'url(#gomoku-stone-white)'"
              :stroke="stone.p === BLACK ? '#000' : '#6a6960'"
              stroke-width="0.8"
              filter="url(#gomoku-shadow)"
            />
            <!-- Last-move marker: small square on the stone -->
            <rect
              v-if="stone.isLast"
              :x="margin + stone.c * cell - 2.5"
              :y="margin + stone.r * cell - 2.5"
              width="5"
              height="5"
              fill="#ef4444"
              stroke="#fff"
              stroke-width="1"
              pointer-events="none"
            />
          </g>
        </g>
      </svg>
    </div>

    <template #footer>
      <div class="status-row">
        <span class="turn" v-if="!state.gameOver">
          <span class="turn-label">轮到</span>
          <span :class="['dot', state.turn === BLACK ? 'black' : 'white']" />
          <strong>{{ state.turn === BLACK ? '黑方' : '白方' }}</strong>
          <span v-if="state.mode === 'pvai' && state.turn === state.aiColor" class="ai-tag">(AI 思考中...)</span>
        </span>
        <span v-else class="winner">
          {{ state.winner === BLACK ? '🏆 黑方胜' : state.winner === WHITE ? '🏆 白方胜' : '平局' }}
        </span>
      </div>
    </template>

    <el-dialog v-model="gameOverVisible" title="对局结束" width="320px" :show-close="false">
      <p>{{ state.winner === BLACK ? '黑方获胜' : state.winner === WHITE ? '白方获胜' : '平局' }}</p>
      <template #footer>
        <el-button type="primary" @click="onNewGame">再来一局</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="rulesVisible" title="五子棋规则" width="560px" top="6vh">
      <div class="rules">
        <h4>对局目标</h4>
        <p>黑白双方轮流在 <strong>{{ SIZE }}×{{ SIZE }}</strong> 棋盘交叉点上落子,任一方先在横、竖或斜任意方向连成 <strong>5 子或以上</strong> 即获胜。可在顶部选择 13 / 15 / 19 路。</p>

        <h4>Renju 黑禁手 (仅黑棋受限)</h4>
        <p>本游戏采用 <strong>Renju(连珠)</strong> 规则。为平衡先手优势,黑棋被禁止以下三种走法:</p>
        <ul>
          <li><strong>三三</strong>:落子后同时形成两个独立的"活三"。</li>
          <li><strong>四四</strong>:落子后同时形成两个独立的"四"(含活四与冲四)。</li>
          <li><strong>长连负</strong>:落子后形成 6 子或以上的连珠 — 黑棋 <em>判负</em>(白棋长连仍判胜)。</li>
        </ul>
        <p>白棋无禁手限制。</p>

        <h4>AI 难度</h4>
        <ul>
          <li><strong>简单</strong>:邻近区域随机落子,适合入门。</li>
          <li><strong>中等</strong>:1 层启发式 — 立即胜、堵四、活三权重打分。</li>
          <li><strong>困难</strong>:2 层 Alpha-Beta 剪枝,能下出堵四与组合攻击。业余爱好者水平。</li>
        </ul>

        <h4>操作提示</h4>
        <ul>
          <li>点击交叉点落子(不是格子里)。</li>
          <li>人机模式下,悔棋会自动撤销"我+AI"两步。</li>
          <li>支持中途退出,棋局自动保存到后端,下次进入继续。</li>
        </ul>
      </div>
    </el-dialog>
  </GameShell>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { QuestionFilled } from '@element-plus/icons-vue'
import GameShell from '@/components/Game/GameShell.vue'
import { useGameSave } from '@/composables/useGameSave'
import {
  BLACK,
  WHITE,
  applyMove,
  createInitialState,
  deserializeState,
  getAIMove,
  undo as undoMove,
  type Difficulty,
  type GomokuState,
  type Mode,
} from './engine'

const SIZE_OPTIONS = [13, 15, 19] as const

// Geometric layout — viewBox scales with board size; CSS max-width keeps
// the rendered board responsive.
const margin = 32
const cell = 36
const stoneR = 15

const {
  state: savedState,
  isSaving,
  lastSavedAt,
  load,
  save,
  saveNow,
  clear,
} = useGameSave('gomoku')

const mode = ref<Mode>('pvai')
const difficulty = ref<Difficulty>('medium')
const boardSize = ref<number>(15)
const state = ref<GomokuState>(
  createInitialState({ mode: 'pvai', difficulty: 'medium', size: boardSize.value }),
)
const aiThinking = ref(false)
const gameOverVisible = ref(false)
const rulesVisible = ref(false)
const showCoords = ref(false)
const hoverCell = ref<{ r: number; c: number } | null>(null)

const SIZE = computed(() => state.value.size)
const svgSize = computed(() => margin * 2 + (SIZE.value - 1) * cell)

const isPlayerTurn = computed(() =>
  state.value.mode === 'pvp' || state.value.turn !== state.value.aiColor,
)

// Standard Renju star points — placed at the canonical ratios for each
// board size. 13x13 and 19x19 follow the 3-3 / 10-10 / 16-16 convention
// (relative to the board edge).
const starPoints = computed(() => {
  const n = SIZE.value
  const map: Record<number, [number, number][]> = {
    13: [
      [3, 3], [3, 9], [9, 3], [9, 9], [6, 6],
    ],
    15: [
      [3, 3], [3, 11], [11, 3], [11, 11], [7, 7],
    ],
    19: [
      [3, 3], [3, 9], [3, 15],
      [9, 3], [9, 9], [9, 15],
      [15, 3], [15, 9], [15, 15],
    ],
  }
  return map[n] ?? []
})

const placedStones = computed(() => {
  const out: { r: number; c: number; p: typeof BLACK | typeof WHITE; isLast: boolean }[] = []
  const last = state.value.lastMove
  for (let r = 0; r < SIZE.value; r++) {
    for (let c = 0; c < SIZE.value; c++) {
      const v = state.value.board[r][c]
      if (v !== 0) {
        out.push({
          r, c,
          p: v === BLACK ? BLACK : WHITE,
          isLast: !!(last && last.r === r && last.c === c),
        })
      }
    }
  }
  return out
})

function svgPointFromEvent(e: MouseEvent): { x: number; y: number } | null {
  const target = e.currentTarget as SVGSVGElement
  const rect = target.getBoundingClientRect()
  if (rect.width === 0 || rect.height === 0) return null
  const x = ((e.clientX - rect.left) / rect.width) * svgSize.value
  const y = ((e.clientY - rect.top) / rect.height) * svgSize.value
  return { x, y }
}

function cellFromPoint(x: number, y: number): { r: number; c: number } | null {
  const c = Math.round((x - margin) / cell)
  const r = Math.round((y - margin) / cell)
  if (r < 0 || r >= SIZE.value || c < 0 || c >= SIZE.value) return null
  // Reject points that are too far from the nearest intersection
  // (otherwise the user could click in the middle of a cell).
  const dist = Math.hypot(x - (margin + c * cell), y - (margin + r * cell))
  if (dist > cell * 0.55) return null
  return { r, c }
}

function onBoardClick(e: MouseEvent) {
  if (state.value.gameOver || aiThinking.value) return
  if (state.value.mode === 'pvai' && state.value.turn === state.value.aiColor) return
  const pt = svgPointFromEvent(e)
  if (!pt) return
  const cell = cellFromPoint(pt.x, pt.y)
  if (!cell) return
  doMove(cell.r, cell.c)
}

function onBoardHover(e: MouseEvent) {
  if (state.value.gameOver || aiThinking.value) {
    hoverCell.value = null
    return
  }
  if (state.value.mode === 'pvai' && state.value.turn === state.value.aiColor) {
    hoverCell.value = null
    return
  }
  const pt = svgPointFromEvent(e)
  if (!pt) return
  hoverCell.value = cellFromPoint(pt.x, pt.y)
}

function doMove(r: number, c: number) {
  const result = applyMove(state.value, r, c)
  if (!result.ok) {
    if (result.reason === 'illegal-double-three') ElMessage.warning('黑棋禁手:三三')
    else if (result.reason === 'illegal-double-four') ElMessage.warning('黑棋禁手:四四')
    else if (result.reason === 'illegal-overline-loss') {
      ElMessage.warning('黑棋长连负')
    }
    return
  }
  state.value = result.state
  hoverCell.value = null
  if (state.value.gameOver) {
    gameOverVisible.value = true
  }
  maybeRunAI()
}

function maybeRunAI() {
  if (state.value.mode !== 'pvai') return
  if (state.value.gameOver) return
  if (state.value.turn !== state.value.aiColor) return
  aiThinking.value = true
  setTimeout(() => {
    try {
      const move = getAIMove(state.value)
      if (move) {
        const r = applyMove(state.value, move[0], move[1])
        if (r.ok) {
          state.value = r.state
          if (state.value.gameOver) gameOverVisible.value = true
        }
      }
    } finally {
      aiThinking.value = false
    }
  }, 30)
}

function onNewGame() {
  gameOverVisible.value = false
  aiThinking.value = false
  void clear()
  state.value = createInitialState({
    mode: mode.value,
    difficulty: difficulty.value,
    size: boardSize.value,
  })
}

function onModeChange(m: 'pvp' | 'pvai') {
  mode.value = m as Mode
  state.value = createInitialState({
    mode: mode.value,
    difficulty: difficulty.value,
    size: boardSize.value,
  })
  void clear()
}

function onDifficultyChange(d: 'easy' | 'medium' | 'hard') {
  difficulty.value = d as Difficulty
  state.value = createInitialState({
    mode: mode.value,
    difficulty: difficulty.value,
    size: boardSize.value,
  })
  void clear()
}

function onSizeChange(s: number) {
  boardSize.value = s
  // Changing board size requires a fresh game (history doesn't transfer
  // between sizes).
  state.value = createInitialState({
    mode: mode.value,
    difficulty: difficulty.value,
    size: s,
  })
  void clear()
}

function onUndo() {
  if (aiThinking.value) return
  let next = undoMove(state.value)
  if (state.value.mode === 'pvai' && state.value.history.length >= 2) {
    next = undoMove(next)
  }
  state.value = next
}

function payload() {
  return {
    mode: mode.value,
    difficulty: difficulty.value,
    state: {
      board: JSON.parse(JSON.stringify(state.value.board)),
      turn: state.value.turn,
      mode: state.value.mode,
      difficulty: state.value.difficulty,
      aiColor: state.value.aiColor,
      winner: state.value.winner,
      gameOver: state.value.gameOver,
      history: state.value.history,
      lastMove: state.value.lastMove,
      size: state.value.size,
    },
  }
}

watch([state, mode, difficulty, boardSize], () => save(payload()), { deep: true })

function flushOnLeave() {
  void saveNow(payload())
}
window.addEventListener('beforeunload', flushOnLeave)
onMounted(async () => {
  await load()
  const blob = savedState.value?.state
  const partial = deserializeState(blob)
  if (partial.board) {
    mode.value = (partial.mode ?? 'pvai') as Mode
    difficulty.value = (partial.difficulty ?? 'medium') as Difficulty
    const restoredSize = partial.size ?? boardSize.value
    boardSize.value = restoredSize
    state.value = {
      size: restoredSize,
      board: partial.board as GomokuState['board'],
      turn: partial.turn ?? BLACK,
      mode: mode.value,
      difficulty: difficulty.value,
      aiColor: partial.aiColor ?? WHITE,
      winner: partial.winner ?? null,
      gameOver: partial.gameOver ?? false,
      history: partial.history ?? [],
      lastMove: partial.lastMove ?? null,
    }
    if (state.value.gameOver) gameOverVisible.value = true
    maybeRunAI()
  }
  window.addEventListener('beforeunload', flushOnLeave)
})
</script>

<style scoped>
.board-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
  padding: 0 4px;
  font-size: 13px;
  color: var(--text-secondary);
}

.board-wrap {
  display: flex;
  justify-content: center;
  padding: 8px;
}
/* Responsive board sizing: scale down to fit narrow viewports,
   cap at a comfortable desktop size (640px). */
.board {
  width: 100%;
  max-width: min(92vmin, 640px);
  height: auto;
  border-radius: var(--radius-md, 8px);
  cursor: pointer;
  user-select: none;
  touch-action: none;
  box-shadow: 0 4px 16px rgba(74, 53, 32, 0.18);
}
.board.disabled { cursor: wait; opacity: 0.92; }

.grid line {
  stroke: #4a3520;
  stroke-width: 1;
}
.stars circle { fill: #4a3520; }
.coord {
  font-size: 11px;
  fill: #6b5b45;
  font-family: ui-sans-serif, system-ui, sans-serif;
}

.ghost-stone {
  opacity: 0.35;
  pointer-events: none;
}
.ghost-stone.black { fill: #111; stroke: #000; stroke-width: 0.8; }
.ghost-stone.white { fill: #fafafa; stroke: #888; stroke-width: 0.8; }

.status-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--text-primary);
}
.turn-label { color: var(--text-secondary); margin-right: 4px; }
.dot {
  display: inline-block;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 1px solid #1a1a1a;
  vertical-align: middle;
}
.dot.black { background: #111; }
.dot.white { background: #fafafa; }
.ai-tag { color: var(--text-secondary); margin-left: 4px; font-size: 12px; }
.winner { color: var(--primary-color); font-weight: 600; }

.rules {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
}
.rules h4 {
  margin: 12px 0 6px;
  font-size: 14px;
  color: var(--primary-color);
}
.rules h4:first-child { margin-top: 0; }
.rules ul {
  margin: 4px 0;
  padding-left: 20px;
}
.rules li { margin: 2px 0; }
.rules strong { color: var(--text-primary); }
</style>