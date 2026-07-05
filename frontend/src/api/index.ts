import http from './http'

export interface Site {
  id: number
  name: string
  url: string
  icon?: string | null
  description?: string | null
  category: string
  sort_order: number
  is_favorited: boolean
  embed_mode: 'new_tab' | 'iframe'
  created_at: string
  updated_at: string
}

export interface Plugin {
  id: string
  name: string
  icon: string
  description?: string | null
  layout: string
  columns: any[]
  refresh: any
  enabled: boolean
  sort_order: number
  version: string
  source_count: number
}

export interface Article {
  id: number
  source_id: number
  plugin_id: string
  title: string
  url: string
  cover?: string | null
  summary?: string | null
  heat: number
  rank: number
  author?: string | null
  published_at?: string | null
  fetched_at: string
  extra: Record<string, any>
}

export interface ArticleList {
  items: Article[]
  total: number
  page: number
  page_size: number
  has_more: boolean
}

export interface Source {
  id: number
  plugin_id: string
  key: string
  name: string
  type: string
  config: Record<string, any>
  enabled: boolean
  refresh_interval_seconds: number
  last_fetched_at?: string | null
  last_status: string
  last_error?: string | null
  // hot-news-spotlight: when consecutive_failures >= 2 AND this is
  // true, SchedulerService falls back to playwright for that source.
  consecutive_failures?: number
  fallback_enabled?: boolean
}

export interface Game {
  id: string
  name: string
  description?: string | null
  icon: string
  category: string
  path: string
  enabled: boolean
  sort_order: number
  version: string
  installed_at: string
}

export interface GameSaveSummary {
  game_slug: string
  mode: string | null
  difficulty: string | null
  updated_at: string
}

export interface GameSaveUpsert {
  state: Record<string, any>
  mode?: string | null
  difficulty?: string | null
}

export interface GameSaveRead extends GameSaveUpsert {
  game_slug: string
  created_at: string
  updated_at: string
}

export interface Theme {
  id: string
  name: string
  description: string
}

export interface POI {
  id: number
  name: string
  category: string
  lat: number
  lng: number
  address?: string | null
  source_id?: string | null
  source_url?: string | null
  tags: string[]
  extra: Record<string, any>
  distance_km?: number | null
  map_url?: string | null
  created_at: string
  updated_at: string
}

export interface POIList {
  items: POI[]
  total: number
  page: number
  page_size: number
  has_more: boolean
}

export type TodoContentType = 'plain' | 'rich' | 'markdown' | 'code'
export type TodoStatus = 'pending' | 'done'
export type TodoPriority = 'low' | 'normal' | 'high'

export interface Todo {
  id: number
  title: string
  content_type: TodoContentType
  body: string | null
  body_html: string | null
  body_json: Record<string, any> | null
  status: TodoStatus
  priority: TodoPriority
  category: string
  tags: string[]
  code_language: string | null
  due_at: string | null
  sort_order: number
  created_at: string
  updated_at: string
  completed_at: string | null
}

export interface TodoList {
  items: Todo[]
  total: number
  page: number
  page_size: number
  has_more: boolean
}

export interface TodoCreate {
  title: string
  content_type?: TodoContentType
  body?: string | null
  body_json?: Record<string, any> | null
  status?: TodoStatus
  priority?: TodoPriority
  category?: string
  tags?: string[]
  code_language?: string | null
  due_at?: string | null
  sort_order?: number
}

export const api = {
  // auth
  login: (username: string, password: string) =>
    http.post('/auth/login', { username, password }),
  refresh: (refresh_token: string) => http.post('/auth/refresh', { refresh_token }),
  changePassword: (old_password: string, new_password: string) =>
    http.post('/auth/password', { old_password, new_password }),
  me: () => http.get('/auth/me'),

  // plugins
  listPlugins: () => http.get<Plugin[]>('/plugins'),
  getPlugin: (id: string) => http.get<Plugin>(`/plugins/${id}`),
  patchPlugin: (id: string, body: { enabled?: boolean; sort_order?: number }) =>
    http.patch<Plugin>(`/plugins/${id}`, body),

  // articles
  listArticles: (params: {
    plugin_id?: string
    source_id?: number
    page?: number
    page_size?: number
  }) => http.get<ArticleList>('/articles', { params }),
  getArticle: (id: number) => http.get<Article>(`/articles/${id}`),

  // sources
  listSources: (plugin_id?: string) =>
    http.get<Source[]>('/sources', { params: { plugin_id } }),
  getSource: (id: number) => http.get<Source>(`/sources/${id}`),
  createSource: (body: Partial<Source>) => http.post<Source>('/sources', body),
  updateSource: (id: number, body: Partial<Source>) =>
    http.patch<Source>(`/sources/${id}`, body),
  deleteSource: (id: number) => http.delete(`/sources/${id}`),
  refreshSource: (id: number) => http.post(`/sources/${id}/refresh`),

  // sites
  listSites: (category?: string) =>
    http.get<Site[]>('/sites', { params: { category } }),
  listSitesGrouped: () =>
    http.get<{ category: string; sites: Site[] }[]>('/sites/grouped'),
  createSite: (body: Partial<Site>) => http.post<Site>('/sites', body),
  updateSite: (id: number, body: Partial<Site>) =>
    http.patch<Site>(`/sites/${id}`, body),
  deleteSite: (id: number) => http.delete(`/sites/${id}`),
  reorderSites: (items: { id: number; sort_order: number }[]) =>
    http.post('/sites/reorder', { items }),
  fetchSiteMeta: (url: string) =>
    http.get<{ title: string | null; icon: string | null }>('/sites/fetch-meta', { params: { url } }),
  listFavoriteSites: () => http.get<Site[]>('/sites/favorites'),
  toggleFavoriteSite: (id: number) => http.post<Site>(`/sites/${id}/favorite`),
  /**
   * Server-side favicon fetch — used when the user favorites a site
   * that has no icon yet, or when a previously-cached icon URL broke.
   * Returns the new icon as a data URL (base64) so it persists even
   * if the upstream site goes away or changes its icon path.
   */
  refreshSiteIcon: (id: number) =>
    http.post<{ id: number; icon: string; bytes: number; content_type: string }>(
      `/sites/${id}/refresh-icon`,
    ),
  getSiteEmbedHtml: (id: number) =>
    http.get<string>(`/sites/${id}/embed-html`, { responseType: 'text' }),

  // games
  listGames: (category?: string) =>
    http.get<Game[]>('/games', { params: { category } }),
  patchGame: (id: string, body: { enabled?: boolean; sort_order?: number }) =>
    http.patch<Game>(`/games/${id}`, body),

  // game saves (per-user mid-game state)
  listGameSaves: () => http.get<GameSaveSummary[]>('/games/saves'),
  getGameSave: (slug: string) =>
    http.get<GameSaveRead>(`/games/saves/${encodeURIComponent(slug)}`),
  putGameSave: (slug: string, body: GameSaveUpsert) =>
    http.put<GameSaveRead>(`/games/saves/${encodeURIComponent(slug)}`, body),
  deleteGameSave: (slug: string) =>
    http.delete(`/games/saves/${encodeURIComponent(slug)}`),

  // settings
  getSettings: () => http.get('/settings'),
  updateSettings: (body: Record<string, any>) => http.patch('/settings', body),

  // themes
  listThemes: () => http.get<Theme[]>('/themes'),

  // backup
  exportBackup: () => http.get('/backup/export', { responseType: 'blob' }),
  previewImport: (data: any) => http.post('/backup/preview', { data }),
  importBackup: (data: any) => http.post('/backup/import', { data }),

  // explore (周边)
  listPois: (params: {
    lat?: number
    lng?: number
    radius_km?: number
    category?: string
    page?: number
    page_size?: number
  }) => http.get<POIList>('/explore/pois', { params }),
  getPoi: (id: number) => http.get<POI>(`/explore/pois/${id}`),
  createPoi: (body: Partial<POI>) => http.post<POI>('/explore/pois', body),
  updatePoi: (id: number, body: Partial<POI>) => http.patch<POI>(`/explore/pois/${id}`, body),
  deletePoi: (id: number) => http.delete(`/explore/pois/${id}`),
  syncPoisFromGaode: (body: {
    lat: number
    lng: number
    radius_km?: number
    keywords?: string[]
    page_size?: number
    category?: string
  }) => http.post<{ added: number; updated: number; fetched: number }>(
    '/explore/pois/sync-from-gaode', body,
  ),
  searchPois: (body: { keyword: string; lat: number; lng: number; radius_km?: number; page_size?: number }) =>
    http.post<{ items: POI[]; total: number }>('/explore/pois/search', body),
  getRoute: (body: {
    from_lat: number; from_lng: number
    to_lat: number; to_lng: number
    mode?: 'walking' | 'driving' | 'transit'
  }) => http.post<{
    polyline: [number, number][]
    distance_m: number
    duration_s: number
  }>('/explore/route', body),

  // todos
  listTodos: (params?: {
    status?: 'pending' | 'done'
    category?: string
    search?: string
    page?: number
    page_size?: number
  }) => http.get<TodoList>('/todos', { params }),
  getTodo: (id: number) => http.get<Todo>(`/todos/${id}`),
  createTodo: (body: TodoCreate) => http.post<Todo>('/todos', body),
  updateTodo: (id: number, body: Partial<TodoCreate>) => http.patch<Todo>(`/todos/${id}`, body),
  deleteTodo: (id: number) => http.delete(`/todos/${id}`),
  toggleTodo: (id: number) => http.post<Todo>(`/todos/${id}/toggle`),
}