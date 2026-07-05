## Why

浏览器书签散乱、收藏夹分类僵化,主流门户的「热门推荐」被算法绑架且无法跨站点聚合,主流平台的榜单分散在不同 App 里,小型休闲游戏需要单独下载且无统一入口——本项目把「个人收藏的站点」「自动抓取的热点元数据」「本地小游戏」三者整合成**单一部署、单管理员、可一键 Docker 启动的个人聚合门户**,让用户在一个地址就完成「打开今天的热点、看一眼音乐榜单、玩一局 2048」三件事,并能随个人需求通过插件机制扩展新板块。

## What Changes

- **新增** FastAPI 后端 + Vue 3 前端 + MySQL 持久化的三服务 docker-compose 编排,支持 `docker compose up` 一键启动
- **新增** 单管理员账号体系:首次部署自动初始化管理员密码,后续通过 JWT 登录;所有数据归属该管理员
- **新增** 站点收藏 (Site) 模块:手动管理 URL / 名称 / 图标 / 分类,前端以导航墙形式展示,可按分类折叠
- **新增** 内容聚合器:从已配置的数据源 (Source) 抓取元数据(标题/封面/链接/热度等),写入统一的 `articles` 表;**仅抓取元数据,正文跳转原站消费**
- **新增** 声明式插件系统:插件通过 YAML 描述(id / name / icon / layout / columns / refresh / sources),前端按插件元数据动态生成菜单与渲染风格,新增板块**不需要修改核心代码**
- **新增** APScheduler 单进程内定时调度:每个数据源可独立配置自动刷新间隔,前端支持手动触发立即刷新
- **新增** 游戏平台:独立 SPA 子路由承载游戏逻辑,MVP 内置 2048 一款游戏
- **新增** 数据可移植性:一键导出 JSON (站点收藏 + 插件/数据源配置 + 抓取历史),支持在全新部署后导入还原
- **新增** MVP 内置一个数据源:**知乎热榜**(公开 JSON API,作为可运行演示)

## Capabilities

### New Capabilities

- `site-bookmark`: 站点收藏与导航墙 — 手动管理常用站点的元数据与展示
- `content-aggregator`: 内容抓取与聚合 — 数据源配置、调度、抓取、Article 存储与查询
- `plugin-system`: 插件描述与渲染契约 — plugin.yaml schema、前端按插件动态渲染、运行时启用/禁用
- `game-platform`: 游戏注册与 SPA 承载 — GameMeta 表、路由懒加载、独立游戏模块
- `data-portability`: 导入导出与可移植性 — 快照生成、校验、二次部署后还原
- `auth-config`: 单管理员认证与系统配置 — 首次初始化、JWT 登录、系统设置项 (时区、调度开关等)
- `theme-system`: 用户可切换的预设主题 + 主色覆盖 — 5 套主流预设、CSS 变量驱动、ElementPlus 联动、双写持久化

### Modified Capabilities

无(空仓库起步,不存在需要修改的现有能力)。

## Impact

**新增代码**(本次变更全部为新增):

- `backend/` — FastAPI 应用 (Python 3.11+)
  - `app/main.py` 应用入口、生命周期、调度器挂载
  - `app/models/` SQLAlchemy 2.0 模型 (Site / Source / Article / Plugin / GameMeta / User / Setting / Backup)
  - `app/schemas/` Pydantic 模型
  - `app/api/v1/` REST 路由 (按 capability 拆模块)
  - `app/services/` 业务逻辑 (爬虫/调度/导入导出)
  - `app/plugins/` 插件加载器与适配器
  - `app/core/` 配置、安全、依赖注入
  - `migrations/` Alembic 数据库迁移
  - `pyproject.toml` 依赖声明
  - `Dockerfile`
- `frontend/` — Vue 3 应用 (Node 20+)
  - `src/views/` 视图 (Home / Plugins / Games / Settings / Login)
  - `src/components/` 通用组件 (PluginRenderer / CardGrid / ItemList / 等)
  - `src/api/` Axios 封装与各 capability API client
  - `src/stores/` Pinia store
  - `src/router/` Vue Router 配置
  - `vite.config.ts` / `package.json` / `Dockerfile`
- `plugins/` — 内置插件 YAML
  - `hot-news/plugin.yaml`(MVP 实装,内置知乎热榜数据源)
  - `music/plugin.yaml`(占位, MVP 不实装数据源)
  - `novel/plugin.yaml`(占位, MVP 不实装数据源)
- `data/games/` — 游戏模块
  - `2048/` Vue 组件实现
- `docker-compose.yml` — 三服务编排
- `.env.example` — 配置模板
- `README.md` — 部署与使用说明

**外部依赖**(均为成熟开源,无供应链风险):

- 后端: FastAPI / SQLAlchemy 2.0 / Pydantic v2 / Alembic / APScheduler / httpx / selectolax / feedparser / python-jose / passlib[bcrypt]
- 前端: Vue 3 / Element Plus / Pinia / Vue Router / Axios / Vite / TypeScript
- 数据: MySQL 8.0(开发可用 SQLite 兼容降级)
- 部署: Docker / docker-compose

**API 形态**: REST + JSON,自动 OpenAPI 文档(`/docs`),所有变更操作需 JWT 鉴权,GET 类查询公开(单管理员场景下鉴权简化)。

**法律/合规边界**: 严格只抓取元数据并跳转原站;内置数据源仅选用 RSS / 公开 API / RSSHub 公共实例;用户添加的自定义数据源在管理后台**需明确同意风险提示**后才启用。