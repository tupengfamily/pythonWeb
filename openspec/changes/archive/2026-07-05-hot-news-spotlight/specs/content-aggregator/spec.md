# content-aggregator Specification (Delta)

## ADDED Requirements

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