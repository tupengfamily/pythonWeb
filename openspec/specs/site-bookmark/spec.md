# site-bookmark Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 用户可以创建站点收藏
The system SHALL allow the administrator to create a bookmarked site with name, URL, optional icon URL, optional description, and a category tag.

#### Scenario: 成功创建站点
- **WHEN** 管理员提交有效的 name (1-64 字符) 与 URL (http/https scheme)
- **THEN** 系统持久化新 Site 记录并返回 201,响应体包含分配的唯一 id

#### Scenario: 拒绝无效 URL
- **WHEN** 管理员提交的 URL 不是 http/https scheme 或 URL 格式无效
- **THEN** 系统返回 422 并在错误体中指出 `url` 字段无效

#### Scenario: 拒绝空名称
- **WHEN** 管理员提交空字符串或仅包含空白的 name
- **THEN** 系统返回 422 并在错误体中指出 `name` 字段必填

### Requirement: 用户可以查询站点列表
The system SHALL allow the administrator to query all bookmarked sites, optionally filtered by category, and ordered by `sort_order` ascending then `created_at` descending.

#### Scenario: 查询全部
- **WHEN** 管理员调用不带过滤的列表接口
- **THEN** 系统返回所有未删除的 Site 列表,按 `sort_order` 升序、相同 `sort_order` 时按 `created_at` 降序

#### Scenario: 按分类筛选
- **WHEN** 管理员调用列表接口并传入 `category` 查询参数
- **THEN** 系统返回仅属于该 category 的 Site 列表

#### Scenario: 返回完整分类清单
- **WHEN** 管理员请求分类聚合视图
- **THEN** 系统返回 `{category: [sites...]}` 结构,每个 category 的内部按 `sort_order` 排序

### Requirement: 用户可以更新站点信息
The system SHALL allow the administrator to update name, URL, icon, description, category, and sort_order of an existing site via its id.

#### Scenario: 部分字段更新
- **WHEN** 管理员提交包含部分字段的 PATCH 请求
- **THEN** 系统仅更新提供的字段,未提供字段保持原值

#### Scenario: 更新不存在的站点
- **WHEN** 管理员请求更新一个不存在的 id
- **THEN** 系统返回 404

### Requirement: 用户可以删除站点
The system SHALL allow the administrator to delete a bookmarked site; deletion SHALL be a soft-delete setting `deleted_at` to the current timestamp, not a hard row removal.

#### Scenario: 软删除
- **WHEN** 管理员删除一个现有站点
- **THEN** 系统将 `deleted_at` 置为当前时间并返回 204;后续列表查询默认排除该记录

#### Scenario: 删除不存在的站点
- **WHEN** 管理员请求删除一个不存在的 id
- **THEN** 系统返回 404

### Requirement: 用户可以调整站点排序
The system SHALL allow the administrator to bulk update `sort_order` for multiple sites in a single request.

#### Scenario: 批量排序
- **WHEN** 管理员提交 `[{id, sort_order}, ...]` 数组
- **THEN** 系统按 id 匹配并更新每条 Site 的 sort_order,返回成功条数

### Requirement: 站点 URL 唯一性
The system MUST reject creation of a duplicate site record when another non-deleted Site already exists with the same URL.

#### Scenario: URL 重复
- **WHEN** 管理员尝试创建一个 URL 与现有非删除 Site 相同的站点
- **THEN** 系统返回 409 并在错误体中说明该 URL 已存在

