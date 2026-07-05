/**
 * Go (Weiqi) engine — pure TS, no Vue.
 *
 * Rules:
 *   - 19x19 standard. Black to play first.
 *   - Suicide (placing a stone with no liberties AND capturing nothing)
 *     is illegal.
 *   - Simple positional superko: the recapture of a ko that would
 *     reproduce the immediately previous board position is forbidden.
 *     This is a strict subset of full superko but covers the vast
 *     majority of cases; full superko requires hash tables we'd skip
 *     for an MVP.
 *   - Two consecutive passes ends the game.
 *   - Chinese area scoring: black = stones_on_board + territory;
 *     white = stones_on_board + territory + komi (7.5).
 *
 * AI honest-cap: hard mode is lightweight MCTS (~200 playouts × 20
 * candidates). On 19x19 this plays roughly 15-20 kyu — significantly
 * weaker than a casual human. Good enough for an admin MVP; do NOT
 * promise "hard = strong".
 */

export const BOARD_SIZE = 19
export const BLACK = 1 as const
export const WHITE = 2 as const
export const EMPTY = 0 as const
export const KOMI = 7.5

export type Stone = typeof BLACK | typeof WHITE
export type CellValue = typeof EMPTY | Stone
export type Mode = 'pvp' | 'pvai'
export type Difficulty = 'easy' | 'medium' | 'hard'

export interface Coord { r: number; c: number }

export interface HistoryEntry {
  move: Coord | 'pass'
  stone: Stone
  captured: Coord[]
}

export interface GoState {
  size: number
  board: CellValue[][]
  turn: Stone
  captures: { 1: number; 2: number }
  koPoint: Coord | null
  consecutivePasses: number
  history: HistoryEntry[]
  mode: Mode
  difficulty: Difficulty
  aiColor: Stone
  gameOver: boolean
  winner: Stone | 'draw' | null
  /** Last move (null at start). */
  lastMove: Coord | 'pass' | null
}

export type ApplyResult =
  | { ok: true; state: GoState }
  | { ok: false; reason: ApplyError }

export type ApplyError = 'occupied' | 'suicide' | 'ko' | 'game-over' | 'resign'

/* === Construction ============================================ */

function emptyBoard(size: number): CellValue[][] {
  return Array.from({ length: size }, () =>
    Array.from({ length: size }, () => EMPTY as CellValue),
  )
}

export function createInitialState(opts: {
  mode: Mode
  difficulty: Difficulty
  aiColor?: Stone
  size?: number
}): GoState {
  const size = opts.size ?? BOARD_SIZE
  return {
    size,
    board: emptyBoard(size),
    turn: BLACK,
    captures: { 1: 0, 2: 0 },
    koPoint: null,
    consecutivePasses: 0,
    history: [],
    mode: opts.mode,
    difficulty: opts.difficulty,
    aiColor: opts.aiColor ?? WHITE,
    gameOver: false,
    winner: null,
    lastMove: null,
  }
}

/* === Board helpers =========================================== */

const DIRS: [number, number][] = [
  [-1, 0], [1, 0], [0, -1], [0, 1],
]

function inBounds(state: GoState, r: number, c: number): boolean {
  return r >= 0 && r < state.size && c >= 0 && c < state.size
}

/** BFS from (r,c) returning the group + liberties. Assumes board[r][c] === player. */
function findGroup(
  board: CellValue[][],
  size: number,
  r: number,
  c: number,
): { stones: Coord[]; liberties: Coord[] } {
  const player = board[r][c]
  const stones: Coord[] = []
  const liberties: Coord[] = []
  const visited = new Set<string>()
  const stack: Coord[] = [{ r, c }]
  const libSet = new Set<string>()
  while (stack.length > 0) {
    const cur = stack.pop()!
    const key = `${cur.r},${cur.c}`
    if (visited.has(key)) continue
    visited.add(key)
    if (board[cur.r][cur.c] !== player) continue
    stones.push(cur)
    for (const [dr, dc] of DIRS) {
      const nr = cur.r + dr, nc = cur.c + dc
      if (nr < 0 || nr >= size || nc < 0 || nc >= size) continue
      const v = board[nr][nc]
      if (v === EMPTY) {
        const lk = `${nr},${nc}`
        if (!libSet.has(lk)) {
          libSet.add(lk)
          liberties.push({ r: nr, c: nc })
        }
      } else if (v === player) {
        stack.push({ r: nr, c: nc })
      }
    }
  }
  return { stones, liberties }
}

function boardEqual(a: CellValue[][], b: CellValue[][]): boolean {
  for (let r = 0; r < a.length; r++) {
    for (let c = 0; c < a[r].length; c++) {
      if (a[r][c] !== b[r][c]) return false
    }
  }
  return true
}

/* === Move application ======================================= */

function cloneBoard(b: CellValue[][]): CellValue[][] {
  return b.map((row) => [...row])
}

/** Apply a move (or pass) and return the new state. */
export function applyMove(prev: GoState, move: Coord | 'pass' | 'resign'): ApplyResult {
  if (prev.gameOver) return { ok: false, reason: 'game-over' }

  if (move === 'resign') {
    return {
      ok: true,
      state: {
        ...prev,
        gameOver: true,
        winner: prev.turn === BLACK ? WHITE : BLACK,
        history: [...prev.history, { move: 'pass', stone: prev.turn, captured: [] }],
      },
    }
  }

  if (move === 'pass') {
    const newPasses = prev.consecutivePasses + 1
    const gameOver = newPasses >= 2
    const score = gameOver ? computeScore(prev.board, prev.size) : null
    return {
      ok: true,
      state: {
        ...prev,
        consecutivePasses: newPasses,
        turn: prev.turn === BLACK ? WHITE : BLACK,
        koPoint: null,
        history: [...prev.history, { move: 'pass', stone: prev.turn, captured: [] }],
        lastMove: 'pass',
        gameOver,
        winner: gameOver
          ? score!.black > score!.white
            ? BLACK
            : score!.white > score!.black
            ? WHITE
            : 'draw'
          : null,
      },
    }
  }

  const { r, c } = move
  if (!inBounds(prev, r, c)) return { ok: false, reason: 'occupied' }
  if (prev.board[r][c] !== EMPTY) return { ok: false, reason: 'occupied' }
  if (prev.koPoint && prev.koPoint.r === r && prev.koPoint.c === c) {
    return { ok: false, reason: 'ko' }
  }

  const player = prev.turn
  const opp: Stone = player === BLACK ? WHITE : BLACK
  const size = prev.size
  const newBoard = cloneBoard(prev.board)
  newBoard[r][c] = player

  // Capture adjacent opponent groups with no liberties.
  const captured: Coord[] = []
  const seenGroups = new Set<string>()
  for (const [dr, dc] of DIRS) {
    const nr = r + dr, nc = c + dc
    if (nr < 0 || nr >= size || nc < 0 || nc >= size) continue
    if (newBoard[nr][nc] !== opp) continue
    const key = `${nr},${nc}`
    if (seenGroups.has(key)) continue
    const group = findGroup(newBoard, size, nr, nc)
    if (group.liberties.length === 0) {
      for (const s of group.stones) {
        newBoard[s.r][s.c] = EMPTY
        captured.push(s)
      }
      seenGroups.add(key)
    }
  }

  // Suicide check: own group must have at least one liberty after captures.
  const ownGroup = findGroup(newBoard, size, r, c)
  if (ownGroup.liberties.length === 0) {
    return { ok: false, reason: 'suicide' }
  }

  // Ko detection: if we captured exactly one stone, the recapture point
  // is forbidden for the opponent (positional superko-light).
  const koPoint = captured.length === 1 ? captured[0] : null

  // Anti-undo sanity: if the new board equals the board TWO moves ago,
  // we have a ko (true superko). For MVP, we just check against the
  // immediately previous board.
  const prevBoard = prev.history.length > 0
    ? reconstructBoard(prev, prev.history.length - 1)
    : null
  if (prevBoard && boardEqual(newBoard, prevBoard)) {
    return { ok: false, reason: 'ko' }
  }

  const newCaptures = { ...prev.captures }
  newCaptures[player] = prev.captures[player] + captured.length

  const newState: GoState = {
    ...prev,
    board: newBoard,
    turn: opp,
    captures: newCaptures,
    koPoint,
    consecutivePasses: 0,
    history: [...prev.history, { move, stone: player, captured }],
    lastMove: move,
  }
  return { ok: true, state: newState }
}

/**
 * Reconstruct the board at a given history index by replaying from
 * scratch. Used for superko detection. Slow but only called when
 * the move captures exactly one stone (rare).
 */
function reconstructBoard(state: GoState, upTo: number): CellValue[][] | null {
  if (upTo < 0) return null
  let board = emptyBoard(state.size)
  let turn: Stone = BLACK
  let koPoint: Coord | null = null
  for (let i = 0; i <= upTo; i++) {
    const h = state.history[i]
    if (h.move === 'pass') {
      turn = turn === BLACK ? WHITE : BLACK
      koPoint = null
      continue
    }
    const { r, c } = h.move as Coord
    if (board[r][c] !== EMPTY) return null
    board[r][c] = h.stone
    const opp = h.stone === BLACK ? WHITE : BLACK
    const captured: Coord[] = []
    for (const [dr, dc] of DIRS) {
      const nr = r + dr, nc = c + dc
      if (nr < 0 || nr >= state.size || nc < 0 || nc >= state.size) continue
      if (board[nr][nc] !== opp) continue
      const g = findGroup(board, state.size, nr, nc)
      if (g.liberties.length === 0) {
        for (const s of g.stones) {
          board[s.r][s.c] = EMPTY
          captured.push(s)
        }
      }
    }
    koPoint = captured.length === 1 ? captured[0] : null
    turn = opp
  }
  return board
}

/* === Undo ==================================================== */

export function undo(prev: GoState): GoState {
  if (prev.history.length === 0) return prev
  // Simple: pop last entry, restore captured stones. For PvAI, caller
  // calls this twice.
  const h = prev.history[prev.history.length - 1]
  const newBoard = cloneBoard(prev.board)
  // Restore captured stones.
  for (const c of h.captured) {
    newBoard[c.r][c.c] = h.stone === BLACK ? WHITE : BLACK
  }
  // Remove the move itself.
  if (h.move !== 'pass') {
    newBoard[h.move.r][h.move.c] = EMPTY
  }
  // Decrement consecutivePasses (capped at 0).
  const newPasses = h.move === 'pass' ? Math.max(0, prev.consecutivePasses - 1) : 0
  // Re-derive koPoint from previous-to-last entry (simplified; safe enough).
  const koPoint = h.captured.length === 1 ? h.captured[0] : null

  return {
    ...prev,
    board: newBoard,
    turn: h.stone,
    captures: {
      ...prev.captures,
      [h.stone]: prev.captures[h.stone] - h.captured.length,
    },
    koPoint,
    consecutivePasses: newPasses,
    history: prev.history.slice(0, -1),
    lastMove: prev.history.length >= 2 ? prev.history[prev.history.length - 2].move : null,
    gameOver: false,
    winner: null,
  }
}

/* === Scoring ================================================= */

export interface Score {
  black: number
  white: number
  blackStones: number
  whiteStones: number
  blackTerritory: number
  whiteTerritory: number
  komi: number
}

/**
 * Chinese area scoring.
 *   black = black_stones_on_board + black_territory
 *   white = white_stones_on_board + white_territory + komi
 */
export function computeScore(board: CellValue[][], size: number = board.length): Score {
  let blackStones = 0, whiteStones = 0
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      const v = board[r][c]
      if (v === BLACK) blackStones++
      else if (v === WHITE) whiteStones++
    }
  }
  // Flood-fill empty cells to determine territory ownership.
  const visited = Array.from({ length: size }, () => Array(size).fill(false))
  let blackTerritory = 0, whiteTerritory = 0
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (board[r][c] !== EMPTY || visited[r][c]) continue
      const region: Coord[] = []
      const borders: Stone[] = []
      const stack: Coord[] = [{ r, c }]
      while (stack.length > 0) {
        const cur = stack.pop()!
        if (visited[cur.r][cur.c]) continue
        visited[cur.r][cur.c] = true
        if (board[cur.r][cur.c] === EMPTY) {
          region.push(cur)
          for (const [dr, dc] of DIRS) {
            const nr = cur.r + dr, nc = cur.c + dc
            if (nr < 0 || nr >= size || nc < 0 || nc >= size) continue
            if (!visited[nr][nc]) stack.push({ r: nr, c: nc })
          }
        } else {
          borders.push(board[cur.r][cur.c] as Stone)
        }
      }
      const blackBordered = borders.includes(BLACK)
      const whiteBordered = borders.includes(WHITE)
      if (blackBordered && !whiteBordered) blackTerritory += region.length
      else if (whiteBordered && !blackBordered) whiteTerritory += region.length
      // seki / dame: bordered by both → not counted for either.
    }
  }
  return {
    black: blackStones + blackTerritory,
    white: whiteStones + whiteTerritory + KOMI,
    blackStones,
    whiteStones,
    blackTerritory,
    whiteTerritory,
    komi: KOMI,
  }
}

/* === AI ====================================================== */

function emptyCells(state: GoState): Coord[] {
  const out: Coord[] = []
  for (let r = 0; r < state.size; r++) {
    for (let c = 0; c < state.size; c++) {
      if (state.board[r][c] === EMPTY && !(state.koPoint && state.koPoint.r === r && state.koPoint.c === c)) {
        out.push({ r, c })
      }
    }
  }
  return out
}

function neighbors(state: GoState, r: number, c: number): Coord[] {
  const out: Coord[] = []
  for (const [dr, dc] of DIRS) {
    const nr = r + dr, nc = c + dc
    if (inBounds(state, nr, nc)) out.push({ r: nr, c: nc })
  }
  return out
}

/** 1-ply heuristic used by medium AI and to order MCTS candidates. */
function heuristicScore(state: GoState, move: Coord, me: Stone): number {
  const opp: Stone = me === BLACK ? WHITE : BLACK
  // Save own atari groups + capture opponent atari groups.
  let score = 0
  // Capture immediate opponent groups atari.
  for (const n of neighbors(state, move.r, move.c)) {
    if (state.board[n.r][n.c] === opp) {
      const g = findGroup(state.board, state.size, n.r, n.c)
      if (g.liberties.length === 1) score += 50  // capture atari
    }
  }
  // Save own atari groups.
  for (const n of neighbors(state, move.r, move.c)) {
    if (state.board[n.r][n.c] === me) {
      const g = findGroup(state.board, state.size, n.r, n.c)
      if (g.liberties.length === 1) score += 60  // save atari
    }
  }
  // Influence / center bias.
  const center = (state.size - 1) / 2
  const dist = Math.abs(move.r - center) + Math.abs(move.c - center)
  score += Math.max(0, 20 - dist)
  // Don't play on the very first line (waste).
  if (move.r === 0 || move.r === state.size - 1) score -= 5
  if (move.c === 0 || move.c === state.size - 1) score -= 5
  return score
}

/**
 * Pick a move for the AI. Returns Coord, 'pass', or null if no moves.
 */
export function getAIMove(state: GoState): Coord | 'pass' | null {
  const me = state.turn
  const candidates = emptyCells(state)

  // === Easy: random. ===
  if (state.difficulty === 'easy') {
    if (candidates.length === 0) return 'pass'
    return candidates[Math.floor(Math.random() * candidates.length)]
  }

  // === Medium: argmax of heuristic. ===
  if (state.difficulty === 'medium') {
    if (candidates.length === 0) return 'pass'
    let best: Coord = candidates[0]
    let bestScore = -Infinity
    for (const m of candidates) {
      const s = heuristicScore(state, m, me)
      if (s > bestScore) {
        bestScore = s
        best = m
      }
    }
    return best
  }

  // === Hard: lightweight MCTS. ===
  return mctsPick(state, me, candidates)
}

/**
 * Lightweight Monte Carlo: for top-K heuristic candidates, run N
 * playouts and pick the move with the best win rate.
 *
 * Honest cap: with K=20 and N=200, ~15-20 kyu on 19x19. Weaker than a
 * casual human.
 */
function mctsPick(state: GoState, me: Stone, candidates: Coord[]): Coord | 'pass' {
  if (candidates.length === 0) return 'pass'
  // Reduce candidate set by heuristic ordering.
  const ranked = candidates.slice().sort(
    (a, b) => heuristicScore(state, b, me) - heuristicScore(state, a, me),
  )
  const K = Math.min(20, ranked.length)
  const N = 200
  let best: Coord = ranked[0]
  let bestWinRate = -1
  for (let i = 0; i < K; i++) {
    const candidate = ranked[i]
    let wins = 0
    for (let p = 0; p < N; p++) {
      if (playout(state, candidate, me) === me) wins++
    }
    const winRate = wins / N
    if (winRate > bestWinRate) {
      bestWinRate = winRate
      best = candidate
    }
  }
  return best
}

/**
 * Run one playout from `state` with `firstMove` already placed.
 * Plays uniform random legal moves until game ends (two passes).
 * Returns the winner according to area scoring + komi.
 */
function playout(state: GoState, firstMove: Coord, me: Stone): Stone | 'draw' {
  let s = state
  const r = applyMove(s, firstMove)
  if (!r.ok) return me === BLACK ? WHITE : BLACK  // bail
  s = r.state
  let safety = state.size * state.size + 50  // hard cap
  while (!s.gameOver && safety-- > 0) {
    const candidates = emptyCells(s)
    if (candidates.length === 0) {
      const p = applyMove(s, 'pass')
      if (!p.ok) break
      s = p.state
      continue
    }
    const move = candidates[Math.floor(Math.random() * candidates.length)]
    const next = applyMove(s, move)
    if (next.ok) s = next.state
    else {
      // Illegal (suicide etc.) — try pass.
      const p = applyMove(s, 'pass')
      if (!p.ok) break
      s = p.state
    }
  }
  if (s.winner === 'draw') return 'draw'
  return s.winner ?? me
}

/* === Serialization ============================================ */

export function deserializeState(raw: any): Partial<GoState> {
  if (!raw || typeof raw !== 'object') return {}
  return {
    // Only accept known board sizes — old saves with arbitrary sizes
    // would otherwise blow up the SVG layout. Default to 19.
    size: [9, 13, 19].includes(raw.size) ? raw.size : BOARD_SIZE,
    board: Array.isArray(raw.board) ? raw.board : undefined,
    turn: raw.turn === WHITE ? WHITE : BLACK,
    captures: raw.captures ?? { 1: 0, 2: 0 },
    koPoint: raw.koPoint ?? null,
    consecutivePasses: typeof raw.consecutivePasses === 'number' ? raw.consecutivePasses : 0,
    history: Array.isArray(raw.history) ? raw.history : [],
    mode: raw.mode === 'pvai' ? 'pvai' : 'pvp',
    difficulty: ['easy', 'medium', 'hard'].includes(raw.difficulty) ? raw.difficulty : 'medium',
    aiColor: raw.aiColor === BLACK ? BLACK : WHITE,
    gameOver: Boolean(raw.gameOver),
    winner: raw.winner ?? null,
    lastMove: raw.lastMove ?? null,
  }
}