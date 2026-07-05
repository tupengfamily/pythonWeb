# Design: hot-news-spotlight

## Context

热点新闻作为 personal-hub 的首屏 plugin 之一,数据流是 `SchedulerService._run_fetch(source_id)` → `get_fetcher(source.type).fetch(source.config)` → `store_articles()`。前端 `PluginView.vue` 按 `plugin.layout` 选择 renderer,hot-news 当前是 `card-grid` → `CardGrid.vue`(hero 轮播 + 卡片),详情页走 `ArticleDetail.vue`(显示 summary 若有)。

当前有三个痛点:

1. **卡片没有摘要**:HTML 源(百度/微博/36kr/虎嗅)的 HTMLFetcher 不抓正文摘要,Article.summary 长期为 null,前端 `<p class="summary">` 永不显示。RSS/API 源虽然传 summary,但 hot-news 4 个内置源全是 html。
2. **反爬脆弱**:裸 httpx + 静态 UA,微博/百度这类风控站点会直接返回 403/滑块或空 HTML,导致 last_status=failed 持续,前端列表空白。
3. **热点感不足**:card-grid 视觉均匀,top-3 和 30 名外没有视觉差异,看不出"热度"。

约束:
- 单管理员自用,MVP 简洁路线,功能边界保守。
- MEMORY 红线:**爬取只取元数据 + 跳转原站,不抓全文**。
- Docker 镜像可控增量,日常资源占用要轻。
- 个人自用场景,失败计数和 fallback 触发要"可观察、可关闭",不能黑盒。

## Goals / Non-Goals

**Goals:**
- 给 hot-news 4 个内置源补摘要(summary_selector 从列表页 DOM 抓,120 字符截断)
- 失败 2 次自动降级到 playwright,降低风控期间空白率
- 抓取频率从 30 分钟降到 1 小时,降低目标站点压力
- 视觉强化:hero 保留,top-3 加重,摘要进卡片
- 整套机制对 hot-news 其他源(music/novel)**完全无影响**

**Non-Goals:**
- 不抓文章全文/不抓详情页摘要(版权红线)
- 不引入 LLM 摘要
- 不做分布式抓取/代理池/IP 轮换
- 不改 Source 已有 REST 字段(用 Source.config JSON 兜住扩展)
- 不重写 NavWall.vue(它继续给 Site 用)

## Decisions

### D1. 新增 `spotlight-wall` layout,不复用 nav-wall

`nav-wall` 当前由 `NavWall.vue` 渲染 bookmarked Site(Home.vue 也直接用了一份同名 nav-grid 模板)。NavWall 的卡片是图标+名字,完全不适合展示摘要/排名/热度。

**选择**:`Plugin.layout = "spotlight-wall"` 路由到新文件 `SpotlightWall.vue`,`nav-wall` 保持原状。Renderer 注册表多一项 case,不影响 home。

**备选**:`layout=card-grid` 直接强化 hero+top-3,不动 layout 字符串。否决——会让所有 card-grid 类型 plugin(将来可能有别的)都长成热点墙,污染 layout 语义。

### D2. Source 摘要走 `summary_selector`,不走详情页

`summary_selector` 在 Source.config 内,默认 null;若非空,HTMLFetcher 在抓列表节点时同步应用该 selector 抽 `text()`,截断到 120 字符。

**否决方案**:为每条 ArticleItem 再发一次详情页请求拿摘要。一次刷新 4 源 × 50 条 = 200 次详情请求,反爬风险极高,与 D4 反爬策略自相矛盾。

**截断策略**:按 UTF-8 字符(不是字节)截 120,尾部追加 `…`;不在词尾切断(简化版:不主动切词,直接截字符,效果可接受)。

### D3. 失败判定 = Source.consecutive_failures 连续计数

`Source` 表新增 `consecutive_failures: int default 0` 和 `fallback_enabled: bool default true`。

```
抓取成功 → consecutive_failures = 0
抓取失败 → consecutive_failures += 1
若 consecutive_failures >= 2 且 fallback_enabled → 同次内 fallback 到 playwright
fallback 成功 → consecutive_failures = 0,task.status = "success_fallback"
fallback 失败 → consecutive_failures 保持, task.status = "failed"
```

**备选 A**:全局计数器,不按 source。否决——一个源被风控不该拖累其他源。
**备选 B**:在 Source 加 `last_fallback_at` 时间窗(比如 1 小时内只能 fallback 一次)。否决——过度设计,单管理员自用看 `last_error` + 手动 disable fallback 就够。
**备选 C**:失败计数跨"调度周期"累积,即连续 2 次调度失败才触发。**这正是 D3 的设计**(consecutive_failures 是 Source 字段,跨调度周期持久化)。只是要明确:fallback 在**第一次失败就重试**(给源一次恢复机会),还是只在第二次失败的调度周期才走 playwright?**选择后者**——保留 `last_error`,等下一次调度仍失败再触发,避免第一次偶发失败立刻开销 chromium。

### D4. playwright 懒加载,不常驻

`fetchers/playwright.py` 在被 `FetcherRegistry.get("playwright")` 触达时才 `from playwright.async_api import async_playwright`,避免日常 `import` 链引入 chromium 启动开销。

**浏览器实例复用**:模块级单例 `async_playwright()`,首次 fetch 起进程并 cache;`stop()` 钩子在应用关闭时调 `await playwright.stop()`。chromium 启动慢(冷启 ~3s),复用能拉到 ~500ms/请求。

**触发条件封装**:`SchedulerService._run_fetch` 内部,不在 fetcher 内递归——fetcher 只管"按 config 抓",决策在调度层。

### D5. 默认间隔 1800 → 3600

hot-news 4 个内置源 BUILTIN_PLUGINS["hot-news"]["sources"] 全部 `refresh_interval_seconds: 3600`。已经入库的存量 Source 行,alembic 迁移时 UPDATE hot-news plugin 下的 4 行(baidu-hot / weibo-hot / 36kr-hot / huxiu-hot)到 3600。

**回退策略**:用户若想恢复 30 分钟,在 Source 编辑页手动改即可。

### D6. fallback 开关放在 Source 编辑页

`Sources.vue` 新增 `el-switch` 控制 `fallback_enabled`,默认 true。给用户"想强制 httpx 试源"的逃生口。

**不**放进 Source.config JSON 字符串(避免散落各处难管理),**进 Source 模型字段**(结构化、可索引、可在 Source 列表直接显示状态)。

### D7. 不改 Article 模型

`Article.summary: Text nullable` 已经存在,本次只是给它"有值"——HTMLFetcher 通过 summary_selector 填进去。无 schema 变更。

## Risks / Trade-offs

- **[Risk] chromium 镜像 +200MB** → Mitigation:`Dockerfile` 单独 layer,常用 image 不重;日常 chromium 不启动,内存峰值只在 fallback 触发时。
- **[Risk] 首次失败偶发就触发 fallback** → Mitigation:已通过 D3 的"第二次失败才触发"否决;用户可关闭 `fallback_enabled`。
- **[Risk] summary_selector 写错 → 整批摘要为空** → Mitigation:fetch 仍返回 items(summary=null),UI 显示"暂无摘要",不影响 title/url/heat。任务标 success 不标 failed,管理员自己看 summary 全 null 会去 Sources 页面排查。
- **[Risk] 旧数据库未跑新迁移** → Mitigation:alembic 自动生成迁移脚本:`add column consecutive_failures`、`add column fallback_enabled`、`update sources set refresh_interval_seconds=3600 where plugin_id='hot-news'`。
- **[Risk] playwright 启动慢拖累调度** → Mitigation:fallback 在"失败 2 次"的同次内执行,chromium 启动 3-5s 只会让该次 fetch 变慢;成功路径完全不碰。
- **[Trade-off] summary 截断到 120 字可能切词** → 接受:UI 用 `-webkit-line-clamp: 2`,实际渲染靠 CSS clamp,后端给到 120 字够 CSS 截断两行。
- **[Trade-off] hot-news 4 源改 3600s 后,偶发热点峰值数据延迟** → 接受:用户明确要求"频率可以更低,一小时一次"。

## Migration Plan

1. 部署前:`openspec validate hot-news-spotlight` 通过;`openspec archive personal-hub` 已完成(根级 specs 已存在)。
2. 部署时:后端 alembic upgrade head(自动加列 + 改 hot-news 间隔);Docker image 重新构建(带 chromium);前端 vite 重新打包(带 SpotlightWall)。
3. 部署后:手动点一次 hot-news 4 源的"手动刷新",观察 summary 是否填充;若某源连续失败,在 Sources 列表看 `last_error`,可临时关 `fallback_enabled`。
4. 回滚:删除新 alembic 迁移无意义(只是改字段),直接 `git revert` + 重新构建镜像(无 chromium);Source 字段保留无副作用,前端不识别新字段则降级显示。

## Open Questions

- hot-news-spotlight 是否需要 `last_fallback_at` 字段(审计 playwright 触发频率)?当前方案没加,若运营后期想看"哪些源在靠 playwright 续命"再加,不影响 v1。
- 摘要截断字符数 120 是否合适?可在 Sources 编辑页暴露 `max_summary_chars`(默认 120)给用户调,本次 v1 不做。