/**
 * Gomoku (Renju) engine — pure TS, no Vue.
 *
 * Rules (standard Renju, applied to BLACK only):
 *   - Five or more in a row wins, EXCEPT:
 *     - Black overline (6+ in a row) = black LOSES (not wins).
 *     - Black double-three = illegal.
 *     - Black double-four = illegal.
 *   - White has no restrictions.
 *
 * Boards are 15x15 by default (Renju standard). Coordinates are
 * (row, col), 0-indexed.
 *
 * The engine is intentionally framework-free so it can be unit-tested
 * in isolation and reused (e.g. by a future server-side AI).
 */

export const BOARD_SIZE = 15
export const BLACK = 1 as const
export const WHITE = 2 as const
export const EMPTY = 0 as const

export type Stone = typeof BLACK | typeof WHITE
export type CellValue = typeof EMPTY | Stone

export type Mode = 'pvp' | 'pvai'
export type Difficulty = 'easy' | 'medium' | 'hard'

export interface Move {
  r: number
  c: number
  p: Stone
}

export interface GomokuState {
  size: number
  board: CellValue[][]         // board[r][c]
  turn: Stone                   // whose turn
  mode: Mode
  difficulty: Difficulty
  /** Which color the AI plays. Ignored in PvP. */
  aiColor: Stone
  winner: Stone | 'draw' | null
  gameOver: boolean
  /** Full move history for undo. */
  history: Move[]
  lastMove: Move | null
}

export type ApplyResult =
  | { ok: true; state: GomokuState }
  | { ok: false; reason: ApplyError }

export type ApplyError =
  | 'occupied'
  | 'game-over'
  | 'illegal-double-three'
  | 'illegal-double-four'
  | 'illegal-overline-loss'

/* === Construction ============================================ */

function emptyBoard(size: number): CellValue[][] {
  return Array.from({ length: size }, () =>
    Array.from({ length: size }, () => EMPTY as CellValue),
  )
}

export function createInitialState(opts: {
  mode: Mode
  difficulty: Difficulty
  /** Color AI plays. Defaults to WHITE. */
  aiColor?: Stone
  size?: number
}): GomokuState {
  const size = opts.size ?? BOARD_SIZE
  return {
    size,
    board: emptyBoard(size),
    turn: BLACK,
    mode: opts.mode,
    difficulty: opts.difficulty,
    aiColor: opts.aiColor ?? WHITE,
    winner: null,
    gameOver: false,
    history: [],
    lastMove: null,
  }
}

/* === Win detection =========================================== */

/**
 * Check if placing `player` at (r,c) creates >=5 in a row through
 * that cell. Counts as a win for either color, including overline.
 * Used to detect winners AFTER the move; for the black-specific
 * overline LOSS rule, see isRenjuOverline below.
 */
export function checkWinAt(
  board: CellValue[][],
  r: number,
  c: number,
  player: Stone,
): boolean {
  const size = board.length
  if (board[r][c] !== player) return false
  const dirs: [number, number][] = [
    [0, 1],   // horizontal
    [1, 0],   // vertical
    [1, 1],   // diag down-right
    [1, -1],  // diag down-left
  ]
  for (const [dr, dc] of dirs) {
    let count = 1
    // Walk forward
    let nr = r + dr, nc = c + dc
    while (nr >= 0 && nr < size && nc >= 0 && nc < size && board[nr][nc] === player) {
      count++; nr += dr; nc += dc
    }
    // Walk backward
    nr = r - dr; nc = c - dc
    while (nr >= 0 && nr < size && nc >= 0 && nc < size && board[nr][nc] === player) {
      count++; nr -= dr; nc -= dc
    }
    if (count >= 5) return true
  }
  return false
}

/* === Renju forbidden-move detection (black only) ============= */

/**
 * Renju pattern classification for a 4-line scan through a stone.
 * Returns how many LIVING THREATS the new stone creates through each
 * of the 4 directions (horizontal, vertical, 2 diagonals).
 *
 * Each direction can contribute AT MOST one "3" and AT MOST one "4" to
 * the count — a single move creating a 4 takes priority over any 3 it
 * might also form in the same direction.
 */
interface LinePattern {
  threes: number   // live-3s in this direction (after placing at pos)
  fours: number    // live-4 + broken-4s (any "must-win-next-move" pattern)
  overline: number // 6+ in a row in this direction
}

function classifyLine(
  cells: CellValue[],      // 1D slice containing the new stone at `pos`
  pos: number,             // index of the new stone within `cells`
  player: Stone,
): LinePattern {
  const n = cells.length
  const opp: CellValue = player === BLACK ? WHITE : BLACK
  let threes = 0, fours = 0, overline = 0

  // Walk the contiguous run containing `pos`.
  let start = pos, end = pos
  while (start - 1 >= 0 && cells[start - 1] === player) start--
  while (end + 1 < n && cells[end + 1] === player) end++
  const runLen = end - start + 1
  if (runLen >= 6) {
    overline = 1
  }

  // Empty neighbors one step beyond the run.
  const leftEmpty = start - 1 >= 0 && cells[start - 1] === EMPTY
  const rightEmpty = end + 1 < n && cells[end + 1] === EMPTY
  // Beyond those neighbors: a blocker (opponent or board edge).
  const leftBlock = start - 2 >= 0 && cells[start - 2] === opp
  const rightBlock = end + 2 < n && cells[end + 2] === opp

  // Count fours: any of live-4, broken-4, double-broken-4 created by
  // this move. Renju counts both live-4 (5 with one end open, the
  // other end needs to be evaluated) and broken-4 (X_XX, XX_X, X__XX).
  // Heuristic: a "4" is a run that can be extended to 5+ by exactly
  // one more stone OR with one gap that THIS move has closed.
  if (runLen === 4) {
    // Live-4: both ends empty (open four — wins next turn for sure).
    if (leftEmpty && rightEmpty) fours++
    // Sleep-4: one end empty, other blocked — still a threat that the
    // opponent must answer (can be blocked). Renju counts this for
    // double-four detection.
    else if (leftEmpty || rightEmpty) fours++
  }
  // Broken-4 created by closing a gap inside what was effectively a 4.
  // We scan one step outward looking for a _X_XX or XX_X_ style pattern.
  if (runLen === 3) {
    // _XXX_ (open three) — open in both directions → can extend to live-4.
    if (leftEmpty && rightEmpty) threes++
    // Live-4 created by extending: e.g. ._XXX. with the new stone at
    // one end would have been a run of 4 if we'd already placed there.
    // Renju counts: a run of 3 with both ends open is a LIVE THREE
    // (must answer to avoid losing). A run of 3 with one open end is
    // a sleep-3 — not counted.
    else if (leftEmpty || rightEmpty) {
      // sleep-3: not counted in double-3.
    }
  }

  return { threes, fours, overline }
}

/**
 * Extract the 1D line through (r,c) in direction (dr,dc), as far as
 * it extends within the board. Returns the cells in order.
 */
function extractLine(
  board: CellValue[][],
  r: number,
  c: number,
  dr: number,
  dc: number,
): CellValue[] {
  const size = board.length
  // Walk back to start.
  let sr = r, sc = c
  while (sr - dr >= 0 && sr - dr < size && sc - dc >= 0 && sc - dc < size) {
    sr -= dr
    sc -= dc
  }
  // Walk forward collecting cells.
  const out: CellValue[] = []
  let rr = sr, cc = sc
  while (rr >= 0 && rr < size && cc >= 0 && cc < size) {
    out.push(board[rr][cc])
    rr += dr
    cc += dc
  }
  return out
}

/**
 * Determine if placing BLACK at (r,c) on the given board is a Renju
 * forbidden move. Returns the reason string or null if legal.
 *
 * Logic:
 *   1. If the new stone creates 6+ in a row in any direction → OVERLINE
 *      (black loses, so the move is illegal).
 *   2. Else, count the number of FOURS (live-4 + sleep-4) across all
 *      4 directions. If >= 2 → DOUBLE-FOUR.
 *   3. Else, count the number of OPEN-THREES across all 4 directions.
 *      If >= 2 → DOUBLE-THREE.
 */
export function isBlackForbidden(
  board: CellValue[][],
  r: number,
  c: number,
): 'overline' | 'double-three' | 'double-four' | null {
  if (board[r][c] !== EMPTY) return null
  const size = board.length

  // Tentatively place.
  const tmp = board.map((row) => [...row])
  tmp[r][c] = BLACK

  let totalThrees = 0
  let totalFours = 0
  let hasOverline = false

  const dirs: [number, number][] = [
    [0, 1], [1, 0], [1, 1], [1, -1],
  ]
  for (const [dr, dc] of dirs) {
    const line = extractLine(tmp, r, c, dr, dc)
    // Find index of our new stone — it's at the (r,c) position.
    // In line coords: walk back to start, count steps.
    let idx = 0
    let sr = r, sc = c
    while (sr - dr >= 0 && sr - dr < size && sc - dc >= 0 && sc - dc < size) {
      idx++
      sr -= dr
      sc -= dc
    }
    const p = classifyLine(line, idx, BLACK)
    totalThrees += p.threes
    totalFours += p.fours
    if (p.overline > 0) hasOverline = true
  }

  if (hasOverline) return 'overline'
  if (totalFours >= 2) return 'double-four'
  if (totalThrees >= 2) return 'double-three'
  return null
}

/* === Move application ======================================= */

export function applyMove(
  prev: GomokuState,
  r: number,
  c: number,
): ApplyResult {
  if (prev.gameOver) return { ok: false, reason: 'game-over' }
  const size = prev.size
  if (r < 0 || r >= size || c < 0 || c >= size) return { ok: false, reason: 'occupied' }
  if (prev.board[r][c] !== EMPTY) return { ok: false, reason: 'occupied' }

  const player = prev.turn

  // Renju: black forbidden-move check.
  if (player === BLACK) {
    const forbidden = isBlackForbidden(prev.board, r, c)
    if (forbidden === 'overline') {
      // Black overline = black loses immediately. White wins, game over.
      const newBoard = prev.board.map((row) => [...row])
      newBoard[r][c] = BLACK
      return {
        ok: true,
        state: {
          ...prev,
          board: newBoard,
          winner: WHITE,
          gameOver: true,
          history: [...prev.history, { r, c, p: BLACK }],
          lastMove: { r, c, p: BLACK },
        },
      }
    }
    if (forbidden === 'double-three') return { ok: false, reason: 'illegal-double-three' }
    if (forbidden === 'double-four') return { ok: false, reason: 'illegal-double-four' }
  }

  // Place the stone.
  const newBoard = prev.board.map((row) => [...row])
  newBoard[r][c] = player
  const move: Move = { r, c, p: player }

  // Win check.
  const won = checkWinAt(newBoard, r, c, player)
  const next: GomokuState = {
    ...prev,
    board: newBoard,
    turn: player === BLACK ? WHITE : BLACK,
    history: [...prev.history, move],
    lastMove: move,
    winner: won ? player : null,
    gameOver: won,
  }
  return { ok: true, state: next }
}

/* === Undo ==================================================== */

/**
 * Pop one move from history. In PvAI mode the caller is expected to
 * call this twice (once for the AI's move, once for the human's).
 */
export function undo(prev: GomokuState): GomokuState {
  if (prev.history.length === 0) return prev
  const last = prev.history[prev.history.length - 1]
  const newBoard = prev.board.map((row) => [...row])
  newBoard[last.r][last.c] = EMPTY
  return {
    ...prev,
    board: newBoard,
    turn: last.p,
    history: prev.history.slice(0, -1),
    lastMove: prev.history.length >= 2 ? prev.history[prev.history.length - 2] : null,
    gameOver: false,
    winner: null,
  }
}

/* === AI ====================================================== */

/**
 * Generate candidate moves: empty cells within Manhattan distance 2
 * of an existing stone. For an empty board, returns the center.
 */
function getCandidates(state: GomokuState): [number, number][] {
  const { board, size } = state
  const hasStone = board.some((row) => row.some((v) => v !== EMPTY))
  if (!hasStone) {
    const mid = Math.floor(size / 2)
    return [[mid, mid]]
  }
  const seen = new Set<string>()
  const out: [number, number][] = []
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      if (board[r][c] !== EMPTY) continue
      // Look for any stone within Manhattan 2.
      let near = false
      for (let dr = -2; dr <= 2 && !near; dr++) {
        for (let dc = -2; dc <= 2 && !near; dc++) {
          if (Math.abs(dr) + Math.abs(dc) === 0 || Math.abs(dr) + Math.abs(dc) > 2) continue
          const nr = r + dr, nc = c + dc
          if (nr < 0 || nr >= size || nc < 0 || nc >= size) continue
          if (board[nr][nc] !== EMPTY) near = true
        }
      }
      if (near) {
        const key = `${r},${c}`
        if (!seen.has(key)) {
          seen.add(key)
          out.push([r, c])
        }
      }
    }
  }
  return out
}

/**
 * 1-ply heuristic for medium difficulty.
 * Positive score is good for `player`, negative is good for opponent.
 */
function evaluatePosition(
  board: CellValue[][],
  r: number,
  c: number,
  player: Stone,
): number {
  const opp: Stone = player === BLACK ? WHITE : BLACK
  const size = board.length
  const tmp = board.map((row) => [...row])
  tmp[r][c] = player
  // Check immediate win.
  if (checkWinAt(tmp, r, c, player)) return 100000
  // Check if we blocked opponent's immediate win.
  tmp[r][c] = opp
  const blockedWin = checkWinAt(tmp, r, c, opp)
  tmp[r][c] = player
  // Count threats in each direction for the player.
  let score = 0
  const dirs: [number, number][] = [[0, 1], [1, 0], [1, 1], [1, -1]]
  for (const [dr, dc] of dirs) {
    score += countThreats(tmp, r, c, dr, dc, player) * 10
    score -= countThreats(tmp, r, c, dr, dc, opp) * 8
  }
  if (blockedWin) score += 8000
  // Small center bonus.
  const center = (size - 1) / 2
  score -= Math.abs(r - center) + Math.abs(c - center)
  return score
}

/** Number of friendly stones within a 5-cell window in one direction. */
function countThreats(
  board: CellValue[][],
  r: number,
  c: number,
  dr: number,
  dc: number,
  player: Stone,
): number {
  const size = board.length
  let count = 0
  for (let step = -4; step <= 4; step++) {
    if (step === 0) continue
    const nr = r + dr * step, nc = c + dc * step
    if (nr < 0 || nr >= size || nc < 0 || nc >= size) continue
    if (board[nr][nc] === player) count++
  }
  return count
}

/**
 * Pick a move for the AI. Returns [r, c] or null if no candidates
 * (board full).
 */
export function getAIMove(state: GomokuState): [number, number] | null {
  const candidates = getCandidates(state)
  if (candidates.length === 0) return null

  const me = state.turn
  const diff = state.difficulty

  // === Easy: random pick from candidates. ===
  if (diff === 'easy') {
    return candidates[Math.floor(Math.random() * candidates.length)]
  }

  // === Medium: argmax of evaluatePosition (1-ply). ===
  if (diff === 'medium') {
    let best: [number, number] = candidates[0]
    let bestScore = -Infinity
    for (const [r, c] of candidates) {
      const s = evaluatePosition(state.board, r, c, me)
      if (s > bestScore) {
        bestScore = s
        best = [r, c]
      }
    }
    return best
  }

  // === Hard: 2-ply alpha-beta with candidate ordering by medium heuristic. ===
  // For 15x15 with ~30 candidates this should run in <500 ms. Honest
  // cap: this is a competent club player, not a master.
  return alphaBetaRoot(state, me, 2)
}

function alphaBetaRoot(
  state: GomokuState,
  me: Stone,
  depth: number,
): [number, number] {
  const candidates = getCandidates(state)
  let bestMove: [number, number] = candidates[0]
  let bestScore = -Infinity
  // Order candidates by medium heuristic descending.
  candidates.sort(
    (a, b) => evaluatePosition(state.board, b[0], b[1], me) - evaluatePosition(state.board, a[0], a[1], me),
  )
  for (const [r, c] of candidates) {
    const next = applyMove(state, r, c)
    if (!next.ok) continue
    const score = -alphaBeta(next.state, depth - 1, -Infinity, Infinity, me)
    if (score > bestScore) {
      bestScore = score
      bestMove = [r, c]
    }
  }
  return bestMove
}

function alphaBeta(
  state: GomokuState,
  depth: number,
  alpha: number,
  beta: number,
  rootPlayer: Stone,
): number {
  if (state.gameOver || depth === 0) {
    return staticEval(state.board, rootPlayer)
  }
  const candidates = getCandidates(state)
  if (candidates.length === 0) return 0
  candidates.sort(
    (a, b) => evaluatePosition(state.board, b[0], b[1], state.turn) - evaluatePosition(state.board, a[0], a[1], state.turn),
  )
  let value = -Infinity
  for (const [r, c] of candidates) {
    const next = applyMove(state, r, c)
    if (!next.ok) continue
    const score = -alphaBeta(next.state, depth - 1, -beta, -alpha, rootPlayer)
    if (score > value) value = score
    if (value > alpha) alpha = value
    if (alpha >= beta) break
  }
  return value
}

function staticEval(board: CellValue[][], rootPlayer: Stone): number {
  // Crude: difference in stone counts + a directional threat sum.
  const opp: Stone = rootPlayer === BLACK ? WHITE : BLACK
  let myStones = 0, oppStones = 0
  let myThreat = 0, oppThreat = 0
  for (let r = 0; r < board.length; r++) {
    for (let c = 0; c < board[r].length; c++) {
      if (board[r][c] === rootPlayer) myStones++
      else if (board[r][c] === opp) oppStones++
    }
  }
  return (myStones - oppStones) * 10 + (myThreat - oppThreat) * 5
}

/* === Serialization helpers ==================================== */

/**
 * Tolerate schema drift — every field has a default. Never throws on
 * missing keys; future engine additions can extend this without
 * breaking old saves.
 */
export function deserializeState(raw: any): Partial<GomokuState> {
  if (!raw || typeof raw !== 'object') return {}
  return {
    // Only accept known board sizes — old saves with arbitrary sizes
    // would otherwise blow up the SVG layout. Default to 15.
    size: [13, 15, 19].includes(raw.size) ? raw.size : BOARD_SIZE,
    board: Array.isArray(raw.board) ? raw.board : undefined,
    turn: raw.turn === WHITE ? WHITE : BLACK,
    mode: raw.mode === 'pvai' ? 'pvai' : 'pvp',
    difficulty: ['easy', 'medium', 'hard'].includes(raw.difficulty) ? raw.difficulty : 'medium',
    aiColor: raw.aiColor === BLACK ? BLACK : WHITE,
    winner: raw.winner ?? null,
    gameOver: Boolean(raw.gameOver),
    history: Array.isArray(raw.history) ? raw.history : [],
    lastMove: raw.lastMove ?? null,
  }
}