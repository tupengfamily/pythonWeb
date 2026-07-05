## Why

热点新闻视图当前以「无摘要卡片墙」形式呈现,既没有视觉冲击,也拿不到文章摘要;同时裸 httpx + 静态 UA 在反爬面前越来越脆弱,失败后没有逃生通道,导致热点源经常抓到一半就空。这条变更一次性解决四个相互纠缠的问题:**强化热点视觉、给热榜带摘要、给反爬做"失败 2 次自动降级"的兜底、把抓取频率降到一小时一次让站点压力可控。**

## What Changes

- **新增 `spotlight-wall` 渲染布局**:hero 轮播保留,top-3 卡片加重样式(更大标题、热度角标、火焰图标),下方摘要可见;其余条目走精简卡片。PluginView 自动按 layout 路由到 `SpotlightWall.vue`。
- **Source 配置新增 `summary_selector`**:HTMLFetcher 在抓列表时按该 selector 同步抽取摘要(从列表页 DOM 直接拿),截断到 120 字符;rank 1-3 摘要必须有,4-20 看源,20+ 跳过。**不**做详情页二次抓取,避免一次刷新 200 次详情请求。
- **HTML/JSON 摘要若列表页拿不到就留空**:卡片显示"暂无摘要",不阻塞主流程。
- **Source 表新增 `consecutive_failures` 与 `fallback_enabled`**:成功一次清零;连失败 ≥ 2 触发 playwright 同次重试。
- **新增 fetcher 类型 `playwright`**:走 chromium headless,懒加载(只在 fallback 路径 import),按 source 频率冷启动一次浏览器实例复用。
- **失败 2 次判定逻辑内置在 SchedulerService._run_fetch**:失败 → consecutive_failures += 1;若 ≥ 2 且 fallback_enabled → 用 playwright fetcher 重跑一次同 source;成功则 consecutive_failures = 0,失败则保持原失败计数。该次 task 标 `status=success_fallback` 或 `failed`。
- **hot-news 4 个内置源刷新间隔 1800s → 3600s**(百度/微博/36kr/虎嗅),music/novel 不动。
- **Source 编辑页 UI 新增 `fallback_enabled` 开关**:默认 true,可关闭(用户想强制 httpx 时)。
- **后端依赖 `playwright>=1.40`,Dockerfile 补 `playwright install chromium --with-deps`**。

## Capabilities

### New Capabilities
- `hot-news-spotlight-ui`:定义 `spotlight-wall` 渲染布局的契约(hero + 摘要可见 + top-3 强化 + "在原站打开"按钮)、Source 编辑页 fallback 开关 UI 的契约、列表摘要显示规则。

### Modified Capabilities
- `content-aggregator`:`Article` 字段不动(Source.config 已是 JSON);Source 模型新增 `consecutive_failures` 与 `fallback_enabled`;`FetcherRegistry` 注册 `playwright` 类型;`HTMLFetcher` 支持 `summary_selector`;`SchedulerService._run_fetch` 嵌入失败计数与 fallback 决策;**新增** Requirement:「失败 2 次自动降级到 playwright」「列表页摘要选择器」。
- `hot-news-ui`:仅 plugin yaml 配置变更(layout 改 spotlight-wall、间隔改 3600s、补 summary_selector),spec 行为不变,不计入 modified。

## Impact

- **代码**:后端 5 个文件 (`fetchers/html.py`、`fetchers/playwright.py` 新建、`services/scheduler.py`、`models/source.py`、alembic 迁移)、前端 2 个文件 (`components/Renderer/SpotlightWall.vue` 新建、`views/Sources.vue` 加 fallback 开关)、`backend/app/services/plugin_loader.py` 内 hot-news 4 个源 yaml 调整、`backend/Dockerfile` + `docker-compose.yml` 加 chromium 依赖。
- **API**:无新增端点;`Source` 模型字段新增,但 API 通过 `Source.config` JSON 暴露扩展字段已够用,无需新增 REST 字段。
- **依赖**:`playwright` Python 包;`docker` 镜像 +200MB;运行时内存按需 +300MB(懒加载,常态为空)。
- **运维**:抓取频率从 30 分钟降到 1 小时,目标站点压力减半,反爬触发概率下降;失败 2 次自动降级到 playwright 后,通常只在源站临时风控时使用,平时不影响。
- **兼容性**:`layout=card-grid` 仍是默认,旧 plugin 不受影响;`spotlight-wall` 是新增 layout,不修改 NavWall(继续给 Site 用);music/novel 间隔不动。