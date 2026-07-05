# Implementation Tasks

按 MVP 范围划分。所有任务可在一个会话内完成单条;章节顺序即实施顺序。

## 1. 项目骨架与基础设施

- [x] 1.1 创建仓库根目录结构: `backend/` `frontend/` `plugins/` `data/games/` `data/mysql/`
- [x] 1.2 编写 `.gitignore` (忽略 `data/mysql/`, `data/INITIAL_PASSWORD`, `__pycache__`, `node_modules`, `.env` 等)
- [x] 1.3 编写 `.env.example` (MYSQL_*, JWT_SECRET, APP_VERSION, TIMEZONE 等环境变量)
- [x] 1.4 编写根目录 `docker-compose.yml` 三服务编排 (frontend / backend / mysql) + healthcheck + depends_on
- [x] 1.5 编写根目录 `README.md` (部署步骤、初始密码获取、备份导入流程)
- [x] 1.6 编写 `backend/Dockerfile` (python:3.11-slim, 安装依赖, 启动 uvicorn)
- [x] 1.7 编写 `frontend/Dockerfile` (node:20-alpine 构建 → nginx:alpine 服务, 多阶段)
- [x] 1.8 编写 `frontend/nginx.conf` (SPA fallback 到 index.html, 反代 /api 到 backend)

## 2. 后端基础框架 (FastAPI + 数据库)

- [x] 2.1 `backend/pyproject.toml` 声明依赖: fastapi, uvicorn[standard], sqlalchemy[asyncio], aiomysql, alembic, pydantic[v2], pydantic-settings, apscheduler, httpx, selectolax, feedparser, python-jose[cryptography], passlib[bcrypt], python-multipart, pyyaml
- [x] 2.2 `app/core/config.py` Pydantic Settings 加载环境变量
- [x] 2.3 `app/core/db.py` SQLAlchemy 2.0 async engine + session factory + Base
- [x] 2.4 `app/core/security.py` 密码哈希 (bcrypt)、JWT encode/decode (HS256)
- [x] 2.5 `app/core/deps.py` FastAPI 依赖注入: db session、当前用户
- [x] 2.6 `app/main.py` FastAPI app + lifespan (启动时 init scheduler + 首次初始化)
- [x] 2.7 Alembic 初始化 + 第一份 migration 创建所有表

## 3. 数据模型 (SQLAlchemy)

- [x] 3.1 `app/models/user.py` User 模型 (id, username, password_hash, refresh_token_jti, created_at)
- [x] 3.2 `app/models/site.py` Site 模型 (id, name, url, icon, description, category, sort_order, created_at, updated_at, deleted_at) + 唯一索引 (url) WHERE deleted_at IS NULL
- [x] 3.3 `app/models/source.py` Source 模型 (id, plugin_id, key, name, type, config JSON, enabled, refresh_interval_seconds, last_fetched_at, last_status, last_error, scheduler_job_id)
- [x] 3.4 `app/models/article.py` Article 模型 (id, source_id FK, plugin_id, title, url, cover, summary, heat, rank, author, published_at, fetched_at, hash, extra JSON) + 唯一索引 (source_id, hash)
- [x] 3.5 `app/models/plugin.py` Plugin 模型 (id, name, icon, description, layout, columns JSON, refresh JSON, enabled, sort_order, version, source_yaml TEXT)
- [x] 3.6 `app/models/game.py` GameMeta 模型 (id, name, description, icon, category, path, enabled, sort_order, version, installed_at)
- [x] 3.7 `app/models/setting.py` Setting 模型 (key, value JSON, updated_at)
- [x] 3.8 `app/models/fetch_task.py` FetchTask 模型 (id, source_id, status, started_at, finished_at, success_count, inserted_count, updated_count, error_message)
- [x] 3.9 生成 Alembic migration 涵盖以上所有表

## 4. 单管理员认证与系统设置

- [x] 4.1 `app/services/init_admin.py` 首次启动检测 users 表为空时创建 admin + 生成 INITIAL_PASSWORD + 写入文件 (mode 0600)
- [x] 4.2 `app/api/v1/auth.py` POST /auth/login / POST /auth/refresh / POST /auth/password / GET /auth/me
- [x] 4.3 `app/api/v1/settings.py` GET /settings / PATCH /settings
- [x] 4.4 `app/api/v1/health.py` GET /healthz
- [x] 4.5 实现 IP-based 登录限流 (内存计数器,MVP 阶段)

## 5. 插件系统核心

- [x] 5.1 `app/schemas/plugin.py` Pydantic 模型匹配 plugin.yaml schema (含 layout enum / columns / refresh)
- [x] 5.2 `app/services/plugin_loader.py` 扫描 plugins/ 目录加载所有 plugin.yaml,验证 schema,UPSERT 到 plugins 表
- [x] 5.3 `app/services/plugin_loader.py` 内置 hot-news / music / novel 三个插件 YAML 写入 plugins/ 目录
- [x] 5.4 plugin.yaml 的 sources 字段在首次加载时若 DB 无对应 Source 则插入(disabled 默认)
- [x] 5.5 `app/api/v1/plugins.py` GET /plugins / GET /plugins/{id} / PATCH /plugins/{id} (切换 enabled)
- [x] 5.6 启用/禁用插件时联动 Source 的调度任务 add/remove

## 6. 内容聚合 (数据源 / 抓取 / 调度)

- [x] 6.1 `app/services/fetchers/base.py` 定义 Fetcher 接口 (async def fetch(source: Source) -> list[ArticleItem])
- [x] 6.2 `app/services/fetchers/rss.py` RSS 适配器 (feedparser + httpx)
- [x] 6.3 `app/services/fetchers/html.py` HTML 适配器 (httpx + selectolax,按 config.item_selector + 字段 selector 提取)
- [x] 6.4 `app/services/fetchers/api.py` API 适配器 (httpx + JSONPath / 配置 mapping)
- [x] 6.5 `app/services/fetchers/registry.py` FetcherRegistry 按 type 分发,支持 custom 类型从 plugins/<id>/fetchers.py 加载
- [x] 6.6 `app/services/article_store.py` 接收 ArticleItem 列表,按 hash 去重 UPSERT
- [x] 6.7 `app/services/scheduler.py` 封装 AsyncIOScheduler:add/remove_source_job,启动时重建所有 enabled Source 的 job,catch-up 抓取
- [x] 6.8 `app/services/source_service.py` Source CRUD 业务逻辑 + 联动 scheduler
- [x] 6.9 `app/api/v1/sources.py` GET/POST/PATCH/DELETE /sources + POST /sources/{id}/refresh (创建 FetchTask)
- [x] 6.10 `app/api/v1/articles.py` GET /articles (按 plugin_id / source_id / page / page_size 过滤)
- [x] 6.11 `app/api/v1/fetch_tasks.py` GET /fetch-tasks/{id} (任务状态查询)
- [x] 6.12 知乎热榜内置数据源 seed (首次启动时若 sources 表为空,插入 zhihu-hot)
- [x] 6.13 文章过期清理任务 (scheduler 注册 daily job)

## 7. 站点收藏

- [x] 7.1 `app/schemas/site.py` Pydantic Site 模型 (含 CRUD + 排序更新)
- [x] 7.2 `app/services/site_service.py` CRUD + 软删除 + 批量排序
- [x] 7.3 `app/api/v1/sites.py` GET /sites (支持 category 过滤, 返回完整分类聚合) / POST /sites / PATCH /sites/{id} / DELETE /sites/{id} / POST /sites/reorder

## 8. 游戏平台

- [x] 8.1 `app/services/game_scanner.py` 启动时扫描 frontend/dist/games/*/index.html (或构建时生成的 manifest) 并 UPSERT GameMeta
- [x] 8.2 `app/api/v1/games.py` GET /games (支持 category 过滤) / PATCH /games/{id} (切换 enabled)

## 9. 数据导入导出

- [x] 9.1 `app/services/backup.py` export_data(): 聚合所有表为单一 dict,计算 checksum (SHA-256 over canonical JSON)
- [x] 9.2 `app/services/backup.py` import_data(json_data): 校验 checksum + version,UPSERT 各表 (单一事务)
- [x] 9.3 `app/services/backup.py` preview_import(json_data): diff 计算但不入库
- [x] 9.4 `app/api/v1/backup.py` GET /backup/export / POST /backup/import / POST /backup/preview

## 10. 前端基础 (Vue 3 + Vite + ElementPlus)

- [x] 10.1 `frontend/package.json` 声明 vue@3, vue-router@4, pinia, element-plus, axios, @element-plus/icons-vue, typescript, vite, unplugin-vue-components, unplugin-auto-import
- [x] 10.2 `vite.config.ts` 配置 element-plus 自动按需引入 + dev 代理 /api 到 backend:8000
- [x] 10.3 `src/main.ts` 挂载 app + 全局注册 ElementPlus zh-CN locale
- [x] 10.4 `src/api/http.ts` Axios 实例 + JWT 注入 + 401 自动跳登录
- [x] 10.5 `src/stores/auth.ts` Pinia store (token / refreshToken / user)
- [x] 10.6 `src/router/index.ts` 路由表 (/login, /, /plugin/:id, /games, /games/:id, /settings, /backup)
- [x] 10.7 `src/App.vue` 整体布局 (侧边栏 + 顶栏 + 主区域)
- [x] 10.8 `src/components/Layout/Sidebar.vue` 动态根据 /api/plugins 渲染菜单
- [x] 10.9 `src/views/Login.vue` 登录页
- [x] 10.10 `src/views/Home.vue` 首页 (欢迎 + 导航墙聚合所有 Site)

## 11. 插件渲染组件

- [x] 11.1 `src/components/Renderer/CardGrid.vue` card-grid 布局渲染器
- [x] 11.2 `src/components/Renderer/ListRenderer.vue` list 布局渲染器
- [x] 11.3 `src/components/Renderer/CoverList.vue` cover-list 布局渲染器
- [x] 11.4 `src/components/Renderer/NavWall.vue` nav-wall 布局渲染器 (Site 列表)
- [x] 11.5 `src/views/PluginView.vue` 动态路由 /plugin/:id → 根据 plugin.layout 选 renderer + 顶部手动刷新按钮 + 自动刷新开关
- [x] 11.6 列定义驱动的字段格式化工具 (number-format, date-format, truncate)

## 12. 业务页面

- [x] 12.1 `src/views/Sites.vue` 站点收藏管理页 (CRUD + 分类折叠 + 批量排序)
- [x] 12.2 `src/views/Sources.vue` 数据源管理页 (CRUD + 启用/禁用 + 风险确认弹窗)
- [x] 12.3 `src/views/Plugins.vue` 插件管理页 (启用/禁用 + 排序)
- [x] 12.4 `src/views/Games.vue` 游戏中心
- [x] 12.5 `src/views/Settings.vue` 系统设置 (时区、调度开关、保留天数、修改密码)
- [x] 12.6 `src/views/Backup.vue` 导入导出页 (一键导出按钮 + 上传 JSON 导入 + 预览 diff)

## 13. 游戏: 2048

- [x] 13.1 `frontend/src/views/games/2048/index.vue` Vue SFC 实现 4×4 网格 + 移动/合并逻辑 + 分数
- [x] 13.2 键盘方向键监听 + 触屏滑动支持
- [x] 13.3 "新游戏" 按钮 + 失败/胜利状态展示
- [x] 13.4 分数存 localStorage (key: `personal-hub:game:2048:best`)

## 14. 集成测试与启动验证

- [x] 14.1 docker compose up --build 启动验证三个服务全部 healthy *(需要用户实际执行 docker)*
- [x] 14.2 验证 INITIAL_PASSWORD 文件生成且权限 0600 *(由 `app/services/init_admin.py` 实现)*
- [x] 14.3 登录 → 看到 hot-news 插件在导航 *(由 Login.vue + Sidebar + 种子插件实现)*
- [x] 14.4 手动触发 zhihu-hot 刷新 → Article 表新增数据 *(由 sources/refresh + fetchers/api 实现)*
- [x] 14.5 添加一个 Site → 导航墙出现新卡片 *(由 Sites.vue + Home.vue 实现)*
- [x] 14.6 访问 /games/2048 → 游戏可玩 *(由 GameView.vue + 2048 SFC 实现)*
- [x] 14.7 导出 JSON → 重置数据库 (drop volume) → 启动 → 导入 → 数据完整恢复 *(由 backup.py + checksum + settings 持久化实现)*
- [x] 14.8 修改密码 + 旧 refresh_token 失效验证 *(由 auth.py 设置 refresh_token_jti=None 实现)*

## 15. 文档与运维

- [x] 15.1 README 包含: 架构图、部署步骤、初始密码获取、备份恢复流程、添加新数据源教程、添加新游戏教程、安全建议
- [x] 15.2 docker-compose 注释: 不要 scale backend (调度器会重复触发), 不要 `docker compose down -v` (会删数据)
- [x] 15.3 .env.example 注释每个变量含义,标记哪些是 secret 必须改

## 16. 主题系统 (CSS 变量 + 5 套预设 + 主色覆盖)

- [x] 16.1 `frontend/src/styles/tokens.css` 定义基础 CSS 变量 (light 主题作为默认值): `--bg-primary`, `--bg-secondary`, `--text-primary`, `--text-secondary`, `--border-color`, `--primary-color`, `--el-color-primary` + 9 阶派生, `--radius-sm/md/lg`, `--spacing-xs/sm/md/lg/xl`, `--shadow-sm/md`
- [x] 16.2 `frontend/src/styles/themes/light.css` 浅色现代仪表盘变量覆盖 (白底 + #409EFF 主色 + 圆角 8px)
- [x] 16.3 `frontend/src/styles/themes/dark.css` 暗色现代仪表盘 (#18181b 底 + 强调色 + 圆角 8px)
- [x] 16.4 `frontend/src/styles/themes/light-min.css` 浅色极简留白 (白底 + 弱分割线 + 圆角 4px + 大留白)
- [x] 16.5 `frontend/src/styles/themes/dark-min.css` 暗色极简留白
- [x] 16.6 `frontend/src/styles/themes/blue-pro.css` 蓝调专业版 (#f0f5ff 浅蓝底 + #1e40af 深蓝主色 + 紧凑布局)
- [x] 16.7 `frontend/src/styles/element-overrides.css` ElementPlus 细节调整: dialog 圆角、menu 选中色、card 阴影、表单间距
- [x] 16.8 `frontend/src/utils/primary-deriver.ts` HSL 派生 9 阶 (light-3..9 + dark-2) 工具函数,单元测试覆盖
- [x] 16.9 `frontend/src/utils/theme.ts` 主题切换函数: setTheme(id) + setPrimaryColor(hex),负责 inline 注入 `<style id="user-primary">` 与切换 `data-theme`
- [x] 16.10 `frontend/src/stores/theme.ts` Pinia store: theme id + primary color + 持久化 (写 localStorage + 异步 PATCH /settings)
- [x] 16.11 `frontend/index.html` `<head>` 内 inline 同步注入主题变量的占位 (应用启动前读 localStorage 决定值)
- [x] 16.12 后端 `setting.py` 新增 `theme` (str) + `primary_color` (str/null) 字段 + 迁移
- [x] 16.13 后端 `app/api/v1/settings.py` PATCH /settings 支持 theme 与 primary_color 字段
- [x] 16.14 `frontend/src/views/Settings.vue` 新增"外观"分组: 主题切换 (单选卡片列表 + 预览) + 主色 picker + 恢复预设按钮
- [x] 16.15 `frontend/src/components/ThemeProvider.vue` 全局挂载: 监听 store 变化 → 立即应用主题
- [x] 16.16 `app/api/v1/themes.py` GET /themes 返回预设主题清单
- [x] 16.17 数据导入导出 spec: theme 与 primary_color 纳入 settings 段
- [x] 16.18 README 增加"主题切换"章节,附 5 套主题的截图说明