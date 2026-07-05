# game-platform Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 游戏注册元数据
The system SHALL persist `GameMeta` records with `id` (kebab-case slug), `name`, `description`, `icon`, `category` (`puzzle` / `board` / `arcade` / `other`), `path` (frontend route, e.g. `games/2048`), `enabled`, `sort_order`, `version`, `installed_at`.

#### Scenario: 注册新游戏
- **WHEN** 后端扫描到 `frontend/src/views/games/<id>/index.vue` 文件且 games 表无对应记录
- **THEN** 系统插入 GameMeta,默认 enabled=true, sort_order=按字母序

### Requirement: 游戏清单展示
The system SHALL expose `GET /games` returning all enabled games ordered by `sort_order`, including `id`, `name`, `description`, `icon`, `category`, `path`.

#### Scenario: 获取游戏列表
- **WHEN** 前端在游戏中心加载
- **THEN** 系统返回所有 enabled=true 的 GameMeta 列表

### Requirement: 游戏启用与禁用
The system SHALL allow the administrator to toggle `enabled` on GameMeta; disabled games SHALL NOT appear in `GET /games` and the frontend route MUST render a 404.

#### Scenario: 禁用游戏
- **WHEN** 管理员将某 GameMeta.enabled 改为 false
- **THEN** 该游戏从 `GET /games` 响应中消失,前端路由 `/games/<id>` 显示 404

### Requirement: SPA 独立路由
The system MUST host each game as a Vue SFC under `frontend/src/views/games/<id>/index.vue`, lazy-loaded via Vue Router.

#### Scenario: 进入 2048
- **WHEN** 用户点击游戏中心中的 2048 卡片
- **THEN** 前端路由跳转到 `/games/2048`,动态 import 对应 SFC 并渲染

#### Scenario: 游戏间隔离
- **WHEN** 用户从 2048 跳到五子棋(后期扩展)
- **THEN** 前一个游戏的组件被销毁,新游戏独立加载;两个游戏不共享 Vue 实例状态

### Requirement: MVP 内置 2048
The system MUST ship a 2048 game implemented as a Vue SFC under `frontend/src/views/games/2048/index.vue`, providing a playable 4×4 grid with score and "new game" affordance; the game MUST NOT depend on any external network resources.

#### Scenario: 启动 2048
- **WHEN** 用户访问 /games/2048
- **THEN** 页面渲染 4×4 网格,初始随机两个格子有数字,可通过方向键移动合并

#### Scenario: 新游戏
- **WHEN** 用户点击 "新游戏" 按钮
- **THEN** 分数清零,网格重置为两个初始方块

### Requirement: 游戏注册自动发现
On backend startup, the system MUST walk `frontend/src/views/games/*/index.vue` (deployed to the backend's static asset path or scanned at build time) and reconcile any new directories with the games table.

#### Scenario: 发现新游戏目录
- **WHEN** backend 启动且发现 `frontend/src/views/games/<new_id>/index.vue` 在 games 表中无记录
- **THEN** 系统插入一条 GameMeta 记录,默认从 folder name 取 id、name,sort_order 置于末尾

### Requirement: 游戏分类筛选
The system SHALL provide a filter on game list by `category`.

#### Scenario: 按分类筛选
- **WHEN** 前端请求 `GET /games?category=board`
- **THEN** 系统返回 category=board 的游戏列表

