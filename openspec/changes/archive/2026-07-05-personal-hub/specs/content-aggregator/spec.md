# Capability: content-aggregator

## ADDED Requirements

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