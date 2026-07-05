/**
 * useGameSave — shared backend save layer for all games (2048, gomoku, go).
 *
 * Returns reactive state + load/save/clear helpers. `save()` is debounced
 * (default 500 ms) so rapid moves don't hammer the backend, and any
 * pending debounced save is flushed synchronously on `onScopeDispose`
 * so navigating away from the game page never loses the last move.
 *
 * The `state` blob is opaque to this composable — each game engine owns
 * its shape. We just round-trip JSON.
 */

import { onScopeDispose, ref, type Ref } from 'vue'
import { api, type GameSaveRead, type GameSaveUpsert } from '@/api'

export interface UseGameSaveOptions {
  /** Debounce window for auto-save. Default 500 ms. */
  debounceMs?: number
}

export interface UseGameSaveReturn {
  state: Ref<GameSaveRead | null>
  isLoading: Ref<boolean>
  isSaving: Ref<boolean>
  hasSave: Ref<boolean>
  lastSavedAt: Ref<string | null>
  error: Ref<string | null>
  load: () => Promise<void>
  /** Debounced — call freely on every state change. */
  save: (payload: GameSaveUpsert) => void
  /** Immediate (no debounce). Use for final flush / explicit save-now. */
  saveNow: (payload: GameSaveUpsert) => Promise<void>
  clear: () => Promise<void>
}

export function useGameSave(
  slug: string,
  opts: UseGameSaveOptions = {},
): UseGameSaveReturn {
  const debounceMs = opts.debounceMs ?? 500

  const state = ref<GameSaveRead | null>(null)
  const isLoading = ref(false)
  const isSaving = ref(false)
  const hasSave = ref(false)
  const lastSavedAt = ref<string | null>(null)
  const error = ref<string | null>(null)

  let pendingPayload: GameSaveUpsert | null = null
  let debounceHandle: ReturnType<typeof setTimeout> | null = null

  function applyRead(data: GameSaveRead) {
    state.value = data
    hasSave.value = true
    lastSavedAt.value = data.updated_at
  }

  async function load() {
    isLoading.value = true
    error.value = null
    try {
      const { data } = await api.getGameSave(slug)
      if (data) {
        applyRead(data)
      } else {
        state.value = null
        hasSave.value = false
        lastSavedAt.value = null
      }
    } catch (e: any) {
      // 404 → "no save yet", not an error worth surfacing.
      if (e?.response?.status === 404) {
        state.value = null
        hasSave.value = false
        return
      }
      error.value = e?.message ?? 'Failed to load save'
    } finally {
      isLoading.value = false
    }
  }

  async function doSave(payload: GameSaveUpsert): Promise<void> {
    isSaving.value = true
    error.value = null
    try {
      const { data } = await api.putGameSave(slug, payload)
      applyRead(data)
    } catch (e: any) {
      error.value = e?.message ?? 'Failed to save'
    } finally {
      isSaving.value = false
    }
  }

  function flush() {
    if (debounceHandle != null) {
      clearTimeout(debounceHandle)
      debounceHandle = null
    }
    if (pendingPayload != null) {
      const payload = pendingPayload
      pendingPayload = null
      void doSave(payload)
    }
  }

  function save(payload: GameSaveUpsert) {
    pendingPayload = payload
    if (debounceHandle != null) clearTimeout(debounceHandle)
    debounceHandle = setTimeout(() => {
      debounceHandle = null
      if (pendingPayload != null) {
        const p = pendingPayload
        pendingPayload = null
        void doSave(p)
      }
    }, debounceMs)
  }

  async function saveNow(payload: GameSaveUpsert): Promise<void> {
    // Cancel any debounce, then send immediately.
    if (debounceHandle != null) {
      clearTimeout(debounceHandle)
      debounceHandle = null
    }
    pendingPayload = null
    await doSave(payload)
  }

  async function clear() {
    // Drop any pending save so it doesn't fire after the delete.
    if (debounceHandle != null) {
      clearTimeout(debounceHandle)
      debounceHandle = null
    }
    pendingPayload = null
    try {
      await api.deleteGameSave(slug)
    } catch (e: any) {
      // 404 from delete is harmless (idempotent).
      if (e?.response?.status !== 404) {
        error.value = e?.message ?? 'Failed to clear save'
      }
    }
    state.value = null
    hasSave.value = false
    lastSavedAt.value = null
  }

  // On scope dispose (component unmount or async setup teardown),
  // synchronously flush any pending save. This is the "navigate away
  // without losing your last move" guarantee.
  onScopeDispose(() => {
    flush()
  })

  return {
    state,
    isLoading,
    isSaving,
    hasSave,
    lastSavedAt,
    error,
    load,
    save,
    saveNow,
    clear,
  }
}