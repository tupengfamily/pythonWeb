# auth-config Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 单管理员初始化
On first startup (users 表为空), the system SHALL create a single administrator account with username `admin`; the system MUST generate a random initial password (length >= 16, including alphanumeric + symbols), print it to stdout AND write it to a `data/INITIAL_PASSWORD` file with mode 0600; the file MUST be readable only by the backend process user.

#### Scenario: 首次启动生成密码
- **WHEN** backend 启动且 users 表无记录
- **THEN** 系统插入 admin 账户,生成随机密码,stdout 输出 "Initial admin password: <password>",并写入 `data/INITIAL_PASSWORD`

#### Scenario: 非首次启动不重置
- **WHEN** backend 启动且 users 表已存在至少一条记录
- **THEN** 系统跳过初始化流程,不修改任何账号

#### Scenario: 初始密码文件权限
- **WHEN** `data/INITIAL_PASSWORD` 文件被创建
- **THEN** 文件权限为 0600(owner 可读写,其他用户无权限)

### Requirement: 管理员登录
The system SHALL provide `POST /auth/login` accepting `username` and `password`; on success it SHALL return a JWT access token (TTL = 8 hours) and a refresh token (TTL = 30 days).

#### Scenario: 正确凭据
- **WHEN** 管理员提交正确的 username + password
- **THEN** 系统返回 200,响应体含 `access_token` 与 `refresh_token`,以及 admin 用户元数据

#### Scenario: 错误密码
- **WHEN** 管理员提交错误密码
- **THEN** 系统返回 401,响应体不泄露具体是用户名错误还是密码错误

#### Scenario: 登录限流
- **WHEN** 同一 IP 在 60 秒内失败登录 5 次
- **THEN** 系统对该 IP 的 `/auth/login` 返回 429 直至窗口结束

### Requirement: 令牌刷新
The system SHALL provide `POST /auth/refresh` accepting a valid refresh token; on success it SHALL issue a new access token (TTL = 8 hours); refresh tokens SHALL be rotated (old refresh token invalidated).

#### Scenario: 正常刷新
- **WHEN** 管理员提交有效 refresh_token
- **THEN** 系统返回新 access_token 与新 refresh_token,旧 refresh_token 立即失效

#### Scenario: 失效 refresh_token
- **WHEN** 管理员提交已失效的 refresh_token
- **THEN** 系统返回 401

### Requirement: 修改密码
The system SHALL provide `POST /auth/password` (authenticated) accepting `old_password` and `new_password` (length >= 8); on success the system SHALL update the password hash and revoke all existing refresh tokens for that user.

#### Scenario: 修改成功
- **WHEN** 管理员提交正确的旧密码与符合强度的新密码
- **THEN** 系统更新密码哈希并清空该用户所有 refresh_token 记录,要求重新登录

#### Scenario: 旧密码错误
- **WHEN** 管理员提交错误的 old_password
- **THEN** 系统返回 401

#### Scenario: 新密码强度不足
- **WHEN** 管理员提交长度 < 8 的 new_password
- **THEN** 系统返回 422 并说明最低长度要求

### Requirement: 系统设置
The system SHALL persist key-value settings (timezone, scheduler_enabled, article_retention_days, default_refresh_interval) accessible via `GET /settings` and `PATCH /settings` (authenticated).

#### Scenario: 读取设置
- **WHEN** 管理员请求设置
- **THEN** 系统返回所有设置项及其当前值

#### Scenario: 更新设置
- **WHEN** 管理员提交部分设置的更新
- **THEN** 系统更新提供的字段;`scheduler_enabled` 改为 false 时,系统移除所有 APScheduler 任务,改回 true 时重建

#### Scenario: 设置校验
- **WHEN** 管理员提交 timezone=`Mars/Olympus_Mons` 等无效 IANA 名称
- **THEN** 系统返回 422

### Requirement: 时区配置
The system MUST honor the `timezone` setting for: APScheduler job firing times, Article `fetched_at` display, cleanup task scheduling.

#### Scenario: 时区生效
- **WHEN** 管理员将 timezone 改为 `Asia/Shanghai` 且系统时间为 UTC
- **THEN** 调度任务按上海时间触发,前端展示时间按上海时区

### Requirement: 健康检查
The system SHALL expose `GET /healthz` returning 200 if backend can connect to MySQL and DB schema is at expected version; otherwise 503 with reason.

#### Scenario: 健康
- **WHEN** backend 启动完成且 DB 连接正常
- **THEN** `/healthz` 返回 200 `{"status": "ok", "db": "ok"}`

#### Scenario: DB 不通
- **WHEN** MySQL 不可达
- **THEN** `/healthz` 返回 503 `{"status": "degraded", "db": "unreachable"}`

### Requirement: JWT 鉴权保护写操作
The system MUST require a valid JWT access token for all non-public endpoints (any method other than GET on `/healthz`, `/auth/*`); GET endpoints SHALL be open in single-admin mode.

#### Scenario: 无 token 写操作
- **WHEN** 客户端未携带 Authorization header 调用 POST/PUT/PATCH/DELETE 接口
- **THEN** 系统返回 401

#### Scenario: 过期 token
- **WHEN** 客户端携带过期的 access_token
- **THEN** 系统返回 401 with `WWW-Authenticate: Bearer error="invalid_token"`

