<template>
  <GameShell
    title="围棋"
    icon="⚪"
    :mode="mode"
    :difficulty="difficulty"
    :size="boardSize"
    :size-options="[9, 13, 19]"
    :show-size="true"
    :saved-at="lastSavedAt"
    :saving="isSaving"
    :show-mode-toggle="true"
    :show-difficulty="true"
    :show-undo="true"
    :show-pass="true"
    :disabled="aiThinking"
    @new-game="onNewGame"
    @mode-change="onModeChange"
    @difficulty-change="onDifficultyChange"
    @size-change="onSizeChange"
    @undo="onUndo"
    @pass="onPass"
  >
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
          <linearGradient id="go-board-bg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e6c089" />
            <stop offset="50%" stop-color="#d9a866" />
            <stop offset="100%" stop-color="#c89858" />
          </linearGradient>
          <filter id="go-grain" x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" />
            <feColorMatrix values="0 0 0 0 0.3
                                   0 0 0 0 0.2
                                   0 0 0 0 0.1
                                   0 0 0 0.06 0" />
            <feComposite in2="SourceGraphic" operator="in" />
          </filter>
          <radialGradient id="go-stone-black" cx="35%" cy="30%" r="65%">
            <stop offset="0%" stop-color="#5a5a5a" />
            <stop offset="50%" stop-color="#2a2a2a" />
            <stop offset="100%" stop-color="#000" />
          </radialGradient>
          <radialGradient id="go-stone-white" cx="35%" cy="30%" r="65%">
            <stop offset="0%" stop-color="#ffffff" />
            <stop offset="60%" stop-color="#e8e6e0" />
            <stop offset="100%" stop-color="#a8a59c" />
          </radialGradient>
          <filter id="go-shadow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur in="SourceAlpha" stdDeviation="1" />
            <feOffset dx="0.4" dy="1.2" result="off" />
            <feComponentTransfer><feFuncA type="linear" slope="0.5" /></feComponentTransfer>
            <feMerge><feMergeNode /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        <!-- Board background -->
        <rect x="0" y="0" :width="svgSize" :height="svgSize" fill="url(#go-board-bg)" />
        <rect x="0" y="0" :width="svgSize" :height="svgSize" fill="url(#go-board-bg)" filter="url(#go-grain)" />

        <!-- Outer border -->
        <rect
          :x="margin - 6"
          :y="margin - 6"
          :width="(SIZE - 1) * cell + 12"
          :height="(SIZE - 1) * cell + 12"
          fill="none"
          stroke="#4a3520"
          stroke-width="1.5"
        />

        <!-- Grid lines (drawn separately for clean edges) -->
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

        <!-- Star points (9 hoshi on 19x19) -->
        <g class="stars">
          <circle
            v-for="(s, i) in starPoints"
            :key="i"
            :cx="margin + s[1] * cell"
            :cy="margin + s[0] * cell"
            :r="3.5"
          />
        </g>

        <!-- Coordinates -->
        <g v-if="showCoords" class="coords">
          <text
            v-for="i in SIZE"
            :key="`col-${i}`"
            :x="margin + (i - 1) * cell"
            :y="margin - 8"
            text-anchor="middle"
            class="coord"
          >{{ coordCol(i - 1) }}</text>
          <text
            v-for="i in SIZE"
            :key="`row-${i}`"
            :x="margin - 9"
            :y="margin + (i - 1) * cell + 3"
            text-anchor="end"
            class="coord"
          >{{ SIZE - i + 1 }}</text>
        </g>

        <!-- Hover preview -->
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
              :fill="stone.p === BLACK ? 'url(#go-stone-black)' : 'url(#go-stone-white)'"
              :stroke="stone.p === BLACK ? '#000' : '#6a6960'"
              stroke-width="0.6"
              filter="url(#go-shadow)"
            />
            <!-- Last-move marker -->
            <circle
              v-if="stone.isLast"
              :cx="margin + stone.c * cell"
              :cy="margin + stone.r * cell"
              :r="stoneR * 0.45"
              fill="none"
              :stroke="stone.p === BLACK ? '#ef4444' : '#dc2626'"
              stroke-width="1.5"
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
        <div class="counters">
          <span>黑提子 <strong>{{ state.captures[1] }}</strong></span>
          <span>白提子 <strong>{{ state.captures[2] }}</strong></span>
          <span>连续虚手 <strong>{{ state.consecutivePasses }}</strong></span>
        </div>
      </div>

      <div v-if="state.gameOver && finalScore" class="score-panel">
        <h3>对局结束 — 中国数子法 + 贴目 {{ finalScore.komi }}</h3>
        <div class="score-row">
          <span>黑方 <strong>{{ finalScore.blackStones }} 子</strong> + <strong>{{ finalScore.blackTerritory }}</strong> 地 = <strong class="big">{{ finalScore.black }}</strong></span>
          <span>白方 <strong>{{ finalScore.whiteStones }} 子</strong> + <strong>{{ finalScore.whiteTerritory }}</strong> 地 + <strong>{{ finalScore.komi }}</strong> 贴目 = <strong class="big">{{ finalScore.white }}</strong></span>
        </div>
        <p class="winner-banner">
          🏆 {{ state.winner === BLACK ? '黑方胜' : state.winner === WHITE ? '白方胜' : '平局' }}
        </p>
      </div>
    </template>

    <el-dialog v-model="confirmNewGameVisible" title="开始新对局?" width="320px">
      <p>当前对局进度将被清除。</p>
      <template #footer>
        <el-button @click="confirmNewGameVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmNewGame">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="rulesVisible" title="围棋规则" width="600px" top="6vh">
      <div class="rules">
        <h4>对局目标</h4>
        <p>黑白双方轮流在 <strong>{{ SIZE }}×{{ SIZE }}</strong> 棋盘交叉点上落子。最终以<strong>地盘(围起的空点)+ 自己在盘上的子数</strong> 比较多的一方获胜。可在顶部选择 9 / 13 / 19 路。</p>

        <h4>基本规则</h4>
        <ul>
          <li><strong>气</strong>:与一颗棋子紧邻的空点称为"气"。</li>
          <li><strong>提子</strong>:一颗棋子若失去所有气(被对方完全包围),立即被提走。</li>
          <li><strong>自杀禁止</strong>:落子后若己方棋子没有气,且没有同时提走对方子,该手非法。</li>
          <li><strong>打劫</strong>:禁止立即回提形成与上一手相同局面的棋子(简单形式劫)。</li>
          <li><strong>虚手</strong>:可放弃落子(连续两手虚手即终局)。</li>
        </ul>

        <h4>中国数子法 + 贴目</h4>
        <p>本游戏采用<strong>中国规则</strong>计分:</p>
        <ul>
          <li>黑方得分 = 在盘黑子数 + 黑方围出的空点</li>
          <li>白方得分 = 在盘白子数 + 白方围出的空点 + <strong>{{ komi }} 贴目</strong>(补偿白方后手)</li>
          <li>得分高者胜;因白方有 {{ komi }} 贴目,极少出现平局。</li>
        </ul>

        <h4>AI 难度说明</h4>
        <ul>
          <li><strong>简单</strong>:全盘随机。</li>
          <li><strong>中等</strong>:1 层启发式 — 救己方、打吃对方、中心偏好。</li>
          <li><strong>困难</strong>:轻量蒙特卡洛 — 每手约 20 候选 × 200 快速终局模拟。约为 <strong>15-20k 业余初级水平</strong>,远弱于会下棋的人类。</li>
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
  KOMI,
  WHITE,
  applyMove,
  computeScore,
  createInitialState,
  deserializeState,
  getAIMove,
  undo as undoMove,
  type Difficulty,
  type GoState,
  type Mode,
  type Score,
} from './engine'

const SIZE_OPTIONS = [9, 13, 19] as const

// Geometric layout — viewBox scales with board size; CSS max-width keeps
// the rendered board responsive.
const margin = 36
const cell = 28
const stoneR = 12

const {
  state: savedState,
  isSaving,
  lastSavedAt,
  load,
  save,
  saveNow,
  clear,
} = useGameSave('go')

const mode = ref<Mode>('pvai')
const difficulty = ref<Difficulty>('medium')
const boardSize = ref<number>(19)
const state = ref<GoState>(
  createInitialState({ mode: 'pvai', difficulty: 'medium', size: boardSize.value }),
)
const aiThinking = ref(false)
const confirmNewGameVisible = ref(false)
const rulesVisible = ref(false)
const showCoords = ref(false)
const hoverCell = ref<{ r: number; c: number } | null>(null)

const komi = KOMI

const SIZE = computed(() => state.value.size)
const svgSize = computed(() => margin * 2 + (SIZE.value - 1) * cell)

const isPlayerTurn = computed(() =>
  state.value.mode === 'pvp' || state.value.turn !== state.value.aiColor,
)

// Hoshi positions for each board size — standard conventions.
// 9x9:  4 stars at 2/6 + center 4,4
// 13x13: 4 stars at 3/9 + center 6,6
// 19x19: 9 stars at 3/9/15 (classic 3-3 / 10-10 / 16-16)
const starPoints = computed(() => {
  const n = SIZE.value
  if (n === 9) {
    return [[2, 2], [2, 6], [6, 2], [6, 6], [4, 4]] as [number, number][]
  }
  if (n === 13) {
    return [[3, 3], [3, 9], [9, 3], [9, 9], [6, 6]] as [number, number][]
  }
  const pts: [number, number][] = []
  for (const r of [3, 9, 15]) {
    for (const c of [3, 9, 15]) {
      pts.push([r, c])
    }
  }
  return pts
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
          isLast: !!(last && typeof last === 'object' && last.r === r && last.c === c),
        })
      }
    }
  }
  return out
})

const finalScore = computed<Score | null>(() => {
  if (!state.value.gameOver) return null
  return computeScore(state.value.board, state.value.size)
})

/** Convert column index to A..Z (skipping I, standard Go convention). */
function coordCol(idx: number): string {
  if (idx < 8) return String.fromCharCode(65 + idx)
  return String.fromCharCode(65 + idx + 1)
}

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
  doMove({ r: cell.r, c: cell.c })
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

function doMove(move: { r: number; c: number } | 'pass') {
  const result = applyMove(state.value, move)
  if (!result.ok) {
    if (result.reason === 'suicide') ElMessage.warning('禁入点 — 自杀')
    else if (result.reason === 'ko') ElMessage.warning('打劫 — 不可立即回提')
    else if (result.reason === 'occupied') {} // silently ignore click on existing stone
    return
  }
  state.value = result.state
  hoverCell.value = null
  maybeRunAI()
}

function onPass() {
  if (state.value.gameOver || aiThinking.value) return
  if (state.value.mode === 'pvai' && state.value.turn === state.value.aiColor) return
  doMove('pass')
}

function maybeRunAI() {
  if (state.value.mode !== 'pvai') return
  if (state.value.gameOver) return
  if (state.value.turn !== state.value.aiColor) return
  aiThinking.value = true
  setTimeout(() => {
    try {
      const move = getAIMove(state.value)
      if (move == null) return
      const r = applyMove(state.value, move)
      if (r.ok) state.value = r.state
    } finally {
      aiThinking.value = false
    }
  }, 30)
}

function onNewGame() {
  if (state.value.history.length > 0) {
    confirmNewGameVisible.value = true
    return
  }
  confirmNewGame()
}

function confirmNewGame() {
  confirmNewGameVisible.value = false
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
  // Changing board size invalidates the move history.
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
      captures: state.value.captures,
      koPoint: state.value.koPoint,
      consecutivePasses: state.value.consecutivePasses,
      history: state.value.history,
      lastMove: state.value.lastMove,
      mode: state.value.mode,
      difficulty: state.value.difficulty,
      aiColor: state.value.aiColor,
      gameOver: state.value.gameOver,
      winner: state.value.winner,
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
      board: partial.board as GoState['board'],
      turn: partial.turn ?? BLACK,
      captures: partial.captures ?? { 1: 0, 2: 0 },
      koPoint: partial.koPoint ?? null,
      consecutivePasses: partial.consecutivePasses ?? 0,
      history: partial.history ?? [],
      mode: mode.value,
      difficulty: difficulty.value,
      aiColor: partial.aiColor ?? WHITE,
      gameOver: partial.gameOver ?? false,
      winner: partial.winner ?? null,
      lastMove: partial.lastMove ?? null,
    }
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
/* Responsive sizing: scale to fit viewport, cap at 720px for desktop. */
.board {
  width: 100%;
  max-width: min(92vmin, 720px);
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
  stroke-width: 0.8;
}
.stars circle { fill: #4a3520; }
.coord {
  font-size: 10px;
  fill: #6b5b45;
  font-family: ui-sans-serif, system-ui, sans-serif;
}

.ghost-stone {
  opacity: 0.35;
  pointer-events: none;
}
.ghost-stone.black { fill: #111; stroke: #000; stroke-width: 0.6; }
.ghost-stone.white { fill: #fafafa; stroke: #888; stroke-width: 0.6; }

.status-row {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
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

.counters {
  display: flex;
  gap: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}
.counters strong { color: var(--text-primary); }

.score-panel {
  margin-top: 12px;
  padding: 12px;
  background: var(--bg-primary, #fff);
  border-radius: var(--radius-sm, 4px);
  border: 1px solid var(--border-color);
}
.score-panel h3 {
  margin: 0 0 8px;
  font-size: 14px;
  color: var(--text-secondary);
}
.score-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
}
.score-row .big {
  color: var(--primary-color);
  font-size: 16px;
}
.winner-banner {
  margin: 8px 0 0;
  font-weight: 600;
  color: var(--primary-color);
}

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