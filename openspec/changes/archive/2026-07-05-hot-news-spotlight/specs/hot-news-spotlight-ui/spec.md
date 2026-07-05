# hot-news-spotlight-ui Specification (Delta)

## Purpose
TBD - populated by archive. Defines the rendering contract for the `spotlight-wall` plugin layout used by hot-news, plus the Source editor switch for the playwright fallback.

## ADDED Requirements

### Requirement: spotlight-wall 渲染布局
The system SHALL, when a Plugin has `layout="spotlight-wall"`, render its articles using a `SpotlightWall.vue` renderer that includes: (a) a hero carousel of the first ≤5 articles with covers, (b) a top-3 row of featured cards with enlarged titles, fire-emoji heat badge, and visible summary (≤120 chars), (c) a remaining grid of compact cards with title, heat, and source label.

#### Scenario: 路由命中
- **WHEN** PluginView 加载一个 `layout="spotlight-wall"` 的 plugin
- **THEN** 渲染器解析为 SpotlightWall 组件,文章按上述三段式展示

#### Scenario: 摘要缺失降级
- **WHEN** 某条 Article 的 summary 为 null
- **THEN** 该卡片显示占位文字"暂无摘要",不影响标题/热度/链接

#### Scenario: top-3 强化
- **WHEN** 数据中存在 rank ≤ 3 的 Article
- **THEN** 卡片标题字号放大,显示 🔥 角标,summary 完整渲染(无 line-clamp 截断)

### Requirement: Source 编辑页 fallback 开关
The system SHALL expose a `fallback_enabled` boolean switch on the Source editor page (`Sources.vue`), defaulting to true; the switch value MUST be persisted to `Source.fallback_enabled` on save.

#### Scenario: 默认开启
- **WHEN** 管理员打开已存在的 Source 编辑页
- **THEN** fallback_enabled 开关默认显示为开启,反映当前数据库值

#### Scenario: 关闭 fallback
- **WHEN** 管理员将 fallback_enabled 切换为 false 并保存
- **THEN** 该 Source 在后续抓取中即使连失败 2 次也不触发 playwright fallback

### Requirement: 列表摘要显示规则
The system SHALL display, on each card in the spotlight-wall layout, the article summary truncated to ≤120 characters when present; the truncation SHALL be performed server-side at fetch time and stored in `Article.summary`.

#### Scenario: 摘要长度限制
- **WHEN** 后端 fetcher 抽取到长度 > 120 字符的摘要
- **THEN** 存储到 Article.summary 的字符串不超过 120 字符(UTF-8 字符,不是字节),尾部追加省略号

#### Scenario: 无摘要
- **WHEN** Source 未配置 summary_selector 或 selector 命中失败
- **THEN** Article.summary 保持 null,UI 显示"暂无摘要"