## Context

`personal-hub` 是一个全新项目,目标是从零搭建一个**单管理员个人聚合门户**。仓库当前是空的(只有 LICENSE 和 openspec 目录),没有遗留架构约束。

主要干系人就是项目作者本人(同时是部署者、管理员、唯一用户)。这意味着:

- **不需要考虑多租户隔离** — 所有数据归属 admin,无跨用户权限边界
- **不需要考虑高可用** — 单实例部署,故障了用户重启即可
- **优先简单而非灵活** — 单进程调度、单数据库、单一后端服务

设计必须服务于"**docker compose up 即可用**"这一最朴素的目标。

## Goals / Non-Goals

**Goals:**
- 三服务 docker-compose 一键启动: frontend (Vue 3 + nginx) / backend (FastAPI + APScheduler) / mysql 8.0
- 后端单进程内含 HTTP API、定时调度、爬虫执行,无需额外的 worker / beat / broker 容器
- 数据持久化使用 bind mount (`./data/mysql`),运维者可直观看数据,亦可通过 volume 双写避免误删
- 插件系统让"加新板块"成为配置工作,而不是改代码
- 备份/恢复流程让"换机器重部署"不丢失任何配置与历史

**Non-Goals:**
- 多用户体系(明确不做注册/角色/个人空间,所有写操作共用 admin)
- 集群化部署(无 Redis、无 Celery、无 Kafka)
- 全文搜索引擎(文章体量小,mysql 索引足够;搜索能力留作 v2)
- 音频/视频流托管(只做元数据,跳转原站消费)
- 移动端原生 App(响应式 Web 即可)
- 微前端(游戏以 lazy-loaded 路由承载,不引入 qiankun)

## Decisions

### D1. 后端框架: FastAPI + SQLAlchemy 2.0 (async)

**选择**: FastAPI (异步) + SQLAlchemy 2.0 async session + Pydantic v2 + Alembic 迁移 + APScheduler 3.x (AsyncIOScheduler)

**理由**:
- 爬虫是 IO-bound 操作,异步 httpx + 异步 SQLAlchemy 共享 event loop,IO 等待期间可处理其他请求
- Pydantic v2 自动生成 OpenAPI,前端可直接用生成的类型定义 API client
- Alembic 与 SQLAlchemy 同生态,迁移工具成熟
- APScheduler AsyncIOScheduler 与 FastAPI 的 event loop 兼容,可挂在 app.state.scheduler 上

**备选**:
- Django + DRF: 自带 admin 与 ORM,但同步阻塞,与异步爬虫风格冲突;且 admin 后台会与我们的"插件式"理念打架(我们要的不是 Django admin 风格)
- Flask + SQLAlchemy: 简单但缺异步、缺自动文档、缺依赖注入;为单管理员项目过度精简

**结论**: FastAPI 是爬虫型项目的最佳默认。

### D2. 统一 Article 表 + plugin_id 字段

**选择**: 所有抓回来的内容进同一张 `articles` 表,通过 `plugin_id` 区分板块。

```
articles
├── id (PK)
├── source_id (FK → sources)
├── plugin_id  (冗余字段,便于按插件查询无需 join)
├── title, url, cover, summary, heat, rank
├── author, published_at, fetched_at
├── hash  (UNIQUE within source_id)
└── extra (JSON, 灵活存 plugin-specific 字段)
```

**理由**:
- 同样的代码(查询/去重/分页/导出)服务所有板块,避免每个板块一套 model + 一套 API
- plugin_id 字段让"按板块取文章"和"按数据源取文章"都能命中索引
- extra JSON 字段应对"音乐有 artist, 小说有 category"这类结构性差异

**备选**:
- 按板块分表 (news_articles / music_charts / novel_books): 隔离清晰,但导出/查询/统计全要 UNION,后续复杂度 3 倍

**结论**: 单一表 + plugin_id + extra JSON 是 80/20 的最佳取舍。

### D3. 插件契约: 声明式 YAML + 自定义适配器 fallback

**选择**: `plugins/<id>/plugin.yaml` 是声明式配置文件,描述 id / name / icon / layout / columns / refresh / sources;只有碰到 RSS / HTML / API 模板都搞不定的数据源时,才写 Python 适配器(挂在 `plugins/<id>/fetchers.py`,实现 `Fetcher` 接口)。

```yaml
# plugins/hot-news/plugin.yaml
id: hot-news
name: 热点新闻
icon: 📰
layout: card-grid
columns:
  - { key: rank, label: 排名, width: 10% }
  - { key: title, label: 标题, width: 50%, link_to_url: true }
  - { key: heat, label: 热度, formatter: number-format }
  - { key: source_label, label: 来源 }
refresh:
  manual: true
  auto:
    enabled: true
    interval: 1800
sources:
  - key: zhihu-hot
    name: 知乎热榜
    type: api
    enabled: true
    refresh_interval_seconds: 1800
    config:
      url: https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total
      headers: { User-Agent: Mozilla/5.0 ... }
      mapping:
        root: data
        items: data
        fields:
          title: target.title
          url: target.url
          heat: detail_text
```

**理由**:
- 80% 数据源 (RSS + 公开 JSON API) 用 YAML 就能配;少数变态站点 (JS 渲染、特殊鉴权) 留 Python 兜底
- 配置即文档 — 改配置不需要重新部署前端代码,只需重启 backend 让 YAML 重新加载

**备选**:
- 全 Python 插件: 每个新数据源写一个 fetcher 类,代码量多、迭代慢
- 数据库内 JSON 配置 (无 YAML 文件): 配置与代码分离,但丢失 YAML 文件作为 "可审计的源文件" 的好处

**结论**: YAML 为主 + Python 适配器 fallback。

### D4. 调度器: 单进程内 APScheduler

**选择**: FastAPI 启动时,在 lifespan 钩子里:
1. 创建 AsyncIOScheduler 实例
2. 从 DB 读取所有 enabled Source
3. 对每条 Source 调用 `scheduler.add_job(fetch_source, 'interval', seconds=interval, id=source_id)`
4. 保存 job_id 回写到 Source 行 (用于运行时取消)

修改 Source / 启用/禁用插件 / 修改全局 scheduler_enabled 设置时,触发调度器的 add/remove_job。

**理由**:
- 部署简单: 不需要额外的 worker / broker 容器
- 单管理员场景下不会撞调度瓶颈 (单进程可轻松处理 10 个 Source 每 30 分钟一次)
- 容器重启后从 DB 重建,无状态持久化问题

**备选**:
- Celery beat + Redis: 工业级方案,但对单管理员项目是过度工程,多一个 Redis 容器
- 系统 cron 触发 API: 容器间隔离清晰,但失去"前端按钮触发立即刷新"的统一抽象

**风险与缓解**:
- 风险: FastAPI 多 worker 部署时,scheduler 会在每个 worker 内独立触发,导致任务重复执行
- 缓解: docker-compose 默认 backend 单 worker (uvicorn 单进程);在文档中明确"不要 scale backend";未来多 worker 时引入 Redis 分布式锁 (但**不**现在实现)

**结论**: APScheduler 单进程,简单够用。

### D5. 抓取只取元数据,正文跳转原站

**选择**: 爬虫只解析元数据 (标题/封面/链接/热度/作者/发布时间),不抓取正文;前端 Article 卡片点击后 `window.open(url)` 跳转原站。

**理由**:
- 法律风险最低 — 不存储和分发他人作品的实质内容
- 单实例后端压力小 — 一条 Article 平均 < 1KB,10,000 条 < 10MB
- 部署稳定性高 — 不需要担心反爬对抗升级 (不抓正文,通常不被识别为爬虫)

**结论**: 严格只抓元数据 + 跳转原站。

### D6. 前端布局契约驱动渲染

**选择**: 前端路由 `/plugin/:pluginId` 由一个动态渲染器入口根据 plugin.layout 决定渲染组件:

```vue
<template>
  <component :is="renderer" :plugin="plugin" :data="articles" />
</template>

<script setup>
const renderer = computed(() => ({
  'card-grid': CardGrid,
  'list': ListRenderer,
  'cover-list': CoverListRenderer,
  'nav-wall': NavWallRenderer,
}[plugin.value.layout]))
</script>
```

每个 layout 对应一个组件,内部用 ElementPlus 的 el-row / el-col / el-table / el-card 等组合。

**理由**:
- 新增板块只影响后端 YAML,前端不需要改任何代码 (除非引入新 layout)
- 每个 layout 组件独立维护,易调试

### D7. 数据持久化: bind mount + volume 双写

**选择**: docker-compose.yml 同时声明:
```yaml
volumes:
  - ./data/mysql:/var/lib/mysql       # bind mount,直观看
  - mysql_data:/var/lib/mysql          # named volume,防止误删
```

**理由**:
- bind mount 让运维者直接看到 `./data/mysql/`,出问题容易排查
- named volume 防止 `docker compose down` 不带 `-v` 时误删
- (技术细节:实际两者指向同一目录时会冲突,**正确做法**: 只用 bind mount 或只用 named volume;**最终方案**= 只用 bind mount `./data/mysql:/var/lib/mysql`,因为开发场景下可视化更重要,且 README 明确写 "备份直接复制 ./data 目录")

### D8. 首次部署 vs 二次部署入口分流

**选择**: docker-compose 提供注释示例,但不强制入口命令分流;backend 在 startup 时智能判断:
- 若 `users` 表为空 → 触发首次初始化 (创建 admin + 写 INITIAL_PASSWORD)
- 若 `users` 表非空 → 跳过初始化,正常启动
- 二次部署流程:`docker compose up -d` → 看到 INITIAL_PASSWORD 不再生成 → 登录 → 调用 `/backup/import`

**理由**:
- 单命令够用,降低运维负担
- 首次生成的 INITIAL_PASSWORD 文件保留可见,即使管理员忘记密码也能从文件恢复

### D9. 导入导出为单一 JSON

**选择**: 一个 JSON 文件包含所有配置与数据,通过 checksum + version 校验,不打包二进制。

**理由**:
- 可读、可 git 版本管理、跨数据库可移植
- 不需要单独处理图片迁移,封面保留 URL

### D10. 单管理员 + JWT (HS256)

**选择**: JWT 使用 HS256,密钥从环境变量读取,默认 dev 密钥方便开发,生产必须通过 .env 覆盖。

**理由**:
- 单管理员不需要非对称加密
- access token 8h TTL + refresh token 30d TTL,既不太短造成频繁登录,也不太长增加泄露窗口

### D11. 主题系统: CSS 变量驱动 + 5 套预设 + 用户主色覆盖

**选择**: 所有视觉相关值 (颜色/间距/圆角/阴影) 通过 CSS 变量定义,内置 5 套预设主题 (`light` / `dark` / `light-min` / `dark-min` / `blue-pro`),每套是覆盖 CSS 变量的 CSS 文件;用户在 Settings 中既可切换预设,也可通过颜色选择器覆盖主色,主色变更自动派生 9 阶亮度以保持 ElementPlus 组件视觉一致。

```
frontend/src/styles/
├── tokens.css                 # 基础变量 (light 主题作为默认 base)
├── themes/
│   ├── light.css              # 浅色现代仪表盘
│   ├── dark.css               # 暗色现代仪表盘
│   ├── light-min.css          # 浅色极简留白
│   ├── dark-min.css           # 暗色极简留白
│   └── blue-pro.css           # 蓝调专业版
├── element-overrides.css      # ElementPlus 组件细节调整
└── primary-deriver.ts         # 颜色派生工具 (HSL 计算 9 阶)
```

**主题应用机制**:
- `<html data-theme="dark">` 切换主主题,CSS 用 `[data-theme="dark"] { --bg-primary: #1a1a1a; ... }` 覆盖
- 用户主色覆盖通过运行时注入到 `<head><style id="user-primary">:root { --primary-color: ...; --el-color-primary: ...; }</style>`
- 启动顺序保证首屏不闪烁:`<head>` 内 inline 同步注入当前主题的关键变量 (颜色 + 背景),主 bundle 异步加载

**持久化**:
- 后端: `settings` 表新增 `theme` (string) 与 `primary_color` (string/null) 字段
- 前端: localStorage `personal-hub:theme` 与 `personal-hub:primary`
- 同步策略: 切换时本地立即应用 + 写 localStorage + 异步 PATCH /settings;启动时 localStorage 优先 (无延迟),后端作为权威

**ElementPlus 联动**: 通过同时覆盖 `--el-color-primary` 及其派生变量 (light-3 到 light-9 + dark-2),由 `primary-deriver.ts` 用 HSL 色彩空间计算派生色。

**理由**:
- CSS 变量方案是当前主流 (Tailwind / Material UI / Chakra 都基于变量);切换成本最低
- 5 套预设覆盖 90% 主流审美;主色覆盖给用户个性化空间,但不开放"全配色编辑器"避免破坏视觉一致性
- 双写持久化让主题既快 (localStorage 即时) 又可靠 (后端权威)

**备选**:
- 多套 SCSS 主题文件按需编译: 灵活但每次切换需要重新打包,运行时切换不优雅
- 让用户从色环自由配色: 视觉一致性难保证,工作量大

**风险与缓解**:
- 风险: ElementPlus 9 阶派生色算法不准确导致组件 hover 状态难看 → 缓解: 使用 HSL 亮度调整 (而非 RGB 线性),主色 picker 实时预览
- 风险: 切换主题瞬间背景闪一下 → 缓解: inline CSS 变量在 `<head>` 同步加载,主 bundle 异步
- 风险: 用户主色与某些预设主题色冲突 (例如黑底配深色主色看不清) → 缓解: 主色 picker 在 dark 主题下提示文字对比度,亮主题下提示饱和度

## Risks / Trade-offs

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| **知乎 API 改版或反爬升级** | zhihu-hot 数据源失效 | 适配器是独立模块,可降级到 HTML 抓取;且插件允许管理员禁用该 Source;备份/恢复流程不依赖任何具体源 |
| **APScheduler 在多 worker 重复触发** | 数据重复抓取 | 文档明确 backend 单 worker;v2 引入 Redis 锁 |
| **容器重启期间错过定时任务** | 该周期内无新数据 | 启动时立即对每个 Source 执行一次 "catch-up" 抓取 (trigger once on startup) |
| **MySQL 容器 cold-start 慢** | 首次启动可能 30 秒后才就绪 | backend 容器配 `depends_on: { mysql: { condition: service_healthy } }`,healthcheck 用 `mysqladmin ping` |
| **JWT secret 泄露** | 攻击者可伪造 token | .env.example 给占位符,README 强制用户首次启动后必须改 .env |
| **INITIAL_PASSWORD 文件泄露** | 攻击者拿到 admin 登录 | 文件权限 0600;文档提示用户登录后立即修改密码 |
| **大量 Article 累积占空间** | DB 膨胀 | 保留期默认 30 天 + 清理任务每日运行;用户可在 Settings 调整 |
| **ElementPlus 国际化不全** | 部分组件中文缺失 | 引入 zh-CN locale,全站默认中文 |
| **Vue 3 异步组件加载闪烁** | 进入游戏/插件视图时短暂空白 | 使用 el-skeleton 占位 |

## Migration Plan

无 (空仓库起步,无现有数据迁移)。

部署步骤 (在 README 中详述):
1. 克隆仓库
2. `cp .env.example .env`,编辑 `JWT_SECRET` 等
3. `docker compose up -d --build`
4. 等待 mysql healthcheck 通过 + backend 启动
5. backend stdout 打印 `Initial admin password: <xxx>`
6. 浏览器访问 `http://localhost:8080`,用 admin / 上述密码登录
7. 进入"设置" → 修改密码 → 进入"备份" → 立即导出一次作为冷启动备份

## Open Questions

1. **ElementPlus 是否使用自动按需引入 (unplugin-vue-components) 还是全量引入?** MVP 阶段倾向于按需引入,长期来看全量引入更省心 (bundle 多 200KB 在个人项目可接受)。**待实施时实测决定。**
2. **前端是否需要 SSR?** 当前 SPA 已能满足单管理员场景;SSR 复杂度不值。**结论: 不做。**
3. **是否引入 Pinia persist 插件 (localStorage 同步 token)?** 默认不需要,token 仅存内存 + 通过 httpOnly cookie 也可。MVP 存 localStorage,过期则跳登录。**结论: MVP 用 localStorage。**
4. **游戏分数是否存后端?** MVP 仅 2048 一款游戏,本地存 localStorage;v2 再讨论是否上后端排行榜。**结论: MVP 本地。**