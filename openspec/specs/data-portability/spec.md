# data-portability Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 数据导出为 JSON
The system SHALL provide `GET /backup/export` returning a single JSON document containing: schema version, exported_at timestamp, sites (全部 Site), sources (全部 Source 配置), plugins (内置插件 YAML 内容与启用状态), articles (全部未过期 Article), game_meta (全部 GameMeta), settings (系统设置项)。**不**包含: 用户密码哈希、调度器运行时状态、抓取任务临时记录。

#### Scenario: 完整导出
- **WHEN** 管理员请求导出
- **THEN** 系统生成 JSON 并以附件形式返回 (Content-Disposition: attachment; filename=`personal-hub-backup-YYYYMMDD-HHMMSS.json`)

#### Scenario: 导出文件可读
- **WHEN** 导出完成
- **THEN** 生成的 JSON 文件使用 UTF-8 编码,可直接被任意文本编辑器打开,字段名采用 snake_case

#### Scenario: 导出体积控制
- **WHEN** Article 数量超过 10,000 条
- **THEN** 系统在导出时按 `fetched_at` 倒序截取最近 10,000 条,并在响应头 `X-Truncated: true` 标记

### Requirement: 快照校验
The exported JSON MUST include a top-level `payload_checksum` field computed as SHA-256 over the canonical JSON of all other fields (excluding `payload_checksum` itself); the system MUST verify this checksum on import.

#### Scenario: 校验失败拒绝导入
- **WHEN** 导入时计算的 checksum 与文件中声明的不一致
- **THEN** 系统返回 422 并在错误体中说明 "校验和失败,文件可能被篡改或传输损坏"

### Requirement: 数据导入
The system SHALL provide `POST /backup/import` accepting the exported JSON; the import SHALL be wrapped in a single SQL transaction; on any error the entire import is rolled back.

#### Scenario: 全量导入成功
- **WHEN** 管理员提交合法 JSON 且通过校验
- **THEN** 系统按以下顺序 UPSERT: plugins → sources → sites → game_meta → articles → settings;返回每类资源的 inserted / updated 计数

#### Scenario: 幂等性
- **WHEN** 同一份导出文件被导入两次
- **THEN** 第二次导入不影响数据(所有主键或唯一键命中已存在记录,执行 UPDATE 而非 INSERT),最终状态与第一次导入后一致

#### Scenario: 部分导入策略
- **WHEN** 管理员提交 JSON 但仅希望导入 sites 部分
- **THEN** 系统接受 query 参数 `?include=sites,sources`,仅导入白名单内的表,其他表不触碰

### Requirement: 导入前预览
The system SHALL provide `POST /backup/preview` accepting the same JSON and returning a summary `{sites: {added, updated, skipped}, sources: {...}, articles: {added, updated}, ...}` computed by diffing against current DB state WITHOUT writing anything.

#### Scenario: 预览不写库
- **WHEN** 管理员调用预览接口
- **THEN** 系统计算 diff 并返回;数据库零修改

### Requirement: 备份文件包含迁移标识
The exported JSON MUST include `schema_version` (semver) and `app_version` (personal-hub 版本号); on import, if `app_version` is from a newer minor or major version than current, the system MUST refuse and return 409.

#### Scenario: 版本降级拒绝
- **WHEN** 导入的 `app_version` 高于当前 backend 版本
- **THEN** 系统返回 409 并在错误体中说明版本不兼容

#### Scenario: 同版本兼容
- **WHEN** 导入的 `app_version` 与当前 backend 一致
- **THEN** 系统正常执行导入

### Requirement: 导出导入不影响账号
The system MUST NOT include or accept the user password hash in backup/import; on a fresh deployment after import, the administrator MUST log in with a freshly-initialized account, with all imported data visible.

#### Scenario: 重部署流程
- **WHEN** 用户在新机器上启动空容器并执行初始化
- **THEN** 系统创建默认管理员账号(密码首次随机生成并打印到 stdout 或写入 `.env`);导入备份后,该管理员可见全部收藏/插件/历史数据

### Requirement: 备份文件不包含二进制
The system MUST NOT download or embed any binary asset (images, fonts) into the backup; cover URLs in `articles.cover` and `sites.icon` SHALL remain as URLs, requiring network access at display time.

#### Scenario: 备份 JSON 是纯文本
- **WHEN** 导出完成
- **THEN** 备份文件不包含 base64 / 二进制字段;所有图片均为 URL 字符串

### Requirement: 备份接口鉴权
The system MUST require JWT authentication for both export and import endpoints.

#### Scenario: 未授权拒绝
- **WHEN** 未携带有效 JWT 调用导出或导入接口
- **THEN** 系统返回 401

