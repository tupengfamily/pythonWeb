## 1. Schema 与迁移

- [x] 1.1 给 `Source` 模型新增 `consecutive_failures: int default 0` 与 `fallback_enabled: bool default True` 字段
- [x] 1.2 生成 alembic 迁移:加两列 + `update sources set refresh_interval_seconds=3600 where plugin_id='hot-news'`

## 2. Fetcher 层改造

- [x] 2.1 `HTMLFetcher` 支持 `summary_selector`:列表 item 节点同步抽取摘要文本,按 120 UTF-8 字符截断,尾部追加 `…`
- [x] 2.2 新建 `app/fetchers/playwright.py`,实现 `PlaywrightFetcher`(`type_name="playwright"`),内部 `from playwright.async_api import async_playwright` 懒加载,模块级单例管理 chromium 进程,复用现有 selector 解析路径
- [x] 2.3 在 `FetcherRegistry._built_in` 注册 `playwright` 类型

## 3. 调度层失败判定

- [x] 3.1 `SchedulerService._run_fetch` 在 try 成功路径:`source.consecutive_failures = 0`;失败路径:`source.consecutive_failures += 1`
- [x] 3.2 同函数内嵌 fallback 决策:失败时若 `consecutive_failures >= 2 and source.fallback_enabled`,用 `get_fetcher("playwright").fetch(source.config)` 重跑;成功则 `task.status = "success_fallback"` 且 `consecutive_failures = 0`,失败则 `task.status = "failed"` 且 `consecutive_failures` 保持
- [x] 3.3 应用启动时增加 `await PlaywrightFetcher.close()` 钩子,在 `scheduler_service.stop()` 中调用,避免 chromium 进程泄漏

## 4. Plugin 配置更新

- [x] 4.1 `app/services/plugin_loader.py` 中 `BUILTIN_PLUGINS["hot-news"]` 的 4 个源:`refresh_interval_seconds` 全部改 3600;为可命中的源(百度/36kr)补 `summary_selector`
- [x] 4.2 hot-news plugin 的 `layout` 从 `card-grid` 改为 `spotlight-wall`,`columns` 配置保留作为参考(新 layout 不强依赖它)

## 5. 前端 spotlight-wall 渲染器

- [x] 5.1 新建 `frontend/src/components/Renderer/SpotlightWall.vue`:hero 轮播(≤5 有 cover 项)、top-3 强化卡(放大标题+🔥+完整摘要)、其余精简卡片网格
- [x] 5.2 `frontend/src/views/PluginView.vue` 的 `renderer` computed 增 `case 'spotlight-wall': return SpotlightWall`
- [x] 5.3 卡片样式处理 summary=null 的"暂无摘要"占位、summary 超长时 CSS `-webkit-line-clamp: 2` 兜底截断

## 6. Sources 编辑页 fallback 开关

- [x] 6.1 `frontend/src/views/Sources.vue` 的 Source 编辑表单新增 `el-switch v-model="form.fallback_enabled"`,label "失败后自动降级到 playwright"
- [x] 6.2 保存时把 `fallback_enabled` 写入 PUT/POST body,后端 Pydantic schema 同步接受新字段

## 7. 依赖与镜像

- [x] 7.1 `backend/pyproject.toml` 新增 `playwright>=1.40`
- [x] 7.2 `backend/Dockerfile` 加 `RUN playwright install chromium --with-deps` layer(放在 `pip install` 之后)
- [x] 7.3 `docker-compose.yml` backend 服务如需限制内存,在 deploy.resources 中保留余量(+500MB 临时余量给 chromium)

## 8. 验证

- [x] 8.1 启动后端,手动触发 hot-news 4 源刷新,确认 summary 字段被填充,Article 表中有非 null summary 的记录
- [x] 8.2 模拟失败:临时改 Source.url 到 404 路径,等两次调度,确认 consecutive_failures 升到 2 后第三次自动切到 playwright(可临时把 url 指向一个需要 JS 渲染的页面观察差异)
- [x] 8.3 前端打开 hot-news plugin 页,确认 layout 渲染为 hero+top-3+grid,摘要可见,Sources 编辑页 fallback 开关可保存
- [x] 8.4 `openspec validate hot-news-spotlight` 通过