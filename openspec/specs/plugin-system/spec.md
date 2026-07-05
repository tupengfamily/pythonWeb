# plugin-system Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 插件清单展示
The system SHALL expose `GET /plugins` returning all registered plugins (built-in + loaded from YAML), each with `id`, `name`, `icon`, `description`, `layout`, `enabled`, `sort_order`, `version`, and `source_count` (the count of enabled Sources referencing this plugin).

#### Scenario: 列出全部插件
- **WHEN** 前端请求插件清单
- **THEN** 系统返回所有已注册插件的元数据

#### Scenario: 仅启用插件出现在导航
- **WHEN** 前端按插件动态生成侧边栏
- **THEN** 系统只列出 `enabled=true` 的插件;`enabled=false` 不出现在导航,但仍可通过 `GET /plugins/{id}` 查询

### Requirement: 插件描述文件加载
The system MUST load plugin metadata from YAML files placed in `plugins/<plugin_id>/plugin.yaml` on backend startup; each YAML MUST validate against the plugin schema (id, name, icon, layout, columns, refresh, sources).

#### Scenario: 加载合法 YAML
- **WHEN** backend 启动并发现合法 plugin.yaml
- **THEN** 系统将插件注册到内存与数据库 `plugins` 表

#### Scenario: 拒绝非法 YAML
- **WHEN** plugin.yaml 缺少必填字段或 layout 不在白名单内
- **THEN** 系统在启动日志中输出错误并跳过该插件,不中断其他插件加载

#### Scenario: plugin.yaml 内嵌 sources
- **WHEN** plugin.yaml 的 `sources` 字段包含 Source 配置项
- **THEN** 首次加载时若数据库不存在该 (plugin_id, key),系统插入对应 Source 记录(默认 disabled,等待管理员显式启用)

### Requirement: 启用与禁用插件
The system SHALL allow the administrator to toggle a plugin's `enabled` flag; disabling MUST NOT delete its Source/Article records but MUST unregister the Sources' scheduled jobs within 5 seconds.

#### Scenario: 禁用插件
- **WHEN** 管理员将 plugin.enabled 改为 false
- **THEN** 系统遍历该 plugin 的所有 enabled Source,从 APScheduler 移除其调度任务;插件在导航中消失

#### Scenario: 重新启用
- **WHEN** 管理员将 plugin.enabled 改为 true
- **THEN** 系统重新注册该 plugin 下所有 enabled Source 的调度任务

### Requirement: 渲染契约 layout
The system SHALL define the following `layout` values that drive frontend rendering: `card-grid` (网格卡片,适合有封面与热度的内容), `list` (垂直列表,适合榜单类), `cover-list` (带头像/封面的列表,适合书籍类), `nav-wall` (纯导航墙,Site 类内容使用)。

#### Scenario: card-grid 渲染
- **WHEN** 前端加载 layout=card-grid 的插件视图
- **THEN** 组件以 ElementPlus 的 el-row/el-col 网格展示 Article 卡片,每卡展示 columns 声明的字段

#### Scenario: list 渲染
- **WHEN** 前端加载 layout=list 的插件视图
- **THEN** 组件以 el-table 或 el-list 展示,按 rank 升序

#### Scenario: cover-list 渲染
- **WHEN** 前端加载 layout=cover-list 的插件视图
- **THEN** 组件以 ElementPlus 的 el-card 列表展示,每项左侧 60×80 封面缩略图,右侧标题与简介

#### Scenario: nav-wall 渲染
- **WHEN** 前端加载 layout=nav-wall 的插件视图
- **THEN** 组件直接渲染 Site 列表,以图标格形式呈现

### Requirement: 布局驱动与插件动态路由
The system MUST provide a single dynamic route `/plugin/:pluginId` in the frontend that loads the appropriate renderer based on the plugin's `layout`, with lazy-loaded code splits per layout type.

#### Scenario: 路由到插件视图
- **WHEN** 用户点击侧边栏的 "热点新闻"
- **THEN** 前端跳转 `/plugin/hot-news`,路由组件按 layout=card-grid 加载对应渲染器并请求 `GET /articles?plugin_id=hot-news`

### Requirement: 列定义 columns
The system SHALL allow plugin YAML's `columns` field to declare which Article fields are visible and how; each column MUST specify `key`, optional `label`, optional `width`, optional `formatter` (`number-format` / `date-format` / `truncate`), optional `link_to_url` (boolean).

#### Scenario: 列定义驱动渲染
- **WHEN** layout=card-grid 的插件 columns 含 `[{key: title, width: 60%}, {key: heat, formatter: number-format}, {key: source, label: 来源}]`
- **THEN** 卡片按此结构渲染: 标题占 60%, 热度以千分位格式化, 来源在右下角

### Requirement: 刷新策略 refresh
The system SHALL read each plugin YAML's `refresh` section to drive default UI affordances: `manual: true` shows the manual refresh button; `auto.enabled: true` shows the auto-refresh toggle; `auto.interval` (seconds) determines the default interval for newly created Sources of this plugin.

#### Scenario: 手动刷新按钮可见性
- **WHEN** plugin.refresh.manual = true
- **THEN** 前端在该插件视图右上角显示 "手动刷新" 按钮;为 false 时按钮隐藏

#### Scenario: 自动刷新开关可见性
- **WHEN** plugin.refresh.auto.enabled = true
- **THEN** 前端在该插件视图右上角显示 "自动刷新" 开关,后端为该 plugin 下每个 enabled Source 按 interval 注册调度

### Requirement: 插件内置占位
The system MUST ship three built-in plugin YAMLs: `hot-news` (实装,含 zhihu-hot 数据源)、`music` (占位,layout=list,无数据源)、`novel` (占位,layout=cover-list,无数据源)。

#### Scenario: 三个插件加载
- **WHEN** backend 首次启动
- **THEN** plugins 表中存在 hot-news / music / novel 三条记录,且 hot-news 在导航中可用,music 与 novel 显示为"暂无数据源"占位

