# content-aggregator Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 数据源配置管理
The system SHALL allow the administrator to create, read, update, and delete `Source` configurations, each containing `plugin_id`, `key`, `name`, `type` (`rss` / `html` / `api` / `custom`), type-specific `config` JSON, `enabled`, and `refresh_interval_seconds`.

#### Scenario: 创建数据源
- **WHEN** 管理员提交有效的 Source 配置,且 (plugin_id, key) 不与已有记录冲突
- **THEN** 系统持久化并返回 201,响应体包含 id

#### Scenario: 唯一键冲突
- **WHEN** 管理员尝试创建与已有 (plugin_id, key) 相同的 Source
- **THEN** 系统返回 409

#### Scenario: 校验 config 与 type 匹配
- **WHEN** 管理员提交 type=rss 但 config 中缺少 `url` 字段,或 type=html 但 config 缺少 `item_selector`
- **THEN** 系统返回 422 并在错误体中指出缺失字段

### Requirement: 手动触发抓取
The system SHALL allow the administrator to manually trigger a fetch for a specific Source via `POST /sources/{id}/refresh`; the fetch MUST execute asynchronously and return immediately with a `task_id`.

#### Scenario: 触发成功
- **WHEN** 管理员调用手动刷新接口
- **THEN** 系统创建一条 `FetchTask` 记录 (status=`pending`),提交后台任务,返回 202 与 task_id

#### Scenario: 任务结果可查询
- **WHEN** 管理员用 task_id 查询任务状态
- **THEN** 系统返回该任务的 status (`pending` / `running` / `success` / `failed`)、开始时间、结束时间、错误信息(若有)

#### Scenario: 抓取数据落库
- **WHEN** 后台抓取任务完成且解析成功
- **THEN** 系统对每条解析结果计算 `hash(url+title)`,与已有 Article 去重后,新增或更新 Article 行,任务的 success_count / inserted_count / updated_count 反映实际结果

### Requirement: 自动调度抓取
The system MUST register an APScheduler job for each enabled Source whose `refresh_interval_seconds > 0`, firing at that interval; the scheduler SHALL be rebuilt from the database on backend startup.

#### Scenario: 启动时重建调度
- **WHEN** 后端进程启动且完成数据库迁移
- **THEN** 系统遍历所有 enabled Source,按 `refresh_interval_seconds` 注册调度任务,持久化 job_id 到 Source 行

#### Scenario: 禁用即取消调度
- **WHEN** 管理员将 Source 的 `enabled` 改为 false
- **THEN** 系统在 5 秒内移除该 Source 对应的调度任务

#### Scenario: 一个源失败不影响其他源
- **WHEN** 某个 Source 的抓取抛出异常
- **THEN** 系统捕获异常,更新该 Source 的 `last_status=failed` 与 `last_error`,不中断其他 Source 的调度

### Requirement: Article 存储与查询
The system SHALL persist fetched articles into the `articles` table with `source_id`, `plugin_id`, `title`, `url`, `cover`, `summary`, `heat`, `rank`, `author`, `published_at`, `fetched_at`, `hash`, `extra`; and SHALL expose `GET /articles` returning articles filtered by `plugin_id` and optionally `source_id`, paginated, ordered by `rank` ascending then `fetched_at` descending.

#### Scenario: 按插件查询
- **WHEN** 管理员或前端请求 `plugin_id=hot-news` 的文章列表
- **THEN** 系统返回属于 hot-news 插件的 Article 列表,按 rank 升序、相同 rank 时按 fetched_at 降序

#### Scenario: 按数据源筛选
- **WHEN** 请求同时指定 `plugin_id` 和 `source_id`
- **THEN** 系统返回仅属于该 source 的文章

#### Scenario: 分页
- **WHEN** 请求指定 `page=2&page_size=20`
- **THEN** 系统返回第 21-40 条,并在响应中提供 `total` 与 `has_more`

#### Scenario: 去重存储
- **WHEN** 后台抓取返回的某条结果其 `hash(url+title)` 与已有 Article 相同
- **THEN** 系统更新该 Article 的 heat / rank / fetched_at 字段,而不插入新行

### Requirement: 文章过期清理
The system SHALL provide a maintenance task that deletes Article rows older than the configurable retention period (default 30 days) when their `fetched_at + retention < now`; the task MUST run at least once per day.

#### Scenario: 自动清理过期
- **WHEN** 系统执行清理任务
- **THEN** 系统删除所有 `fetched_at` 早于 (now - retention) 的 Article,返回删除条数

### Requirement: 抓取适配器抽象
The system SHALL provide a `Fetcher` interface that takes a Source config and returns a list of normalized `ArticleItem` dicts; built-in adapters MUST exist for `rss`, `html` (CSS selector-based), and `api` (JSON path) types; `custom` type delegates to a Python class registered in the `plugins/` directory.

#### Scenario: RSS 抓取
- **WHEN** 抓取任务使用 type=rss 的 Source,config 含 `url`
- **THEN** 适配器通过 feedparser 解析 RSS,返回列表中每项至少包含 title、url、published_at (若有)、summary (若有)

#### Scenario: HTML 抓取
- **WHEN** 抓取任务使用 type=html 的 Source,config 含 `url`、`item_selector`、字段 selector
- **THEN** 适配器通过 httpx + selectolax 抓取并解析,返回列表中每项的字段按 selector 提取

#### Scenario: API 抓取
- **WHEN** 抓取任务使用 type=api 的 Source,config 含 `url`、可选 `jsonpath` 映射
- **THEN** 适配器请求 JSON 并按映射提取字段

#### Scenario: 自定义适配器
- **WHEN** Source.type=custom 且 config 引用已注册的 `plugin.<id>.fetchers.<key>` 类
- **THEN** 系统加载并执行该自定义类的 `fetch()` 方法,返回值进入通用管道

### Requirement: 法律风险提示
The system MUST display a one-time acknowledgment when an administrator creates a Source of type `html` or `custom` (i.e., not `rss` or `api` from public services); the Source MUST be persisted only after the acknowledgment.

#### Scenario: 创建 HTML 数据源需确认
- **WHEN** 管理员创建 type=html 或 type=custom 的 Source
- **THEN** 系统先返回 202 携带 `requires_acknowledgment=true`,提交时附 `acknowledged=true` 才落地;未附带则返回 400

### Requirement: 知乎热榜内置数据源
The system SHALL, on first initialization when zero Sources exist, seed a single Source of plugin_id=hot-news, key=zhihu-hot, type=api, pointing at the Zhihu hot-list public API, with default `refresh_interval_seconds=1800` and `enabled=true`.

#### Scenario: 首次启动种子数据
- **WHEN** 后端初始化且 sources 表为空
- **THEN** 系统插入 zhihu-hot 数据源并自动注册调度任务

### Requirement: 列表页摘要选择器
The system SHALL support an optional `summary_selector` field in `Source.config` for `html`-type Sources; when set, the HTML fetcher MUST apply the selector to each list item and store the resulting text in `Article.summary`, truncated to 120 UTF-8 characters with a trailing ellipsis if longer.

#### Scenario: 选择器命中
- **WHEN** Source.config 包含 `summary_selector` 且每条 item 节点命中该 selector
- **THEN** Article.summary 填充为该 selector 抽取的纯文本(去前后空白),超过 120 字符则截断并追加 "…"

#### Scenario: 选择器未配置
- **WHEN** Source.config 未包含 `summary_selector`
- **THEN** HTML fetcher 不抽取摘要,Article.summary 保持 null,fetch 仍正常返回 items

#### Scenario: selector 命中空文本
- **WHEN** selector 命中节点但文本为空
- **THEN** 该条 Article.summary 为 null,fetch 不报错

### Requirement: 抓取失败计数与回退决策
The system SHALL persist a `consecutive_failures` integer counter and a `fallback_enabled` boolean on each `Source` row. After each fetch attempt: a success MUST reset `consecutive_failures` to 0; a failure MUST increment `consecutive_failures` by 1.

#### Scenario: 单次成功清零
- **WHEN** Source 上一次 fetch 失败,本次 fetch 成功
- **THEN** `consecutive_failures` 设为 0,`last_status` 设为 `success`

#### Scenario: 连续失败累加
- **WHEN** Source 连续两次调度抓取均失败
- **THEN** `consecutive_failures` 等于 2,`last_status` 为 `failed`,`last_error` 为最近一次错误信息

#### Scenario: 一次成功打断连败
- **WHEN** Source 失败一次后下一次成功
- **THEN** `consecutive_failures` 重新归零,不进入 fallback 决策

### Requirement: 失败两次自动降级到 playwright
The system SHALL, when `consecutive_failures >= 2` AND `fallback_enabled = true`, attempt the same fetch with the `playwright` fetcher within the same task; if the fallback succeeds, the task MUST be recorded with status `success_fallback` and `consecutive_failures` MUST reset to 0; if the fallback also fails, the task MUST be recorded as `failed` and `consecutive_failures` MUST stay ≥ 2.

#### Scenario: 触发 fallback
- **WHEN** SchedulerService 跑一次 source_id=X 的抓取,发现其 `consecutive_failures == 2` 且 `fallback_enabled == true`
- **THEN** 系统用 `playwright` fetcher 重跑同一 source;成功后 task.status = `success_fallback`,失败则 `failed`

#### Scenario: fallback 关闭不触发
- **WHEN** `consecutive_failures >= 2` 但 `fallback_enabled == false`
- **THEN** 系统不调用 playwright fetcher,task 直接记为 `failed`

#### Scenario: 不递归 fallback
- **WHEN** playwright fetcher 重跑后再次失败
- **THEN** 系统不再降级(无三级 fallback),`consecutive_failures` 保持,等待下一调度周期

### Requirement: playwright fetcher 类型
The system SHALL register a `Fetcher` with `type_name="playwright"` in the `FetcherRegistry`; this fetcher MUST use the Playwright async API with headless Chromium to render the Source URL and apply the existing HTML selector pipeline (item_selector + fields + summary_selector) on the rendered DOM. The fetcher MUST lazily import the Playwright library so it is not loaded on the normal (non-fallback) fetch path.

#### Scenario: 注册可用
- **WHEN** 后端启动,无 Source 引用 type=playwright
- **THEN** Registry.get("playwright") 仍返回 PlaywrightFetcher 实例,但 chromium 进程尚未启动

#### Scenario: 触发时启动 chromium
- **WHEN** SchedulerService 第一次因 fallback 调用 playwright fetcher
- **THEN** fetcher 内部 `async_playwright()` 启动 chromium 进程并复用单例

#### Scenario: 选择器复用
- **WHEN** Source.config 同时含 `item_selector`、`fields`、`summary_selector`
- **THEN** playwright fetcher 在渲染后的 DOM 上复用与 HTMLFetcher 一致的 selector 解析路径,返回结构相同的 ArticleItem 列表

### Requirement: Source 默认刷新间隔变更
The system SHALL seed built-in hot-news Sources with `refresh_interval_seconds = 3600`; on first startup after migration, existing hot-news Source rows whose `refresh_interval_seconds != 3600` MUST be updated to 3600 by the migration script.

#### Scenario: 迁移改间隔
- **WHEN** alembic 迁移执行
- **THEN** 所有 plugin_id="hot-news" 的 Source 行 refresh_interval_seconds 被更新为 3600;music/novel/explore-around 等其他 plugin 不受影响

#### Scenario: 用户已自定义间隔
- **WHEN** 管理员已将某 hot-news Source 手动改为非 3600 间隔
- **THEN** 迁移仍覆盖为 3600(本次 v1 接受覆盖;后续可改为只覆盖默认 1800 的)

