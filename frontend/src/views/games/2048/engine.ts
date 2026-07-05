/**
 * 2048 engine — pure TS, no Vue, no DOM, no localStorage.
 *
 * All move logic lives here. The Vue view binds reactive refs to
 * `createInitialState()` / `applyMove()` results and renders the board
 * from the resulting state.
 *
 * State shape is JSON-serializable so it can be persisted as the
 * `state_json` blob via useGameSave.
 */

export const SIZE = 4

export type Cell = number | null
export type Board = Cell[][]
export type Direction = 'left' | 'right' | 'up' | 'down'

export interface State2048 {
  board: Board
  score: number
  best: number
  hasWon: boolean
  /**
   * Monotonically increasing counter used by the view to give each
   * tile a unique :key for `<transition-group>`. Pre-2.x Vue keys
   * recycled across moves would break the slide animation.
   */
  nextId: number
}

export interface MoveResult {
  state: State2048
  moved: boolean
  /** True exactly once per game when a merge produces 2048. */
  won: boolean
  gameOver: boolean
}

function emptyBoard(): Board {
  return Array.from({ length: SIZE }, () =>
    Array.from({ length: SIZE }, () => null as Cell),
  )
}

export function cloneBoard(b: Board): Board {
  return b.map((row) => [...row])
}

function emptyCells(b: Board): [number, number][] {
  const out: [number, number][] = []
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (b[r][c] === null) out.push([r, c])
    }
  }
  return out
}

export function createInitialState(prev?: Partial<State2048>): State2048 {
  const state: State2048 = {
    board: emptyBoard(),
    score: prev?.score ?? 0,
    best: prev?.best ?? 0,
    hasWon: false,
    nextId: prev?.nextId ?? 1,
  }
  // Two starting tiles. We use Math.random — saves happen AFTER spawn,
  // so the persisted board reflects the visible state exactly.
  spawn(state)
  spawn(state)
  return state
}

/**
 * Place a 2 (90%) or 4 (10%) at a random empty cell. Mutates `state`.
 * Returns true if a tile was placed.
 */
export function spawn(state: State2048): boolean {
  const cells = emptyCells(state.board)
  if (cells.length === 0) return false
  const [r, c] = cells[Math.floor(Math.random() * cells.length)]
  state.board[r][c] = Math.random() < 0.9 ? 2 : 4
  state.nextId++
  return true
}

export function boardsEqual(a: Board, b: Board): boolean {
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (a[r][c] !== b[r][c]) return false
    }
  }
  return true
}

export function isGameOver(b: Board): boolean {
  for (let r = 0; r < SIZE; r++) {
    for (let c = 0; c < SIZE; c++) {
      if (b[r][c] === null) return false
      if (c + 1 < SIZE && b[r][c] === b[r][c + 1]) return false
      if (r + 1 < SIZE && b[r][c] === b[r + 1][c]) return false
    }
  }
  return true
}

/* === Move math === */

function rotateForMove(b: Board, dir: Direction): Board {
  if (dir === 'left') return b.map((row) => [...row])
  if (dir === 'right') return b.map((row) => [...row].reverse())
  if (dir === 'up') {
    const nb: Board = emptyBoard()
    for (let r = 0; r < SIZE; r++)
      for (let c = 0; c < SIZE; c++) nb[c][r] = b[r][c]
    return nb
  }
  // down
  const nb: Board = emptyBoard()
  for (let r = 0; r < SIZE; r++)
    for (let c = 0; c < SIZE; c++) nb[c][SIZE - 1 - r] = b[r][c]
  return nb
}

function rotateBack(b: Board, dir: Direction): Board {
  if (dir === 'left') return b
  if (dir === 'right') return b.map((row) => [...row].reverse())
  if (dir === 'down') {
    const nb: Board = emptyBoard()
    for (let r = 0; r < SIZE; r++)
      for (let c = 0; c < SIZE; c++) nb[SIZE - 1 - c][r] = b[r][c]
    return nb
  }
  // up
  const nb: Board = emptyBoard()
  for (let r = 0; r < SIZE; r++)
    for (let c = 0; c < SIZE; c++) nb[c][r] = b[r][SIZE - 1 - c]
  return nb
}

function slideLeft(b: Board): { board: Board; scoreGained: number; won: boolean } {
  let scoreGained = 0
  let won = false
  const nb: Board = b.map((row) => {
    const arr = row.filter((v): v is number => v !== null)
    const merged: Cell[] = []
    let i = 0
    while (i < arr.length) {
      if (i + 1 < arr.length && arr[i] === arr[i + 1]) {
        const v = arr[i] * 2
        merged.push(v)
        scoreGained += v
        if (v === 2048) won = true
        i += 2
      } else {
        merged.push(arr[i])
        i++
      }
    }
    while (merged.length < SIZE) merged.push(null)
    return merged
  })
  return { board: nb, scoreGained, won }
}

/**
 * Apply a move. Returns a NEW state (immutable) so the view can diff
 * and react. `moved` is false when the move would not change the
 * board — caller should NOT spawn a new tile in that case.
 */
export function applyMove(prev: State2048, dir: Direction): MoveResult {
  const rotated = rotateForMove(prev.board, dir)
  const { board: slid, scoreGained, won } = slideLeft(rotated)
  const finalBoard = rotateBack(slid, dir)
  if (!boardsEqual(finalBoard, prev.board)) {
    const nextBoard = cloneBoard(finalBoard)
    const nextScore = prev.score + scoreGained
    const nextBest = Math.max(prev.best, nextScore)
    const draft: State2048 = {
      board: nextBoard,
      score: nextScore,
      best: nextBest,
      hasWon: prev.hasWon || won,
      nextId: prev.nextId,
    }
    spawn(draft)
    return {
      state: draft,
      moved: true,
      won: won && !prev.hasWon,
      gameOver: isGameOver(draft.board),
    }
  }
  return { state: prev, moved: false, won: false, gameOver: isGameOver(prev.board) }
}

/**
 * Reset to a fresh state. Used by "新游戏" button.
 */
export function newGameState(prev?: Partial<State2048>): State2048 {
  return createInitialState({ best: prev?.best ?? 0 })
}