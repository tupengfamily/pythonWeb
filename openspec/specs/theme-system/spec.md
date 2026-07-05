# theme-system Specification

## Purpose
TBD - created by archiving change personal-hub. Update Purpose after archive.
## Requirements
### Requirement: 提供预设主题
The system SHALL provide at least five preset themes selectable by the administrator: `light` (light modern dashboard), `dark` (dark modern dashboard), `light-min` (light minimalist), `dark-min` (dark minimalist), `blue-pro` (light blue professional). Each theme MUST be implemented as a CSS file under `frontend/src/styles/themes/<id>.css` that overrides CSS variables for color, spacing, and radius tokens.

#### Scenario: 主题文件齐全
- **WHEN** 前端构建完成
- **THEN** `frontend/dist/assets/themes/` 下存在五个主题 CSS 文件,且每个文件包含完整的颜色/间距/圆角变量覆盖

#### Scenario: 主题列表 API
- **WHEN** 前端请求 `GET /themes`
- **THEN** 系统返回预设主题清单,每项含 `id`, `name`, `description`, `preview_url` (可选静态缩略图)

### Requirement: 用户主色覆盖
The system SHALL allow the administrator to override the primary color of the currently active theme via a color picker; the override MUST be applied via CSS variable `--primary-color` and propagate to ElementPlus components through `--el-color-primary`.

#### Scenario: 颜色选择器
- **WHEN** 用户在主题设置面板拖动颜色选择器选择一个新颜色 (例如 `#7c3aed`)
- **THEN** 系统立即将 `:root { --primary-color: #7c3aed; --el-color-primary: #7c3aed; }` 注入到 `<style>` 标签,ElementPlus 按钮、链接、强调元素即时变色

#### Scenario: 主色重置
- **WHEN** 用户点击 "恢复预设主色" 按钮
- **THEN** 系统移除已注入的颜色变量,回退到当前主题预设的主色

### Requirement: 主题持久化
The system MUST persist the selected theme ID and any user-overridden primary color to both backend (settings table) and frontend localStorage; on page load, the frontend MUST first read localStorage for instant application, then asynchronously reconcile with backend.

#### Scenario: 切换主题
- **WHEN** 用户选择 `dark` 主题
- **THEN** 系统立刻 (1) 将 `<html data-theme="dark">` 切换并应用 dark.css, (2) 写 localStorage `personal-hub:theme=dark`, (3) 异步 PATCH /settings `{theme: "dark"}`

#### Scenario: 启动恢复主题
- **WHEN** 用户重新打开页面
- **THEN** 系统从 localStorage 读取上次主题并立即应用 (无白屏闪烁),然后异步 GET /settings 校验,若后端不同则以 localStorage 为准并回写后端

#### Scenario: 导入备份覆盖主题
- **WHEN** 管理员导入包含 settings 的备份
- **THEN** 主题设置被覆盖,但前端 localStorage 在下次刷新时被后端覆盖

### Requirement: 主题切换无白屏闪烁
The system MUST embed the active theme's CSS variables in a synchronous inline `<style>` block in `<head>` loaded BEFORE the main bundle, so the first paint matches the selected theme.

#### Scenario: 首屏不闪
- **WHEN** 用户访问任何页面
- **THEN** 浏览器解析 HTML 时立即应用主题变量,主 bundle 加载期间背景/文字颜色已正确

### Requirement: ElementPlus 主题集成
The system MUST override ElementPlus theme variables `--el-color-primary` and its 9 light/dark shades (`--el-color-primary-light-3` 至 `--el-color-primary-light-9`, `--el-color-primary-dark-2`) when the user customizes the primary color, so all ElementPlus components stay visually consistent.

#### Scenario: 按钮颜色联动
- **WHEN** 用户把主色改成 `#7c3aed`
- **THEN** ElementPlus 的 `<el-button type="primary">` 显示为紫色 (而非默认蓝),且 hover/active/disabled 各状态颜色基于该紫色合理派生

#### Scenario: 9 阶亮度派生
- **WHEN** 系统应用用户主色
- **THEN** 通过 HSL 色空间派生 9 阶亮度 (light-3 到 light-9 提亮,dark-2 加深),避免视觉突兀

### Requirement: 主题与导入导出兼容
The system MUST include `theme` (theme_id string) and `primary_color` (hex string or null) in the settings section of exported backups; on import, these SHALL be applied as the active theme after import completes.

#### Scenario: 导出含主题
- **WHEN** 管理员导出备份
- **THEN** 导出 JSON 的 settings 段包含 `theme: "dark"` 与 `primary_color: "#7c3aed"`

#### Scenario: 导入应用主题
- **WHEN** 管理员导入备份且其中 settings 含主题
- **THEN** 系统写入 settings 表,前端在下次加载时读取并应用

### Requirement: 默认主题
The system MUST set the default theme to `light` on first deployment, with `primary_color` left empty (use the preset's default primary).

#### Scenario: 首启动默认
- **WHEN** 用户首次部署且从未设置主题
- **THEN** 系统渲染 light 现代仪表盘,主色为 ElementPlus 默认蓝 #409EFF

